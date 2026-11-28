"""Веб-интерфейс на стандартной библиотеке: загрузка ТЗ и просмотр отчёта."""
from __future__ import annotations

import base64
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .orchestrator import Orchestrator
from .parser import load_bytes, parse_text
from .brand import LOGO_DATA_URI, NAME, SLOGAN
from .report import to_html

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"
SAMPLES = {
    "sbp": ("Переводы СБП (Россия)", "tz_sbp_transfers.md"),
    "loans": ("Онлайн-микрозаймы (Россия)", "tz_microloans_holdout.md"),
    "onboarding": ("Открытие счёта (Россия)", "tz_onboarding_holdout2.md"),
    "kz": ("Переводы в тенге (Казахстан)", "tz_kz_transfers_demo.md"),
}
BACK = ('<a href="/" style="position:fixed;top:14px;right:18px;z-index:9;background:#1849a9;color:#fff;'
        'padding:8px 14px;border-radius:8px;text-decoration:none;font:14px system-ui">← Новая проверка</a>')

PAGE = """<!doctype html><html lang="ru"><head><meta charset="utf-8"><title>Burkit AI — проверка качества ТЗ</title><link rel="icon" href="__LOGO__">
<style>body{font:15px/1.5 system-ui,Segoe UI,sans-serif;max-width:900px;margin:40px auto;padding:0 20px;color:#1d2433}
h1{font-size:24px}.card{border:1px solid #e4e7ec;border-radius:12px;padding:20px;margin:16px 0}
textarea{width:100%;height:220px;font:13px monospace;border:1px solid #d0d5dd;border-radius:8px;padding:8px}
button{background:#1849a9;color:#fff;border:0;border-radius:8px;padding:10px 18px;font-size:15px;cursor:pointer}
button.sec{background:#f2f4f7;color:#1d2433}.muted{color:#667085}#st{margin-left:10px}</style></head><body>
<div style="display:flex;align-items:center;gap:14px"><img src="__LOGO__" width="56" height="56" alt="Burkit AI">
<div><h1 style="margin:0">Burkit AI</h1><div class="muted">зоркий взгляд на каждое требование · проверка качества ТЗ в финтехе</div></div></div>
<p class="muted">Агенты: лингвистический, полноты, непротиворечивости, compliance (законы РФ и Казахстана, PCI DSS), ИБ и NFR,
тестируемости, трассируемости и агент-критик.</p>
<div class="card">
<p><b>1.</b> Загрузите файл (.md, .txt, .docx, .pdf) или вставьте текст:</p>
<input type="file" id="file" accept=".md,.txt,.docx,.pdf"><br><br>
<textarea id="txt" placeholder="…или вставьте текст ТЗ"></textarea>
<p><label><input type="checkbox" id="llm"> Использовать LLM-агентов</label>
<select id="prov"><option value="gemini">Gemini (бесплатно, GEMINI_API_KEY)</option><option value="claude">Claude (ANTHROPIC_API_KEY)</option></select></p>
<button onclick="go()">Проверить</button><span id="st" class="muted"></span>
</div>
<div class="card">
<p><b>2.</b> Или выберите готовое демо-ТЗ:</p>
<select id="demo">__OPTIONS__</select> <button class="sec" onclick="sample()">Проверить демо-ТЗ</button>
</div>
<script>
async function send(body){document.getElementById('st').textContent=' ⏳ Агенты работают… (с Gemini — до 1–2 минут)';
 const r=await fetch('/analyze',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
 const j=await r.json(); if(j.error){document.getElementById('st').textContent='Ошибка: '+j.error;return}
 document.open();document.write(j.html);document.close();}
function opts(){return {llm:document.getElementById('llm').checked,provider:document.getElementById('prov').value}}
function go(){const f=document.getElementById('file').files[0];
 if(f){const rd=new FileReader();rd.onload=()=>send({filename:f.name,data:rd.result.split(',')[1],...opts()});rd.readAsDataURL(f);}
 else{const t=document.getElementById('txt').value;if(!t.trim()){alert('Нет текста');return}send({filename:'input.md',text:t,...opts()});}}
function sample(){send({sample:document.getElementById('demo').value,...opts()});}
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body: bytes, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            opts = "".join(f'<option value="{k}">{t}</option>' for k, (t, _) in SAMPLES.items())
            page = PAGE.replace("__OPTIONS__", opts).replace("__LOGO__", LOGO_DATA_URI)
            self._send(200, page.encode("utf-8"), "text/html; charset=utf-8")
        else:
            self._send(404, b"not found", "text/plain")

    def do_POST(self):
        if self.path != "/analyze":
            return self._send(404, b"not found", "text/plain")
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > 50 * 1024 * 1024:
                raise ValueError("Файл больше 50 МБ")
            req = json.loads(self.rfile.read(n))
            if req.get("sample"):
                key = req["sample"] if req["sample"] in SAMPLES else "sbp"
                path = SAMPLES_DIR / SAMPLES[key][1]
                name, text = path.name, path.read_text(encoding="utf-8")
            elif "data" in req:
                name = req.get("filename", "upload.md")
                text = load_bytes(name, base64.b64decode(req["data"]))
            else:
                name, text = req.get("filename", "input.md"), req.get("text", "")
            doc = parse_text(text, source=name)
            res = Orchestrator(use_llm=bool(req.get("llm")), provider=req.get("provider")).run(
                doc, answers=req.get("answers") or None, previous_score=req.get("previous_score"))
            payload = {"filename": name, "text": text, "llm": bool(req.get("llm")), "provider": req.get("provider")}
            html = to_html(res, interactive=payload).replace("<body>", "<body>" + BACK, 1)
            body = json.dumps({"html": html}, ensure_ascii=False).encode("utf-8")
            self._send(200, body, "application/json; charset=utf-8")
        except Exception as e:  # отчёт об ошибке пользователю
            self._send(400, json.dumps({"error": str(e)}, ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8")

    def log_message(self, fmt, *args):
        pass


def serve(host="127.0.0.1", port=8765):
    srv = ThreadingHTTPServer((host, port), Handler)
    print(f"{NAME} — {SLOGAN}")
    print(f"Веб-интерфейс: http://{host}:{port}  (Ctrl+C — остановить)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
