import sys; sys.path.insert(0, r"C:\\Users\\raikh\\tz-ai-agents\\")
from tz_agents.orchestrator import Orchestrator
from tz_agents.parser import parse_file
from tz_agents.report import to_html
import re
doc = parse_file(r"C:/Users/raikh/tz-ai-agents/samples/tz_kz_transfers_demo.md"); doc.source = "tz_kz_transfers_demo.md"
r1 = Orchestrator().run(doc)
q = r1.questions
ans = {q[0].id: q[0].options[0], q[2].id: q[2].options[0]}
r2 = Orchestrator().run(doc, answers=ans, previous_score=r1.score)
html = to_html(r2, interactive={"filename": "kz.md", "text": "", "llm": False, "provider": None})
html = re.sub(r'<div class="grid">[\s\S]*?<h2>Уточняющие вопросы заказчику</h2>', '<h2>Уточняющие вопросы заказчику</h2>', html)
open(r"C:/Users/raikh/tz-ai-agents/docs/_build/qonly.html", "w", encoding="utf-8").write(html)
print(r1.score, "->", r2.score, len(r2.resolved))
