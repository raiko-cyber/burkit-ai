"""Оркестратор: распределяет документ по агентам, собирает, проверяет критиком, считает оценку."""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor

from . import kb
from .agents import REGISTRY, ClarificationAgent, CriticAgent
from .llm import LLMError, make_llm
from .models import DOC, SEVERITY_WEIGHT, AnalysisResult, Criterion, Document
from .rag import Retriever


def grade_for(score: int) -> str:
    if score >= 85:
        return "Готово к согласованию"
    if score >= 65:
        return "Требуется доработка"
    return "Требуется существенная переработка"


def compute_scores(doc: Document, findings) -> tuple[int, dict[str, int]]:
    """Индекс качества 0–100: 100·k·N / (k·N + штраф), где штраф — сумма весов замечаний
    (critical 10, high 5, medium 2, low 1), N — число требований, k = 3."""
    n = max(1, len(doc.requirements))
    penalty = sum(SEVERITY_WEIGHT[f.severity] for f in findings)
    overall = round(100 * 3 * n / (3 * n + penalty))
    per = {}
    for c in Criterion.ALL:
        p = sum(SEVERITY_WEIGHT[f.severity] for f in findings if f.criterion == c)
        per[c] = round(100 * n / (n + p))
    return overall, per


class Orchestrator:
    def __init__(self, use_llm: bool = False, model: str | None = None, effort: str | None = None,
                 agents: list[str] | None = None, llm_client=None, critic: bool = True,
                 workers: int = 7, provider: str | None = None, jurisdiction: str = "auto"):
        self.retriever = Retriever(kb.passages())
        names = agents or list(REGISTRY)
        unknown = [n for n in names if n not in REGISTRY]
        if unknown:
            raise ValueError(f"Неизвестные агенты: {unknown}. Доступны: {list(REGISTRY)}")
        self.agents = [REGISTRY[n](self.retriever, jurisdiction=jurisdiction) if n == "compliance"
                       else REGISTRY[n](self.retriever) for n in names]
        self.critic = CriticAgent() if critic else None
        self.clarifier = ClarificationAgent()
        self.use_llm = use_llm
        self.workers = workers
        self.llm = None
        self.warnings: list[str] = []
        if use_llm:
            try:
                self.llm = make_llm(provider, model, effort, client=llm_client)
            except LLMError as e:
                self.warnings.append(f"LLM-режим недоступен: {e}. Выполнен анализ только правилами.")

    def run(self, doc: Document, answers: dict[str, str] | None = None,
            previous_score: int | None = None) -> AnalysisResult:
        warnings = list(self.warnings)
        stats: dict[str, dict] = {}
        findings = []

        def run_rules(agent):
            t0 = time.perf_counter()
            res = agent.analyze(doc)
            return agent, res, time.perf_counter() - t0

        with ThreadPoolExecutor(self.workers) as pool:
            for agent, res, dt in pool.map(run_rules, self.agents):
                stats[agent.name] = {"title": agent.title, "rules": len(res), "llm": 0,
                                     "time_ms": round(dt * 1000, 1)}
                findings.extend(res)

        acceptance = []
        testability = next((a for a in self.agents if a.name == "testability"), None)

        if self.llm is not None:
            def run_llm(agent):
                t0 = time.perf_counter()
                try:
                    return agent, agent.llm_review(doc, self.llm), None, time.perf_counter() - t0
                except LLMError as e:
                    return agent, [], str(e), time.perf_counter() - t0

            # у Gemini на бесплатном уровне малый лимит запросов в минуту — меньше параллелизма
            llm_workers = 2 if type(self.llm).__name__ == "GeminiClient" else self.workers
            with ThreadPoolExecutor(llm_workers) as pool:
                for agent, res, err, dt in pool.map(run_llm, self.agents):
                    stats[agent.name]["llm"] = len(res)
                    stats[agent.name]["llm_time_ms"] = round(dt * 1000, 1)
                    if err:
                        warnings.append(f"{agent.title}: {err}")
                    findings.extend(res)
            if testability is not None:
                try:
                    acceptance = testability.llm_acceptance(doc, self.llm)
                except LLMError as e:
                    warnings.append(f"Генерация критериев приёмки LLM: {e}")

        if not acceptance and testability is not None:
            acceptance = testability.acceptance(doc)

        rejected = []
        if self.critic is not None:
            t0 = time.perf_counter()
            try:
                findings, rejected = self.critic.review(doc, findings, self.llm)
            except LLMError as e:
                warnings.append(f"LLM-критик: {e}. Применены только правила критика.")
                findings, rejected = self.critic.review(doc, findings, None)
            stats["critic"] = {"title": self.critic.title, "rules": len(findings), "llm": 0,
                               "rejected": len(rejected), "time_ms": round((time.perf_counter() - t0) * 1000, 1)}

        self._ground(findings)

        # агент уточняющих вопросов: вопросы заказчику по найденным дефектам
        t0 = time.perf_counter()
        questions = self.clarifier.generate(doc, findings)
        llm_q = 0
        if self.llm is not None:
            try:
                extra = self.clarifier.llm_questions(doc, questions, self.llm)
                llm_q = len(extra)
                questions += extra
            except LLMError as e:
                warnings.append(f"Уточняющие вопросы LLM: {e}")
        resolved = []
        if answers:
            findings, resolved = self.clarifier.apply_answers(questions, findings, answers)
        stats["clarification"] = {"title": self.clarifier.title, "rules": len(questions) - llm_q, "llm": llm_q,
                                  "time_ms": round((time.perf_counter() - t0) * 1000, 1)}

        score, per = compute_scores(doc, findings)
        compliance = next((a for a in self.agents if a.name == "compliance"), None)
        completeness = next((a for a in self.agents if a.name == "completeness"), None)
        if self.llm is not None:
            stats["llm_usage"] = dict(self.llm.usage, model=self.llm.model)
        mode = f"правила + LLM ({self.llm.model})" if self.llm is not None else "правила (офлайн)"
        return AnalysisResult(
            document=doc, findings=findings, rejected=rejected, acceptance=acceptance,
            score=score, grade=grade_for(score), criterion_scores=per,
            compliance_matrix=compliance.matrix if compliance else [],
            agent_stats=stats, mode=mode, warnings=warnings,
            domains=completeness.detected_domains if completeness else [],
            jurisdiction=sorted(compliance.detected) if compliance else [],
            questions=questions, resolved=resolved, previous_score=previous_score,
        )

    def _ground(self, findings) -> None:
        """RAG: прикрепляет к замечанию наиболее релевантный фрагмент базы знаний."""
        for f in findings:
            if f.basis:
                continue
            hits = self.retriever.search(f"{f.criterion} {f.message} {f.recommendation}", k=1)
            if hits:
                p = hits[0][1]
                f.basis = p["text"]
                if not f.reference:
                    f.reference = p["ref"]


def analyze_file(path, **kw) -> AnalysisResult:
    from .parser import parse_file
    return Orchestrator(**kw).run(parse_file(path))
