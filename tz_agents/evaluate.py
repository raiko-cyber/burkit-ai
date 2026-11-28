"""Оценка качества системы: Precision / Recall / F1 на эталонной разметке дефектов."""
from __future__ import annotations

import json
import time
from pathlib import Path

from .agents import REGISTRY
from .models import DOC
from .orchestrator import Orchestrator
from .parser import parse_file


def load_ground_truth(path) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))["items"]


def _resolve(doc, item) -> str:
    if "req_id" in item:
        return item["req_id"]
    for r in doc.requirements:
        if item["text"].lower() in r.text.lower():
            return r.id
    raise ValueError(f"Эталон: не найдено требование с текстом «{item['text']}»")


def match(doc, findings, gt) -> dict:
    gold = []
    for g in gt:
        rid = _resolve(doc, g)
        gold.append({**g, "req_id": rid})

    def hits(f, g):
        if g["req_id"] == DOC:
            return f.req_id == DOC and f.key == g["key"]
        return f.req_id == g["req_id"] and f.criterion == g["criterion"]

    tp_f = [f for f in findings if any(hits(f, g) for g in gold)]
    found = [g for g in gold if any(hits(f, g) for f in findings)]
    missed = [g for g in gold if g not in found]
    fps = [f for f in findings if f not in tp_f]

    def prf(fs, gs, tpf, fg):
        p = len(tpf) / len(fs) if fs else 0.0
        r = len(fg) / len(gs) if gs else 0.0
        f1 = 2 * p * r / (p + r) if p + r else 0.0
        return {"precision": round(p, 3), "recall": round(r, 3), "f1": round(f1, 3),
                "findings": len(fs), "gold": len(gs), "tp": len(tpf)}

    req_f = [f for f in findings if f.req_id != DOC]
    doc_f = [f for f in findings if f.req_id == DOC]
    # Мягкое совпадение: замечание к требованию, в котором действительно есть эталонный дефект,
    # но отнесённое к другому критерию (например, «ПДн за рубежом» как ИБ вместо регуляторики).
    gold_reqs = {g["req_id"] for g in gold if g["req_id"] != DOC}
    soft_tp = [f for f in findings if f in tp_f or (f.req_id != DOC and f.req_id in gold_reqs)]
    soft_found = [g for g in gold if g in found or (g["req_id"] != DOC and any(f.req_id == g["req_id"] for f in findings))]
    return {
        "lenient": prf(findings, gold, soft_tp, soft_found),
        "overall": prf(findings, gold, tp_f, found),
        "requirement_level": prf(req_f, [g for g in gold if g["req_id"] != DOC],
                                 [f for f in tp_f if f.req_id != DOC], [g for g in found if g["req_id"] != DOC]),
        "document_level": prf(doc_f, [g for g in gold if g["req_id"] == DOC],
                              [f for f in tp_f if f.req_id == DOC], [g for g in found if g["req_id"] == DOC]),
        "missed": missed,
        "false_positives": [{"req_id": f.req_id, "criterion": f.criterion, "message": f.message} for f in fps],
    }


CONFIGS = {
    "baseline_linguistic": {"agents": ["linguistic"], "critic": False,
                            "title": "Базовый: только словарь «слабых» слов"},
    "multiagent_rules": {"agents": None, "critic": True,
                         "title": "Мультиагентная система (правила + RAG + критик)"},
}


def evaluate(doc_path, gt_path, use_llm=False, model=None, ablation=True, provider=None) -> dict:
    doc = parse_file(doc_path)
    gt = load_ground_truth(gt_path)
    configs = dict(CONFIGS)
    if use_llm:
        configs["multiagent_llm"] = {"agents": None, "critic": True, "llm": True,
                                     "title": "Мультиагентная система + LLM"}
    results = {}
    for name, cfg in configs.items():
        t0 = time.perf_counter()
        orch = Orchestrator(use_llm=cfg.get("llm", False), model=model, agents=cfg["agents"], critic=cfg["critic"],
                            provider=provider)
        res = orch.run(doc)
        m = match(doc, res.findings, gt)
        m["title"] = cfg["title"] + (f" ({orch.llm.model})" if cfg.get("llm") and orch.llm is not None else "")
        m["time_s"] = round(time.perf_counter() - t0, 2)
        m["warnings"] = res.warnings
        results[name] = m
    if ablation:
        abl = {}
        for agent in REGISTRY:
            names = [a for a in REGISTRY if a != agent]
            res = Orchestrator(agents=names).run(doc)
            abl[agent] = match(doc, res.findings, gt)["overall"]
        results["ablation"] = abl
    return results


def format_table(results: dict) -> str:
    lines = ["Конфигурация                                         |  P     R     F1   | найдено/эталон",
             "-" * 92]
    for name, m in results.items():
        if name == "ablation":
            continue
        o = m["overall"]
        lines.append(f"{m['title'][:52]:<52} | {o['precision']:.2f}  {o['recall']:.2f}  {o['f1']:.2f} | "
                     f"{o['tp']}/{o['findings']} верных, покрыто эталона {round(o['recall'] * o['gold'])}/{o['gold']}")
        for lvl, label in (("requirement_level", "  уровень требований"), ("document_level", "  уровень документа"),
                           ("lenient", "  мягкое совпадение (критерий не учитывается)")):
            x = m[lvl]
            lines.append(f"{label:<52} | {x['precision']:.2f}  {x['recall']:.2f}  {x['f1']:.2f} |")
    if "ablation" in results:
        lines += ["", "Абляция (вклад агента: F1 без него)", "-" * 50]
        full = results["multiagent_rules"]["overall"]["f1"]
        for agent, o in results["ablation"].items():
            lines.append(f"без {agent:<14} F1={o['f1']:.2f}  (Δ {o['f1'] - full:+.2f}, recall {o['recall']:.2f})")
    return "\n".join(lines)
