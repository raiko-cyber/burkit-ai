"""Обёртка над Claude API (официальный SDK anthropic) со структурированным JSON-выводом."""
from __future__ import annotations

import json
import os
import random
import threading
import time

DEFAULT_MODEL = os.environ.get("TZ_AGENT_MODEL", "claude-opus-5-5")
DEFAULT_EFFORT = os.environ.get("TZ_AGENT_EFFORT", "medium")
DEFAULT_GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")
GEMINI_TIMEOUT_MS = int(os.environ.get("GEMINI_TIMEOUT_MS", "240000"))
PROVIDERS = ("claude", "gemini")


class LLMError(RuntimeError):
    pass


class LLMClient:
    """Один запрос Messages API -> JSON по заданной схеме.

    * structured outputs (output_config.format) — ответ всегда валидный JSON;
    * prompt caching системного промпта;
    * server-side fallback при отказе модели (stop_reason == "refusal").
    """

    def __init__(self, model: str = DEFAULT_MODEL, effort: str = DEFAULT_EFFORT, client=None):
        if client is None:
            try:
                import anthropic
            except ImportError as e:
                raise LLMError("Установите SDK: pip install anthropic") from e
            client = anthropic.Anthropic()
        self.client = client
        self.model = model
        self.effort = effort
        self.usage = {"input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 0, "requests": 0}
        self._lock = threading.Lock()

    def json(self, system: str, user: str, schema: dict, max_tokens: int = 16000) -> dict:
        try:
            import anthropic
            errors = anthropic
        except ImportError:  # тестовый клиент без SDK
            errors = None
        try:
            resp = self.client.beta.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                output_config={
                    "effort": self.effort,
                    "format": {"type": "json_schema", "schema": schema},
                },
                messages=[{"role": "user", "content": user}],
            )
        except Exception as e:
            if errors is None:
                raise LLMError(str(e)) from e
            if isinstance(e, errors.AuthenticationError):
                raise LLMError("Нет доступа к Claude API: задайте ANTHROPIC_API_KEY или выполните 'ant auth login'") from e
            if isinstance(e, errors.RateLimitError):
                raise LLMError("Превышен лимит запросов Claude API (429)") from e
            if isinstance(e, errors.APIStatusError):
                raise LLMError(f"Ошибка Claude API {e.status_code}: {e.message}") from e
            if isinstance(e, errors.APIConnectionError):
                raise LLMError("Нет соединения с Claude API") from e
            raise

        self._track(resp)
        if resp.stop_reason == "refusal":
            return {}
        if resp.stop_reason == "max_tokens":
            raise LLMError("Ответ модели обрезан (max_tokens) — разбейте документ на части")
        text = next((b.text for b in resp.content if getattr(b, "type", "") == "text"), "")
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            raise LLMError("Модель вернула некорректный JSON") from e

    def _track(self, resp) -> None:
        u = getattr(resp, "usage", None)
        with self._lock:
            self.usage["requests"] += 1
            if u is None:
                return
            for k in ("input_tokens", "output_tokens", "cache_read_input_tokens"):
                self.usage[k] += getattr(u, k, 0) or 0


class GeminiClient:
    """Google Gemini API (пакет google-genai) с тем же интерфейсом json(system, user, schema).

    Ключ: переменная GEMINI_API_KEY (или GOOGLE_API_KEY) — бесплатно в Google AI Studio.
    Бесплатный уровень часто перегружен, поэтому:
      * 429 (лимит) — повтор с экспоненциальной паузой;
      * 503 (перегрузка) или таймаут — переход на следующую модель цепочки (по умолчанию
        gemini-3.5-flash -> gemini-3.5-flash-lite); переход «липкий» для следующих запросов.
    """

    def __init__(self, model: str = DEFAULT_GEMINI_MODEL, effort: str = DEFAULT_EFFORT, client=None,
                 max_retries: int = 4, fallbacks: list[str] | None = None):
        if client is None:
            try:
                from google import genai
                from google.genai import types
            except ImportError as e:
                raise LLMError("Установите SDK: pip install google-genai") from e
            if not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")):
                raise LLMError("Не задан GEMINI_API_KEY (получите ключ на https://aistudio.google.com/apikey)")
            opts = {"timeout": GEMINI_TIMEOUT_MS}
            if hasattr(types, "HttpRetryOptions"):
                opts["retry_options"] = types.HttpRetryOptions(attempts=1)  # повторы делаем сами
            client = genai.Client(http_options=types.HttpOptions(**opts))
        self.client = client
        if fallbacks is None:
            fallbacks = [m for m in os.environ.get("GEMINI_FALLBACKS", "gemini-3.5-flash-lite").split(",") if m]
        self.chain = [model] + [m for m in fallbacks if m != model]
        self._active = 0
        self.effort = effort
        self.max_retries = max_retries
        self.usage = {"input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 0, "requests": 0}
        self.models_used: set[str] = set()
        self._lock = threading.Lock()

    @property
    def model(self) -> str:
        used = [m for m in self.chain if m in self.models_used]
        return " → ".join(used) if used else self.chain[self._active]

    def _config(self, system, schema, max_tokens):
        try:
            from google.genai import errors, types
            return errors, types.GenerateContentConfig(
                system_instruction=system, response_mime_type="application/json",
                response_json_schema=schema, max_output_tokens=max_tokens)
        except ImportError:  # тестовый клиент без SDK
            return None, {"system_instruction": system, "response_mime_type": "application/json",
                          "response_json_schema": schema, "max_output_tokens": max_tokens}

    def json(self, system: str, user: str, schema: dict, max_tokens: int = 16000) -> dict:
        errors, config = self._config(system, schema, max_tokens)
        last = None
        idx = self._active
        while idx < len(self.chain):
            model = self.chain[idx]
            for attempt in range(self.max_retries + 1):
                try:
                    resp = self.client.models.generate_content(model=model, contents=user, config=config)
                    with self._lock:
                        self.models_used.add(model)
                    return self._parse(resp)
                except LLMError:
                    raise
                except Exception as e:
                    if errors is None:
                        raise
                    last = e
                    code = getattr(e, "code", None) if isinstance(e, errors.APIError) else None
                    if code in (401, 403) or (code == 400 and "API key" in str(e)):
                        raise LLMError("Gemini API: неверный или неактивный ключ GEMINI_API_KEY") from e
                    if code == 429 and attempt < self.max_retries:
                        time.sleep(min(60, 5 * 2 ** attempt) + random.random())
                        continue
                    if code in (400, 404) and "not found" not in str(e).lower() and "no longer available" not in str(e):
                        raise LLMError(f"Ошибка Gemini API {code}: {e}") from e
                    break  # 503 / таймаут / сеть / модель недоступна -> следующая модель цепочки
            idx += 1
            with self._lock:
                self._active = max(self._active, min(idx, len(self.chain) - 1))
        code = getattr(last, "code", None)
        if code == 429:
            raise LLMError("Gemini API: исчерпан лимит бесплатного уровня (429), попробуйте позже") from last
        raise LLMError(f"Gemini API недоступен ({', '.join(self.chain)}): {type(last).__name__}: {str(last)[:160]}") from last

    def _parse(self, resp) -> dict:
        self._track(resp)
        text = getattr(resp, "text", None) or ""
        if not text:
            return {}  # ответ заблокирован фильтрами или пуст
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            raise LLMError("Gemini вернул некорректный JSON (возможно, ответ обрезан)") from e

    def _track(self, resp) -> None:
        u = getattr(resp, "usage_metadata", None)
        with self._lock:
            self.usage["requests"] += 1
            if u is None:
                return
            self.usage["input_tokens"] += getattr(u, "prompt_token_count", 0) or 0
            self.usage["output_tokens"] += getattr(u, "candidates_token_count", 0) or 0
            self.usage["cache_read_input_tokens"] += getattr(u, "cached_content_token_count", 0) or 0


def detect_provider() -> str:
    p = os.environ.get("TZ_AGENT_PROVIDER")
    if p:
        return p
    if not os.environ.get("ANTHROPIC_API_KEY") and (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")):
        return "gemini"
    return "claude"


def make_llm(provider: str | None = None, model: str | None = None, effort: str | None = None, client=None):
    provider = provider or detect_provider()
    if provider not in PROVIDERS:
        raise LLMError(f"Неизвестный провайдер {provider!r}; доступны: {', '.join(PROVIDERS)}")
    kwargs = {k: v for k, v in (("model", model), ("effort", effort)) if v}
    cls = GeminiClient if provider == "gemini" else LLMClient
    return cls(client=client, **kwargs)
