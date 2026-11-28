"""Формирование отчётов: HTML (интерактивный), Markdown, JSON."""
from __future__ import annotations

import datetime as dt
import json
from html import escape

from .brand import LOGO_DATA_URI, NAME, SLOGAN
from .models import DOC, SEVERITY_RU, AnalysisResult

SEV_COLOR = {"critical": "#b42318", "high": "#dc6803", "medium": "#ca8a04", "low": "#2e7d6b"}


def to_json(res: AnalysisResult) -> str:
    return json.dumps(res.to_dict(), ensure_ascii=False, indent=2)


def to_markdown(res: AnalysisResult) -> str:
    sc = res.severity_counts()
    out = [f"# {NAME} · Отчёт о качестве ТЗ: {res.document.title}", "",
           f"- Источник: `{res.document.source}`",
           f"- Режим: {res.mode}",
           f"- Требований выделено: {len(res.document.requirements)}",
           f"- Законодательство: {', '.join(res.jurisdiction) or '—'}",
           f"- **Индекс качества: {res.score}/100 — {res.grade}**",
           f"- Замечаний: {len(res.findings)} (критических {sc['critical']}, высоких {sc['high']}, "
           f"средних {sc['medium']}, низких {sc['low']})", ""]
    if res.warnings:
        out += ["> " + w for w in res.warnings] + [""]
    out += ["## Оценка по критериям", "", "| Критерий | Оценка |", "|---|---|"]
    out += [f"| {c} | {s} |" for c, s in res.criterion_scores.items()]
    out += ["", "## Замечания", "", "| # | Требование | Критерий | Важность | Замечание | Рекомендация | Основание |",
            "|---|---|---|---|---|---|---|"]
    for i, f in enumerate(res.findings, 1):
        cell = lambda s: (s or "").replace("|", "\\|").replace("\n", " ")
        out.append(f"| {i} | {f.req_id if f.req_id != DOC else 'Документ'} | {f.criterion} | {SEVERITY_RU[f.severity]} | "
                   f"{cell(f.message)} | {cell(f.recommendation)} | {cell(f.reference)} |")
    out += ["", "## Матрица соответствия НПА", ""]
    for row in res.compliance_matrix:
        if not row["applicable"]:
            continue
        ok = sum(1 for c in row["controls"] if c["status"] == "covered")
        out.append(f"- **{row['short']}** — покрыто {ok}/{len(row['controls'])}")
        for c in row["controls"]:
            mark = {"covered": "✅", "missing": "❌", "violated": "⛔"}[c["status"]]
            out.append(f"  - {mark} {c['name']} ({c['clause']})")
    if res.questions:
        out += ["", "## Уточняющие вопросы заказчику (протокол уточнений)", ""]
        for i, q in enumerate(res.questions, 1):
            where = "Документ" if q.req_id == DOC else q.req_id
            out.append(f"{i}. **[{where} · {SEVERITY_RU[q.severity]}]** {q.question}")
            out.append(f"   - Варианты: " + " / ".join(q.options))
            out.append(f"   - Ответ заказчика: {q.answer or '_______________'}")
    out += ["", "## Критерии приёмки (Given / When / Then)", ""]
    for a in res.acceptance:
        out.append(f"- **{a.req_id}** — *Дано:* {a.given}; *Когда:* {a.when}; *Тогда:* {a.then}")
    return "\n".join(out) + "\n"


def _questions_html(res: AnalysisResult, interactive: bool) -> str:
    e = lambda s: escape(str(s or ""))
    if not res.questions:
        return ""
    rows = []
    for i, q in enumerate(res.questions, 1):
        where = "Документ" if q.req_id == DOC else q.req_id
        badge = f'<span class="sev" style="background:{SEV_COLOR[q.severity]}">{SEVERITY_RU[q.severity]}</span>'
        src = ' <span class="muted small">· LLM</span>' if q.source == "llm" else ""
        if q.answer:
            src += ' <span class="sev" style="background:#2e7d6b">✅ отвечено</span>'
        if interactive:
            opts = "".join(
                f'<label class="opt"><input type="radio" name="{e(q.id)}" value="{e(o)}"> {e(o)}</label>' for o in q.options)
            ctrl = (f'<div class="opts">{opts}</div>'
                    f'<input class="own" data-q="{e(q.id)}" placeholder="или свой ответ…" value="{e(q.answer)}">')
        elif q.answer:
            ctrl = f'<div class="ans">✅ Ответ заказчика: {e(q.answer)}</div>'
        else:
            ctrl = '<div class="opts">' + "".join(f'<span class="chip">{e(o)}</span>' for o in q.options) + "</div>"
        rows.append(f'<div class="q" data-qid="{e(q.id)}"><div class="qh"><b>{i}. {e(where)}</b> {badge}{src}'
                    f' <span class="muted small">· {e(q.criterion)}</span></div>'
                    f'<div class="qt">{e(q.question)}</div><div class="muted small">Зачем: {e(q.why)}</div>{ctrl}</div>')
    btn = ('<div class="qbar"><button onclick="sendAnswers()">Отправить ответы и перепроверить ТЗ</button>'
           ' <span id="qst" class="muted"></span></div>') if interactive else ""
    return ("<h2>Уточняющие вопросы заказчику</h2>"
            f'<p class="muted">Агент уточняющих вопросов сформулировал {len(res.questions)} вопросов по найденным дефектам'
            + (" — выберите вариант или напишите свой ответ; после перепроверки закрытые дефекты уйдут из отчёта, а индекс пересчитается." if interactive else ".")
            + "</p>" + btn + "".join(rows) + btn)


def to_html(res: AnalysisResult, interactive: dict | None = None) -> str:
    e = lambda s: escape(str(s or ""))
    sc = res.severity_counts()
    score_color = "#2e7d6b" if res.score >= 85 else "#ca8a04" if res.score >= 65 else "#b42318"
    reqs = {r.id: r for r in res.document.requirements}

    crit_rows = "".join(
        f'<div class="bar"><span class="bl">{e(c)}</span><span class="bt"><i style="width:{s}%;'
        f'background:{"#2e7d6b" if s >= 85 else "#ca8a04" if s >= 65 else "#b42318"}"></i></span><b>{s}</b></div>'
        for c, s in res.criterion_scores.items())

    rows = []
    for i, f in enumerate(res.findings, 1):
        r = reqs.get(f.req_id)
        where = f'<b>{e(f.req_id)}</b><div class="muted">{e(r.section if r else "")}</div>' if f.req_id != DOC else "<b>Документ</b>"
        quote = f'<div class="quote">«{e(f.quote)}»</div>' if f.quote else ""
        basis = (f'<details><summary>Обоснование (база знаний)</summary><div class="basis">{e(f.basis)}</div></details>'
                 if f.basis else "")
        note = f'<div class="note">🧑‍⚖️ {e(f.critic_note)}</div>' if f.critic_note else ""
        rows.append(
            f'<tr data-sev="{f.severity}" data-crit="{e(f.criterion)}" data-src="{e(f.source)}">'
            f'<td>{i}</td><td>{where}</td><td>{e(f.criterion)}</td>'
            f'<td><span class="sev" style="background:{SEV_COLOR[f.severity]}">{SEVERITY_RU[f.severity]}</span></td>'
            f'<td>{e(f.message)}{quote}{note}</td><td>{e(f.recommendation)}</td>'
            f'<td>{e(f.reference)}{basis}</td><td class="muted">{e(f.agent)}<br>{e(f.source)}</td></tr>')

    comp = []
    for row in res.compliance_matrix:
        if not row["applicable"]:
            comp.append(f'<tr class="na"><td>{e(row["short"])}</td><td colspan="2" class="muted">не применимо ({e(row.get("reason") or "нет признаков")})</td></tr>')
            continue
        ok = sum(1 for c in row["controls"] if c["status"] == "covered")
        items = "".join(
            f'<li class="{c["status"]}">{ {"covered": "✅", "missing": "❌", "violated": "⛔"}[c["status"]] } '
            f'{e(c["name"])} <span class="muted">({e(c["clause"])})</span></li>' for c in row["controls"])
        comp.append(f'<tr><td><b>{e(row["short"])}</b><div class="muted small">{e(row["title"])}</div></td>'
                    f'<td>{ok}/{len(row["controls"])}</td><td><ul>{items}</ul></td></tr>')

    ac = "".join(f'<tr><td><b>{e(a.req_id)}</b></td><td>{e(a.given)}</td><td>{e(a.when)}</td><td>{e(a.then)}</td>'
                 f'<td class="muted">{e(a.source)}</td></tr>' for a in res.acceptance)
    agents = "".join(
        f'<tr><td>{e(s.get("title", k))}</td><td>{s.get("rules", "")}</td><td>{s.get("llm", "")}</td>'
        f'<td>{s.get("time_ms", "")}</td></tr>'
        for k, s in res.agent_stats.items() if k != "llm_usage")
    usage = res.agent_stats.get("llm_usage")
    usage_html = (f'<p class="muted">LLM: {e(usage["model"])}, запросов {usage["requests"]}, '
                  f'вход {usage["input_tokens"]} ток., выход {usage["output_tokens"]} ток., '
                  f'из кэша {usage["cache_read_input_tokens"]} ток.</p>') if usage else ""
    warn = "".join(f'<div class="warn">⚠ {e(w)}</div>' for w in res.warnings)
    rejected = "".join(f'<li><b>{e(f.req_id)}</b> · {e(f.criterion)} · {e(f.message)} '
                       f'<span class="muted">— {e(f.critic_note)}</span></li>' for f in res.rejected)
    crit_opts = "".join(f'<option>{e(c)}</option>' for c in res.criterion_scores)
    questions_html = _questions_html(res, interactive is not None)
    delta = ""
    if res.previous_score is not None:
        diff = res.score - res.previous_score
        delta = (f'<div class="delta">После уточнений: индекс <b>{res.previous_score} → {res.score}</b> '
                 f'({"+" if diff >= 0 else ""}{diff}), закрыто дефектов ответами заказчика: <b>{len(res.resolved)}</b></div>')
    resolved_html = ("<h2>Закрыто уточнениями заказчика</h2><ul>" + "".join(
        f'<li><b>{e(f.req_id)}</b> · {e(f.criterion)} · {e(f.message)} <span class="muted">— {e(f.critic_note)}</span></li>'
        for f in res.resolved) + "</ul>") if res.resolved else ""
    import json as _json
    payload_js = ("<script>window.__payload=" + _json.dumps(interactive, ensure_ascii=False).replace("</", "<\\/") + ";</script>") if interactive else ""
    domains = ", ".join(res.domains) or "не определены"
    jur_names = {"RU": "РФ", "KZ": "Казахстан", "INTL": "междунар."}
    jur = ", ".join(jur_names.get(j, j) for j in res.jurisdiction) or "—"

    return f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{NAME} · Отчёт о качестве ТЗ — {e(res.document.title)}</title><link rel="icon" href="{LOGO_DATA_URI}">
<style>
:root{{--bg:#f6f7f9;--card:#fff;--ink:#1d2433;--muted:#667085;--line:#e4e7ec;--acc:#1849a9}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0f1419;--card:#171d24;--ink:#e6e8eb;--muted:#98a2b3;--line:#2b333d;--acc:#7aa2f7}}}}
*{{box-sizing:border-box}}body{{margin:0;font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--ink)}}
.wrap{{max-width:1280px;margin:0 auto;padding:28px 20px 60px}}
h1{{font-size:24px;margin:0 0 4px}}h2{{font-size:18px;margin:32px 0 12px}}
.muted{{color:var(--muted)}}.small{{font-size:12px}}
.grid{{display:grid;grid-template-columns:260px 1fr 1fr;gap:16px;margin-top:20px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px}}
.score{{font-size:56px;font-weight:700;color:{score_color};line-height:1}}
.sevs{{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}}
.sev{{color:#fff;border-radius:6px;padding:2px 8px;font-size:12px;white-space:nowrap}}
.bar{{display:grid;grid-template-columns:210px 1fr 34px;gap:8px;align-items:center;margin:5px 0;font-size:13px}}
.bt{{background:var(--line);height:8px;border-radius:4px;overflow:hidden}}.bt i{{display:block;height:100%}}
table{{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}}
th,td{{text-align:left;vertical-align:top;padding:9px 10px;border-bottom:1px solid var(--line);font-size:13.5px}}
th{{background:var(--bg);font-weight:600}}
.quote{{margin-top:6px;padding-left:8px;border-left:3px solid var(--line);color:var(--muted);font-style:italic}}
.note{{margin-top:6px;font-size:12px;color:var(--muted)}}
.basis{{font-size:12px;color:var(--muted);margin-top:4px}}
details summary{{cursor:pointer;color:var(--acc);font-size:12px;margin-top:4px}}
.filters{{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:10px}}
select,input{{padding:6px 8px;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--ink)}}
ul{{margin:0;padding-left:18px}}li.missing{{color:#b42318}}li.violated{{color:#b42318;font-weight:600}}
tr.na td{{opacity:.6}}
.q{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin:10px 0}}
.qt{{margin:6px 0 4px;font-size:15px}}.opts{{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}}
.opt,.chip{{border:1px solid var(--line);border-radius:999px;padding:5px 12px;font-size:13px;cursor:pointer}}
.opt:has(input:checked){{border-color:var(--acc);background:rgba(24,73,169,.12)}}
.own{{margin-top:8px;width:100%;max-width:560px}}.ans{{margin-top:8px;color:#2e7d6b}}
.qbar{{margin:12px 0}}.qbar button{{background:#1849a9;color:#fff;border:0;border-radius:8px;padding:10px 16px;font-size:15px;cursor:pointer}}
.delta{{background:#d1fadf;color:#05603a;padding:10px 14px;border-radius:8px;margin-top:12px}}.warn{{background:#fef0c7;color:#7a2e0e;padding:8px 12px;border-radius:8px;margin-top:10px}}
@media(max-width:900px){{.grid{{grid-template-columns:1fr}}}}
</style></head><body><div class="wrap">
<div style="display:flex;align-items:center;gap:12px;margin-bottom:6px"><img src="{LOGO_DATA_URI}" width="44" height="44" alt="{NAME}">
<div><b style="font-size:15px">{NAME}</b> <span class="muted small">· {SLOGAN}</span></div></div>
<h1>Отчёт о качестве технического задания</h1>
<div class="muted">{e(res.document.title)} · {e(res.document.source)} · {dt.datetime.now():%d.%m.%Y %H:%M} · режим: {e(res.mode)}</div>
{warn}{delta}
<div class="grid">
 <div class="card"><div class="muted">Индекс качества</div><div class="score">{res.score}</div>
  <div><b>{e(res.grade)}</b></div>
  <div class="muted small" style="margin-top:8px">Требований: {len(res.document.requirements)} · замечаний: {len(res.findings)}<br>Домены: {e(domains)}<br>Законодательство: {e(jur)}</div>
  <div class="sevs">{"".join(f'<span class="sev" style="background:{SEV_COLOR[s]}">{SEVERITY_RU[s]}: {n}</span>' for s, n in sc.items())}</div></div>
 <div class="card"><div class="muted" style="margin-bottom:6px">Оценка по критериям ISO/IEC/IEEE 29148</div>{crit_rows}</div>
 <div class="card"><div class="muted" style="margin-bottom:6px">Агенты</div>
  <table style="border:0"><tr><th>Агент</th><th>Правила</th><th>LLM</th><th>мс</th></tr>{agents}</table>{usage_html}</div>
</div>

{questions_html}

<h2>Замечания</h2>
<div class="filters">
 <select id="fs"><option value="">Любая важность</option><option value="critical">Критическая</option><option value="high">Высокая</option><option value="medium">Средняя</option><option value="low">Низкая</option></select>
 <select id="fc"><option value="">Любой критерий</option>{crit_opts}</select>
 <input id="fq" placeholder="Поиск по тексту…" size="30">
 <span id="cnt" class="muted"></span>
</div>
<table id="ft"><thead><tr><th>#</th><th>Где</th><th>Критерий</th><th>Важность</th><th>Замечание</th><th>Рекомендация</th><th>Основание</th><th>Агент</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table>

{resolved_html}

<h2>Матрица соответствия нормативным требованиям</h2>
<table><thead><tr><th style="width:280px">Документ</th><th>Покрытие</th><th>Контроли</th></tr></thead><tbody>{"".join(comp)}</tbody></table>

<h2>Критерии приёмки (Given / When / Then)</h2>
<table><thead><tr><th>ID</th><th>Дано</th><th>Когда</th><th>Тогда</th><th>Источник</th></tr></thead><tbody>{ac}</tbody></table>

{"<h2>Отклонено агентом-критиком</h2><ul>" + rejected + "</ul>" if rejected else ""}

<p class="muted small" style="margin-top:30px">Отчёт сформирован мультиагентной системой {NAME}. Замечания носят рекомендательный характер;
окончательное решение принимает аналитик (human-in-the-loop). База знаний НПА — демонстрационная и требует актуализации комплаенс-службой.</p>
</div>
<script>
const fs=document.getElementById('fs'),fc=document.getElementById('fc'),fq=document.getElementById('fq'),cnt=document.getElementById('cnt');
function apply(){{let n=0;document.querySelectorAll('#ft tbody tr').forEach(tr=>{{
 const ok=(!fs.value||tr.dataset.sev===fs.value)&&(!fc.value||tr.dataset.crit===fc.value)&&(!fq.value||tr.innerText.toLowerCase().includes(fq.value.toLowerCase()));
 tr.style.display=ok?'':'none';if(ok)n++;}});cnt.textContent='Показано: '+n;}}
[fs,fc].forEach(x=>x.onchange=apply);fq.oninput=apply;apply();
async function sendAnswers(){{
 const answers={{}};
 document.querySelectorAll('.q').forEach(b=>{{const id=b.dataset.qid;const own=b.querySelector('.own');
  const r=b.querySelector('input[type=radio]:checked');const v=(own&&own.value.trim())||(r&&r.value)||'';if(v)answers[id]=v;}});
 if(!Object.keys(answers).length){{alert('Ответьте хотя бы на один вопрос');return;}}
 document.querySelectorAll('#qst').forEach(x=>x.textContent=' ⏳ Перепроверяю с учётом ответов…');
 const body=Object.assign({{}},window.__payload,{{answers,previous_score:{res.score}}});
 const r=await fetch('/analyze',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(body)}});
 const j=await r.json();if(j.error){{alert(j.error);return;}}document.open();document.write(j.html);document.close();window.scrollTo(0,0);}}
</script>{payload_js}</body></html>"""
