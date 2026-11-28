import json
import unittest
from pathlib import Path
from types import SimpleNamespace

from tz_agents.agents import REGISTRY
from tz_agents.evaluate import evaluate, load_ground_truth, match
from tz_agents.llm import LLMClient
from tz_agents.models import DOC, Criterion as C
from tz_agents.orchestrator import Orchestrator
from tz_agents.parser import parse_file, parse_text
from tz_agents.report import to_html, to_markdown, to_json
from tz_agents.textutil import extract_quantities

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "samples" / "tz_sbp_transfers.md"


def run(text, agents=None):
    return Orchestrator(agents=agents).run(parse_text(text, "t.md"))


def has(res, req_id, criterion):
    return any(f.req_id == req_id and f.criterion == criterion for f in res.findings)


class TestText(unittest.TestCase):
    def test_quantities(self):
        q = extract_quantities("лимит 600 000 рублей, до 1 млн руб., ответ за 2 секунды, 5 минут, 99,95%, 1 год")
        dims = [(x["dim"], x["value"]) for x in q]
        self.assertIn(("rub", 600000.0), dims)
        self.assertIn(("rub", 1e6), dims)
        self.assertIn(("time", 2.0), dims)
        self.assertIn(("time", 300.0), dims)
        self.assertIn(("percent", 99.95), dims)
        self.assertIn(("time", 365 * 86400.0), dims)
        self.assertIn(("kzt", 1e6), [(x["dim"], x["value"]) for x in extract_quantities("лимит 1 000 000 тенге")])


class TestParser(unittest.TestCase):
    def test_ids_dups_auto(self):
        doc = parse_text("# ТЗ\n## Требования\n- FR-01. A должна быть.\n- FR-01. B.\nСистема должна C.\nПросто текст.")
        self.assertEqual([r.id for r in doc.requirements], ["FR-01", "FR-01#2", "AUTO-001"])
        self.assertEqual(doc.requirements[1].duplicate_of, "FR-01")
        self.assertFalse(doc.requirements[2].has_explicit_id)

    def test_glossary_skipped(self):
        doc = parse_text("## Глоссарий\n- Клиент — лицо, которое должно быть идентифицировано.")
        self.assertEqual(doc.requirements, [])

    def test_docx(self):
        import io, zipfile, tempfile, os
        xml = ('<w:document><w:body><w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>ТЗ</w:t></w:r></w:p>'
               '<w:p><w:r><w:t>FR-01. Система должна быстро работать.</w:t></w:r></w:p></w:body></w:document>')
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("word/document.xml", xml)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.docx")
            Path(p).write_bytes(buf.getvalue())
            doc = parse_file(p)
        self.assertEqual(doc.title, "ТЗ")
        self.assertEqual(doc.requirements[0].id, "FR-01")


class TestAgents(unittest.TestCase):
    def test_weak_words_and_testability(self):
        res = run("- FR-01. Система должна быстро обрабатывать платежи.")
        self.assertTrue(has(res, "FR-01", C.AMBIGUITY))
        self.assertTrue(has(res, "FR-01", C.TESTABILITY))

    def test_measurable_ok(self):
        res = run("- NFR-01. Время ответа API — не более 2 секунд для 95% запросов.", ["linguistic", "testability"])
        self.assertEqual([f for f in res.findings if f.req_id == "NFR-01"], [])

    def test_conflict(self):
        res = run("- FR-01. Разовый лимит перевода 600 000 рублей.\n- FR-02. Максимальная сумма одного перевода 1 млн рублей.",
                  ["consistency"])
        self.assertTrue(has(res, "FR-01", C.CONSISTENCY) and has(res, "FR-02", C.CONSISTENCY))

    def test_no_conflict_same_value(self):
        res = run("- FR-01. Разовый лимит перевода 600 000 рублей.\n- FR-02. Максимальная сумма одного перевода 600 тыс. рублей.",
                  ["consistency"])
        self.assertFalse(any(f.criterion == C.CONSISTENCY and f.req_id != DOC for f in res.findings))

    def test_cvv_and_negation(self):
        bad = run("- FR-01. Система должна сохранять CVV для повторных платежей.", ["security"])
        good = run("- FR-01. Система не должна хранить CVV после авторизации.", ["security"])
        self.assertTrue(any(f.req_id == "FR-01" and f.severity == "critical" for f in bad.findings))
        self.assertFalse(any(f.req_id == "FR-01" for f in good.findings))

    def test_retention_compliance(self):
        res = run("# Перевод\n- SEC-01. Журналы операций хранятся 1 год.", ["compliance"])
        self.assertTrue(has(res, "SEC-01", C.COMPLIANCE))
        ok = run("# Перевод\n- SEC-01. Журналы операций хранятся 5 лет.", ["compliance"])
        self.assertFalse(has(ok, "SEC-01", C.COMPLIANCE))

    def test_traceability(self):
        res = run("## Цели\n- FR-01. См. FR-99.\n- FR-02. Параметры — TBD.", ["traceability"])
        self.assertTrue(has(res, "FR-01", C.TRACEABILITY))
        self.assertTrue(has(res, "FR-02", C.COMPLETENESS))

    def test_critic_merges(self):
        res = run("- FR-01. Интерфейс должен быть удобным и интуитивно понятным.", ["linguistic"])
        amb = [f for f in res.findings if f.req_id == "FR-01" and f.criterion == C.AMBIGUITY]
        self.assertEqual(len(amb), 1)


class TestKazakhstan(unittest.TestCase):
    def test_detect_jurisdiction(self):
        from tz_agents.agents.compliance import detect_jurisdiction
        self.assertIn("KZ", detect_jurisdiction("перевод 50 000 тенге, ИИН клиента"))
        self.assertNotIn("KZ", detect_jurisdiction("перевод 50 000 рублей через СБП"))

    def test_kz_laws_applied(self):
        res = run("# Переводы\n- REQ-1. Перевод до 500 000 тенге по ИИН.\n"
                  "- REQ-2. Проверка клиента по перечню АФМ выполняется после открытия счёта.\n"
                  "- REQ-3. Персональные данные хранятся в зарубежном облаке.\n"
                  "- REQ-4. Журналы операций хранятся 1 год.", ["compliance"])
        refs = " ".join(f.reference for f in res.findings)
        self.assertIn("Закон РК", refs)
        self.assertNotIn("115-ФЗ", refs)  # российские законы к казахстанскому ТЗ не применяются
        self.assertTrue(any(f.req_id == "REQ-2" and f.severity == "critical" for f in res.findings))
        self.assertTrue(any(f.req_id == "REQ-3" and "территории Республики Казахстан" in f.message + f.basis for f in res.findings))
        self.assertTrue(has(res, "REQ-4", C.COMPLIANCE))


class TestClarification(unittest.TestCase):
    def test_questions_and_answers(self):
        doc = parse_file(SAMPLE)
        res = Orchestrator().run(doc)
        qs = {q.req_id: q for q in res.questions}
        self.assertIn("FR-02", qs)                       # «быстро» -> вопрос с вариантами времени
        self.assertTrue(any("с" in o for o in qs["FR-02"].options))
        conflict = next(q for q in res.questions if "600 000" in q.question)
        self.assertEqual(len(conflict.refs), 2)          # один вопрос закрывает оба противоречащих требования
        ans = {conflict.id: "600 000 ₽", qs["FR-02"].id: "не более 2 с для 95% запросов"}
        res2 = Orchestrator().run(doc, answers=ans, previous_score=res.score)
        closed = {(f.req_id, f.criterion) for f in res2.resolved}
        self.assertIn(("FR-03", C.CONSISTENCY), closed)
        self.assertIn(("FR-11", C.CONSISTENCY), closed)
        self.assertIn(("FR-02", C.TESTABILITY), closed)  # вопрос «быстро» закрыл и неоднозначность, и проверяемость
        self.assertGreater(res2.score, res.score)
        html = to_html(res2, interactive={"filename": "x.md", "text": "a</script>b", "llm": False, "provider": None})
        self.assertIn("sendAnswers", html)
        self.assertNotIn("a</script>b", html)            # текст ТЗ безопасно встроен в страницу
        self.assertIn("Уточняющие вопросы заказчику", to_markdown(res2))

    def test_llm_questions_fake(self):
        res = Orchestrator(use_llm=True, llm_client=FakeLLM()).run(parse_file(SAMPLE))
        self.assertIn("clarification", res.agent_stats)


class TestPipeline(unittest.TestCase):
    def test_sample_reports(self):
        res = Orchestrator().run(parse_file(SAMPLE))
        self.assertGreater(len(res.findings), 20)
        self.assertLess(res.score, 65)
        self.assertIn("<table", to_html(res))
        self.assertIn("Индекс качества", to_markdown(res))
        self.assertEqual(json.loads(to_json(res))["score"], res.score)
        self.assertTrue(all(f.basis for f in res.findings))  # RAG-обоснование у каждого замечания

    def test_holdout_quality_floor(self):
        r = evaluate(ROOT / "samples" / "tz_microloans_holdout.md", ROOT / "samples" / "ground_truth_holdout.json",
                     ablation=False)
        o = r["multiagent_rules"]["overall"]
        self.assertGreaterEqual(o["f1"], 0.7)
        self.assertGreater(o["f1"], r["baseline_linguistic"]["overall"]["f1"])


class FakeLLM:
    """Подменяет client.beta.messages.create и возвращает заготовленный JSON."""

    def __init__(self):
        self.calls = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.calls.append(kw)
        schema = kw["output_config"]["format"]["schema"]
        props = schema["properties"]
        if "findings" in props:
            payload = {"findings": [{"req_id": "FR-04", "criterion": props["findings"]["items"]["properties"]["criterion"]["enum"][0],
                                     "severity": "medium", "message": "LLM: не указан тип лимита", "quote": "лимита",
                                     "recommendation": "Укажите разовый лимит", "reference": ""}]}
        elif "questions" in props:
            payload = {"questions": [{"req_id": "FR-01", "criterion": "Полнота", "severity": "medium",
                                      "question": "Нужен ли перевод в другую валюту?", "why": "валюта не указана",
                                      "options": ["Да", "Нет"]}]}
        elif "verdicts" in props:
            payload = {"verdicts": [{"index": 0, "keep": False, "severity": "low", "comment": "ложное срабатывание"}]}
        else:
            payload = {"items": [{"req_id": "FR-01", "given": "г", "when": "к", "then": "т"}]}
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=json.dumps(payload, ensure_ascii=False))],
                               usage=SimpleNamespace(input_tokens=10, output_tokens=5, cache_read_input_tokens=0))


class FakeGemini:
    """Подменяет client.models.generate_content (google-genai)."""

    def __init__(self):
        self.calls = []
        self.claude = FakeLLM()
        self.models = SimpleNamespace(generate_content=self.generate_content)

    def generate_content(self, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        schema = config["response_json_schema"] if isinstance(config, dict) else config.response_json_schema
        r = self.claude.create(output_config={"format": {"schema": schema}})
        return SimpleNamespace(text=r.content[0].text,
                               usage_metadata=SimpleNamespace(prompt_token_count=10, candidates_token_count=5,
                                                              cached_content_token_count=0))


class TestLLMPath(unittest.TestCase):
    def test_gemini_pipeline_with_fake_client(self):
        fake = FakeGemini()
        res = Orchestrator(use_llm=True, provider="gemini", llm_client=fake).run(parse_file(SAMPLE))
        self.assertTrue(any(f.source in ("llm", "rules+llm") for f in res.findings))
        self.assertEqual(len(res.rejected), 1)
        self.assertEqual(fake.calls[0]["model"], "gemini-3.5-flash")
        self.assertIn("gemini", res.mode)
        self.assertEqual(res.agent_stats["llm_usage"]["requests"], len(fake.calls))

    def test_llm_pipeline_with_fake_client(self):
        fake = FakeLLM()
        orch = Orchestrator(use_llm=True, llm_client=fake)
        res = orch.run(parse_file(SAMPLE))
        self.assertTrue(any(f.source in ("llm", "rules+llm") for f in res.findings))
        self.assertEqual(len(res.rejected), 1)  # критик отклонил одно замечание
        self.assertEqual(res.acceptance[0].source, "llm")
        kw = fake.calls[0]
        self.assertEqual(kw["model"], "claude-opus-5-5")
        self.assertEqual(kw["output_config"]["format"]["type"], "json_schema")
        self.assertIn("<document", kw["messages"][0]["content"])
        self.assertEqual(res.agent_stats["llm_usage"]["requests"], len(fake.calls))


if __name__ == "__main__":
    unittest.main()
