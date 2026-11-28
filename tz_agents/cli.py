"""Командная строка: analyze | evaluate | web."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _utf8():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass


def main(argv=None):
    _utf8()
    ap = argparse.ArgumentParser(prog="tz_agents", description="Burkit AI — AI-агенты для проверки качества ТЗ в финтехе")
    sub = ap.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("analyze", help="проанализировать ТЗ")
    a.add_argument("file", help="файл ТЗ (.md, .txt, .docx, .pdf)")
    a.add_argument("-o", "--out", default="reports", help="каталог для отчётов")
    a.add_argument("-f", "--format", default="html,md,json", help="форматы: html,md,json")
    a.add_argument("--llm", action="store_true", help="включить LLM-агентов")
    a.add_argument("--provider", choices=["claude", "gemini"], default=None,
                   help="LLM-провайдер (по умолчанию: gemini, если задан только GEMINI_API_KEY, иначе claude)")
    a.add_argument("--model", default=None, help="модель (claude-opus-5-5 / gemini-flash-latest)")
    a.add_argument("--effort", default=None, choices=["low", "medium", "high", "xhigh", "max"])
    a.add_argument("--agents", default=None, help="список агентов через запятую")
    a.add_argument("--jurisdiction", default="auto", choices=["auto", "ru", "kz", "all"],
                   help="законодательство: auto — по признакам в тексте (тенге/РК или рубли/РФ)")
    a.add_argument("--answers", default=None, help="JSON-файл с ответами на уточняющие вопросы {\"Q-XXXXXX\": \"ответ\"}")
    a.add_argument("--fail-under", type=int, default=None, help="код выхода 1, если индекс ниже порога (для CI)")

    e = sub.add_parser("evaluate", help="оценить систему на эталонной разметке (P/R/F1)")
    e.add_argument("file")
    e.add_argument("ground_truth")
    e.add_argument("--llm", action="store_true")
    e.add_argument("--provider", choices=["claude", "gemini"], default=None)
    e.add_argument("--model", default=None)
    e.add_argument("--json", default=None, help="сохранить результаты в JSON")

    w = sub.add_parser("web", help="веб-интерфейс")
    w.add_argument("--host", default="127.0.0.1")
    w.add_argument("--port", type=int, default=8765)

    args = ap.parse_args(argv)

    if args.cmd == "analyze":
        from .orchestrator import Orchestrator
        from .parser import parse_file
        from .report import to_html, to_json, to_markdown
        doc = parse_file(args.file)
        agents = args.agents.split(",") if args.agents else None
        res = Orchestrator(use_llm=args.llm, model=args.model, effort=args.effort, agents=agents, provider=args.provider,
                           jurisdiction=args.jurisdiction).run(
            doc, answers=json.loads(Path(args.answers).read_text(encoding="utf-8")) if args.answers else None)
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        stem = Path(args.file).stem
        written = []
        for fmt in args.format.split(","):
            fmt = fmt.strip()
            content = {"html": to_html, "md": to_markdown, "json": to_json}[fmt](res)
            p = out / f"{stem}_report.{fmt}"
            p.write_text(content, encoding="utf-8")
            written.append(str(p))
        sc = res.severity_counts()
        for w_ in res.warnings:
            print("⚠", w_)
        print(f"Документ: {doc.title}")
        print(f"Режим: {res.mode}; требований: {len(doc.requirements)}; замечаний: {len(res.findings)} "
              f"(крит. {sc['critical']}, выс. {sc['high']}, сред. {sc['medium']}, низ. {sc['low']})")
        print(f"Юрисдикция: {', '.join(res.jurisdiction) or '—'}")
        print(f"Индекс качества: {res.score}/100 — {res.grade}")
        print(f"Уточняющих вопросов заказчику: {len(res.questions)}" + (f"; закрыто ответами: {len(res.resolved)}" if res.resolved else ""))
        print("Отчёты:", *written, sep="\n  ")
        if args.fail_under is not None and res.score < args.fail_under:
            sys.exit(1)

    elif args.cmd == "evaluate":
        from .evaluate import evaluate, format_table
        results = evaluate(args.file, args.ground_truth, use_llm=args.llm, model=args.model, provider=args.provider)
        print(format_table(results))
        m = results["multiagent_rules"]
        if m["missed"]:
            print("\nПропущено (multiagent_rules):")
            for g in m["missed"]:
                print("  -", g.get("req_id"), g.get("criterion", ""), g.get("key", ""), g.get("note", ""))
        if args.json:
            Path(args.json).write_text(json.dumps(results, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    elif args.cmd == "web":
        from .web import serve
        serve(args.host, args.port)
