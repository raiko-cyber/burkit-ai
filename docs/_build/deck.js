
const pptxgen = require("pptxgenjs");
const React = require("react");
const RDS = require("react-dom/server");
const fs = require("fs");
const fa = require("react-icons/fa6");
const gi = require("react-icons/gi");
const { applyTheme } = require(process.argv[3] + "/scripts/apply_theme.js");

const THEME = { name: "KZ Fintech", headFontFace: "Cambria", bodyFontFace: "Calibri",
  colors: { dk1: "0B1F33", lt1: "FFFFFF", dk2: "12355B", lt2: "EEF4F8",
    accent1: "00AFCA", accent2: "FEC50C", accent3: "2E8B6E", accent4: "C0392B", accent5: "5B7A99", accent6: "8FD3E0",
    hlink: "00AFCA", folHlink: "5B7A99" } };
const HEX = THEME.colors;

function iconFile(name) {
  return "image/png;base64," + fs.readFileSync(__dirname + "/icons/" + name + ".png").toString("base64");
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  pres.author = "Қайранбекова Райхан Саматкызы";
  pres.title = "AI-агенты для проверки качества ТЗ в финтехе";
  const C = pres.SchemeColor;
  const W = 13.333;

  pres.defineSlideMaster({ title: "TITLE_DARK", background: { color: HEX.dk1 },
    objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.8, y: 1.55, w: 11.7, h: 2.1,
      fontFace: THEME.headFontFace, fontSize: 38, bold: true, color: C.background1, valign: "top", align: "left", margin: 0 }, text: "" } }] });
  pres.defineSlideMaster({ title: "CONTENT", background: { color: HEX.lt1 },
    margin: [0.5, 0.6, 0.6, 0.6],
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.85,
        fontFace: THEME.headFontFace, fontSize: 32, bold: true, color: C.text1, valign: "middle", margin: 0 }, text: "" } },
      { text: { text: "Қайранбекова Р. · Burkit AI — проверка качества ТЗ в финтехе",
        options: { x: 0.6, y: 7.0, w: 8, h: 0.3, fontSize: 10, color: C.accent5, margin: 0 } } },
    ],
    slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: C.accent5, align: "right" } });

  // reusable bits
  const ic = new Proxy({}, { get: (_, k) => iconFile(k) });
  const icNavy = { arrowR: iconFile("arrowR_navy") };
  function badge(slide, key, x, y, d = 0.7, fill = C.accent1) {
    slide.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { type: "none" }, objectName: "badge-" + key });
    const p = d * 0.27;
    slide.addImage({ data: ic[key], x: x + p, y: y + p, w: d - 2 * p, h: d - 2 * p, objectName: "icon-" + key });
  }
  function card(slide, x, y, w, h, fill = C.background2, name = "card") {
    slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: fill }, line: { type: "none" }, objectName: name });
  }
  const T = (slide, text, o) => slide.addText(text, Object.assign({ isTextBox: true, margin: 0, fontSize: 16, color: C.text1, valign: "top" }, o));

  // ---------- 1. Титул ----------
  pres.addSection({ title: "Введение" });
  let s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Введение" });
  T(s, "[Тип работы: курсовая работа / ВКР / статья]", { x: 0.8, y: 0.6, w: 8, h: 0.4, fontSize: 14, color: C.accent2, bold: true });
  s.addText("Применение AI-агентов для анализа и проверки качества технических заданий в сфере финтеха", { placeholder: "title" });
  s.addImage({ path: __dirname + "/../burkit-logo.png", x: 11.25, y: 0.45, w: 1.45, h: 1.45, objectName: "burkit-logo", altText: "Логотип Burkit AI: голова беркута" });
  T(s, [{ text: "Burkit AI", options: { bold: true, color: C.accent2 } }, { text: "  —  зоркий взгляд на каждое требование", options: { color: C.accent6, italic: true } }],
    { x: 0.8, y: 3.7, w: 11.5, h: 0.45, fontSize: 20 });
  T(s, [
    { text: "Выполнила: ", options: { color: C.accent6 } },
    { text: "Қайранбекова Райхан Саматкызы", options: { bold: true, color: C.background1, breakLine: true } },
    { text: "студентка 1 курса, группа 6105-26қ1(17), бакалавриат", options: { color: C.background1, breakLine: true } },
    { text: "Научный руководитель: ", options: { color: C.accent6 } },
    { text: "[ФИО, должность, учёная степень]", options: { color: C.background1 } },
  ], { x: 0.8, y: 4.45, w: 7.6, h: 1.4, fontSize: 18, paraSpaceAfter: 4 });
  T(s, [
    { text: "Университет имени Жумабека Ахметулы Ташенева", options: { bold: true, breakLine: true } },
    { text: "Факультет «Жасанды интеллект және инновация»", options: { breakLine: true } },
    { text: "Кафедра [название кафедры]", options: { breakLine: true } },
    { text: "Бағдарламалық қамтамасыз ету инженериясы (Инженерия ПО)", options: { breakLine: true } },
    { text: "Шымкент, 2026" },
  ], { x: 8.6, y: 4.45, w: 4.1, h: 2.4, fontSize: 14, color: C.accent6, paraSpaceAfter: 2 });
  s.addNotes("Здравствуйте! Меня зовут Райхан Қайранбекова, я студентка первого курса направления «Инженерия программного обеспечения». Тема моей работы — применение AI-агентов для анализа и проверки качества технических заданий в сфере финтеха. Свою систему я назвала Burkit AI — от казахского «бүркіт», беркут. Беркут — символ Казахстана, он видит добычу с огромной высоты. Так и моя система замечает ошибки в ТЗ, которые человек легко пропускает.");

  // ---------- 2. Об авторе ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Введение" });
  s.addText("Об авторе", { placeholder: "title" });
  s.addShape(pres.shapes.OVAL, { x: 0.8, y: 1.6, w: 2.6, h: 2.6, fill: { color: C.text1 }, line: { color: C.accent2, width: 3 }, objectName: "avatar" });
  T(s, "РҚ", { x: 0.8, y: 1.6, w: 2.6, h: 2.6, fontSize: 60, bold: true, color: C.accent2, align: "center", valign: "middle", fontFace: THEME.headFontFace });
  T(s, "Райхан Қайранбекова", { x: 0.6, y: 4.4, w: 3.0, h: 0.5, fontSize: 20, bold: true, align: "center" });
  T(s, "Инженерия ПО · 1 курс\nУниверситет им. Ж. А. Ташенева", { x: 0.6, y: 4.9, w: 3.0, h: 0.8, fontSize: 14, color: C.accent5, align: "center" });
  const rows = [
    ["brain", "Интересы", "IT, программирование и искусственный интеллект. Сама собираю дроны."],
    ["users", "Командный проект", "Proof of Build — участвую в команде разработчиков."],
    ["eye", "Raiko-Your Eye", "Собственный проект в области компьютерного зрения."],
    ["music", "«Ауадағы ішектер»", "Веб-камера превращает руку в музыкальный инструмент."],
    ["globe", "Портфолио", "raiko-cyber.github.io/portfolio"],
  ];
  rows.forEach(([k, h, t], i) => {
    const y = 1.45 + i * 1.08;
    badge(s, k, 4.4, y, 0.7, i === 0 ? C.accent2 : C.accent1);
    T(s, h, { x: 5.3, y: y - 0.02, w: 7.4, h: 0.38, fontSize: 18, bold: true });
    T(s, t, { x: 5.3, y: y + 0.36, w: 7.4, h: 0.4, fontSize: 15, color: C.text2,
      hyperlink: k === "globe" ? { url: "https://raiko-cyber.github.io/portfolio" } : undefined });
  });
  s.addNotes("Немного о себе. Я увлекаюсь IT, программированием и искусственным интеллектом, сама собираю дроны. Участвую в командном проекте Proof of Build. Мои проекты: Raiko-Your Eye и «Ауадағы ішектер» — в нём веб-камера превращает движение руки в музыкальный инструмент. Все работы собраны в портфолио. Интерес к ИИ и привёл меня к теме AI-агентов.");

  // ---------- 3. Проблема ----------
  pres.addSection({ title: "Проблема и цель" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Проблема и цель" });
  s.addText("Ошибка в ТЗ дорого обходится финтех-компании", { placeholder: "title" });
  const stats = [["×10–100", "дороже исправить дефект требований на поздних этапах, чем на этапе ТЗ (B. Boehm)"],
    ["100–300", "страниц может занимать ТЗ платёжной системы — ручное ревью медленное и субъективное"],
    ["7", "нормативных документов и стандартов нужно учитывать в одном ТЗ: законы о ПОД/ФТ, платежах, персональных данных, PCI DSS…"]];
  stats.forEach(([n, t], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 1.5, 3.8, 3.1, C.background2, "stat-" + i);
    T(s, n, { x: x + 0.3, y: 1.75, w: 3.2, h: 1.1, fontSize: 54, bold: true, color: i === 0 ? C.accent4 : C.text2, fontFace: THEME.headFontFace });
    T(s, t, { x: x + 0.3, y: 2.95, w: 3.2, h: 1.5, fontSize: 15, color: C.text1 });
  });
  badge(s, "warn", 0.6, 5.05, 0.6, C.accent2);
  T(s, [{ text: "Типичные дефекты: ", options: { bold: true } },
    { text: "«система должна быстро обрабатывать платежи», лимит 600 000 ₽ в одном разделе и 1 млн ₽ в другом, хранение CVV карты, журналы операций хранятся 1 год вместо 5 лет." }],
    { x: 1.4, y: 5.0, w: 11.3, h: 1.0, fontSize: 16, valign: "middle" });
  s.addNotes("Почему это важно. По данным Боэма, дефект в требованиях на поздних этапах исправить в 10–100 раз дороже. ТЗ платёжных систем занимают сотни страниц, а в финтехе ещё нужно соблюдать законы и стандарты. Внизу — реальные типы дефектов, которые встречаются в ТЗ: размытые формулировки, противоречия, опасные решения и нарушения закона.");

  // ---------- 4. Цель и задачи ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Проблема и цель" });
  s.addText("Цель и задачи работы", { placeholder: "title" });
  card(s, 0.6, 1.45, 12.1, 1.25, C.text1, "goal");
  badge(s, "bullseye", 0.9, 1.72, 0.7, C.accent2);
  T(s, [{ text: "Цель: ", options: { bold: true, color: C.accent2 } },
    { text: "разработать мультиагентную систему, которая автоматически находит дефекты в ТЗ финтех-проектов, и оценить её эффективность", options: { color: C.background1 } }],
    { x: 1.85, y: 1.55, w: 10.6, h: 1.05, fontSize: 19, valign: "middle" });
  const tasks = [["list", "Выделить 9 критериев качества по ISO/IEC/IEEE 29148 и ГОСТ 34.602"],
    ["cubes", "Спроектировать архитектуру из 7 специализированных агентов и критика"],
    ["db", "Собрать базу знаний НПА и подключить RAG-обоснование замечаний"],
    ["brain", "Реализовать режимы «правила» и «правила + LLM» (Gemini / Claude)"],
    ["flask", "Оценить систему метриками Precision, Recall, F1 на размеченных ТЗ"]];
  tasks.forEach(([k, t], i) => {
    const col = i < 3 ? 0 : 1, row = i < 3 ? i : i - 3;
    const x = 0.6 + col * 6.15, y = 3.05 + row * 1.25;
    badge(s, k, x, y, 0.65);
    T(s, (i + 1) + ". " + t, { x: x + 0.85, y, w: 5.1, h: 0.95, fontSize: 16, valign: "middle" });
  });
  s.addNotes("Цель работы — разработать мультиагентную систему, которая автоматически находит дефекты в ТЗ финтех-проектов, и экспериментально оценить её. Для этого я решила пять задач: выделила критерии качества, спроектировала архитектуру, собрала базу знаний, реализовала два режима работы и провела эксперимент.");

  // ---------- 5. Критерии ----------
  pres.addSection({ title: "Решение" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Решение" });
  s.addText("9 критериев качества технического задания", { placeholder: "title" });
  const crit = [["search", "Однозначность", "«быстро», «удобно»"], ["list", "Полнота", "нет отмены и возврата"],
    ["equals", "Непротиворечивость", "600 000 ₽ ≠ 1 млн ₽"], ["check", "Проверяемость", "«работать стабильно»"],
    ["link", "Трассируемость", "ссылка на несуществующий FR-25"], ["layers", "Атомарность", "4 функции в одном пункте"],
    ["scale", "Регуляторика", "журналы 1 год вместо 5 лет"], ["gauge", "Нефункциональные", "нет RTO/RPO, SLA"],
    ["lock", "Безопасность", "CVV, MD5, HTTP"]];
  crit.forEach(([k, h, ex], i) => {
    const col = i % 3, row = Math.floor(i / 3);
    const x = 0.6 + col * 4.1, y = 1.45 + row * 1.8;
    card(s, x, y, 3.8, 1.55, C.background2, "crit-" + i);
    badge(s, k, x + 0.25, y + 0.42, 0.7, row === 2 ? C.text2 : C.accent1);
    T(s, h, { x: x + 1.15, y: y + 0.28, w: 2.5, h: 0.45, fontSize: 18, bold: true });
    T(s, ex, { x: x + 1.15, y: y + 0.75, w: 2.5, h: 0.6, fontSize: 14, color: C.accent5, italic: true });
  });
  s.addNotes("Основа — стандарт ISO/IEC/IEEE 29148 и ГОСТ 34.602. Я выделила девять критериев: шесть общих для любого ТЗ и три, особенно важных в финтехе, — нижний ряд: соответствие законам, нефункциональные требования и безопасность. Под каждым критерием пример дефекта.");

  // ---------- 6. Архитектура ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Решение" });
  s.addText("Архитектура Burkit AI", { placeholder: "title" });
  const flow = [["file", "ТЗ", ".md .docx .pdf"], ["search", "Парсер", "требования + ID"], ["cubes", "Оркестратор", "параллельный запуск"]];
  flow.forEach(([k, h, t], i) => {
    const x = 0.6 + i * 1.95;
    card(s, x, 1.6, 1.6, 2.1, C.background2, "flow-" + i);
    badge(s, k, x + 0.45, 1.8, 0.7, C.text2);
    T(s, h, { x, y: 2.6, w: 1.6, h: 0.4, fontSize: 15, bold: true, align: "center" });
    T(s, t, { x: x + 0.05, y: 3.0, w: 1.5, h: 0.6, fontSize: 11, color: C.accent5, align: "center" });
    if (i < 2) s.addImage({ data: icNavy.arrowR, x: x + 1.65, y: 2.5, w: 0.25, h: 0.25 });
  });
  s.addImage({ data: icNavy.arrowR, x: 6.0, y: 2.5, w: 0.25, h: 0.25 });
  const agents = ["Лингвистический", "Полноты", "Непротиворечивости", "Compliance (НПА)", "ИБ и НФТ", "Тестируемости", "Трассируемости"];
  card(s, 6.35, 1.3, 3.3, 5.3, C.lt2 || C.background2, "agents-box");
  T(s, "7 агентов", { x: 6.55, y: 1.4, w: 2.9, h: 0.4, fontSize: 15, bold: true, color: C.text2 });
  agents.forEach((a, i) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 6.55, y: 1.9 + i * 0.66, w: 2.9, h: 0.52, rectRadius: 0.08,
      fill: { color: i === 3 || i === 4 ? C.accent2 : C.accent1 }, line: { type: "none" }, objectName: "agent-" + i });
    T(s, a, { x: 6.55, y: 1.9 + i * 0.66, w: 2.9, h: 0.52, fontSize: 14, bold: true, align: "center", valign: "middle",
      color: i === 3 || i === 4 ? C.text1 : C.background1 });
  });
  s.addImage({ data: icNavy.arrowR, x: 9.75, y: 2.5, w: 0.25, h: 0.25 });
  const tail = [["gavel", "Агент-критик", "дубли, важность, LLM-судья"], ["db", "RAG + отчёт", "норма, цитата, индекс 0–100"]];
  tail.forEach(([k, h, t], i) => {
    const x = 10.1 + i * 0 , y = 1.6 + i * 2.5;
    card(s, x, y, 2.6, 2.1, i === 0 ? C.text1 : C.background2, "tail-" + i);
    badge(s, k, x + 0.95, y + 0.2, 0.7, C.accent2);
    T(s, h, { x, y: y + 1.0, w: 2.6, h: 0.4, fontSize: 15, bold: true, align: "center", color: i === 0 ? C.background1 : C.text1 });
    T(s, t, { x: x + 0.1, y: y + 1.4, w: 2.4, h: 0.6, fontSize: 12, align: "center", color: i === 0 ? C.accent6 : C.accent5 });
  });
  T(s, [{ text: "Режим LLM: ", options: { bold: true } }, { text: "каждый агент дополнительно задаёт вопрос языковой модели в своей роли и получает ответ строго по JSON-схеме." }],
    { x: 0.6, y: 4.25, w: 5.5, h: 1.3, fontSize: 15 });
  T(s, [{ text: "Отказоустойчивость: ", options: { bold: true } }, { text: "если LLM недоступна, система продолжает работу на правилах." }],
    { x: 0.6, y: 5.5, w: 5.5, h: 1.0, fontSize: 15 });
  s.addNotes("Как устроена система. Документ проходит через парсер, который выделяет отдельные требования. Оркестратор параллельно запускает семь агентов, каждый отвечает за свои критерии. Золотым выделены финтех-агенты — проверка законов и безопасности. Затем агент-критик убирает дубли и ложные срабатывания, а модуль RAG прикрепляет к каждому замечанию фрагмент нормы. На выходе — отчёт с индексом качества.");

  // ---------- 7. Два режима ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Решение" });
  s.addText("Два уровня проверки дополняют друг друга", { placeholder: "title" });
  const cols = [["server", "Правила (офлайн)", C.text2, ["Словари, шаблоны, чек-листы, сравнение чисел", "Бесплатно, мгновенно, детерминированно", "Данные не покидают компьютер", "Не понимает смысл фразы"]],
    ["brain", "Правила + LLM", C.accent1, ["Gemini (бесплатно) или Claude", "Понимает смысл: противоречия, скрытые нарушения", "Ответ по JSON-схеме, защита от prompt-инъекций", "Ответы немного различаются между запусками"]]];
  cols.forEach(([k, h, col, items], i) => {
    const x = 0.6 + i * 6.25;
    card(s, x, 1.45, 5.85, 4.6, C.background2, "mode-" + i);
    badge(s, k, x + 0.35, 1.7, 0.8, col);
    T(s, h, { x: x + 1.35, y: 1.8, w: 4.3, h: 0.6, fontSize: 22, bold: true });
    T(s, items.map((t, j) => ({ text: t, options: { bullet: true, breakLine: j < items.length - 1,
      color: j === items.length - 1 ? C.accent4 : C.text1 } })),
      { x: x + 0.4, y: 2.75, w: 5.1, h: 3.1, fontSize: 19, paraSpaceAfter: 14 });
  });
  s.addNotes("Система работает в двух режимах. Правила — это словари, шаблоны и чек-листы: бесплатно, быстро, данные никуда не уходят, но смысл фразы правила не понимают. Режим с языковой моделью — Gemini или Claude — понимает смысл и находит скрытые противоречия, но его ответы немного меняются от запуска к запуску. Поэтому я объединила оба уровня.");

  // ---------- 8. Демонстрация ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Решение" });
  s.addText("Burkit AI в работе: интерактивный отчёт", { placeholder: "title" });
  s.addImage({ path: process.argv[4], x: 0.6, y: 1.4, w: 7.92, h: 5.5, objectName: "report-screenshot",
    altText: "Скриншот HTML-отчёта системы: индекс качества 25, оценки по критериям, таблица агентов" });
  const demo = [["25 / 100", "индекс качества — «требуется существенная переработка»"],
    ["50", "замечаний с цитатой, нормой и готовой рекомендацией"],
    ["9 запросов", "к Gemini, ≈ 27 тыс. токенов, бесплатно"]];
  demo.forEach(([n, t], i) => {
    const y = 1.45 + i * 1.85;
    card(s, 8.85, y, 3.85, 1.6, C.background2, "demo-" + i);
    T(s, n, { x: 9.1, y: y + 0.15, w: 3.4, h: 0.65, fontSize: 30, bold: true, color: i === 0 ? C.accent4 : C.text2, fontFace: THEME.headFontFace });
    T(s, t, { x: 9.1, y: y + 0.8, w: 3.4, h: 0.7, fontSize: 14 });
  });
  s.addNotes("Так выглядит отчёт для ТЗ на дистанционное открытие счёта. Индекс качества 25 из 100, оценка по каждому критерию, работа каждого агента. Ниже — таблица из 50 замечаний: для каждого есть цитата, ссылка на норму и готовая формулировка исправления. Отчёт можно фильтровать по важности и критерию.");

  // ---------- 8a. Уточняющие вопросы ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Решение" });
  s.addText("Агент задаёт уточняющие вопросы", { placeholder: "title" });
  s.addImage({ path: __dirname + "/questions.png", x: 0.6, y: 1.4, w: 6.6, h: 5.48, objectName: "questions-screenshot",
    altText: "Скриншот: уточняющие вопросы заказчику с вариантами ответа и отметкой «отвечено»" });
  const qa = [["?", "Дефект → вопрос", "«В FR-03 и FR-11 разные лимиты: 600 000 ₽ и 1 млн ₽. Какое значение верное?» — с готовыми вариантами ответа"],
    ["✓", "Ответ закрывает дефект", "Пользователь отвечает прямо в отчёте, Burkit AI перепроверяет ТЗ и пересчитывает индекс"],
    ["26 → 40", "Индекс растёт", "15 ответов закрыли 20 дефектов в демо-ТЗ; вопросы сохраняются в протокол уточнений"]];
  qa.forEach(([n, h, t], i) => {
    const y = 1.45 + i * 1.82;
    card(s, 7.55, y, 5.15, 1.62, C.background2, "qa-" + i);
    T(s, n, { x: 7.8, y: y + 0.2, w: 1.3, h: 0.7, fontSize: i === 2 ? 22 : 34, bold: true, color: i === 2 ? C.accent3 : C.accent1, fontFace: THEME.headFontFace, valign: "middle" });
    T(s, h, { x: 9.15, y: y + 0.15, w: 3.4, h: 0.4, fontSize: 17, bold: true });
    T(s, t, { x: 9.15, y: y + 0.55, w: 3.4, h: 1.0, fontSize: 12.5, color: C.text2 });
  });
  s.addNotes("Важная часть системы — агент уточняющих вопросов. Найти ошибку мало: чтобы её исправить, аналитик должен получить у заказчика недостающую информацию. Burkit AI превращает каждый дефект в конкретный вопрос с вариантами ответа. Например, если в двух пунктах разные лимиты, агент спрашивает, какой верный. Пользователь отвечает прямо в отчёте, система перепроверяет ТЗ, и индекс качества растёт: на демо-ТЗ ответы на 15 вопросов закрыли 20 дефектов, индекс вырос с 26 до 40.");

  // ---------- 8b. Законы Казахстана ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Решение" });
  s.addText("Поддержка законодательства Казахстана", { placeholder: "title" });
  const laws = [["lock", "№ 94-V", "О персональных данных и их защите", "согласие · хранение на территории РК (п. 2 ст. 12) · защита (ст. 22)"],
    ["scale", "№ 191-IV", "ПОД/ФТ", "проверка до деловых отношений (ст. 6) · перечни и санкции (ст. 12) · хранение 5 лет"],
    ["shield", "№ 11-VI", "О платежах и платежных системах", "несанкционированные платежи (ст. 56) · возврат (ст. 57) · антифрод-центр НБРК (ст. 25-1)"]];
  laws.forEach(([k, n, h, t], i) => {
    const y = 1.45 + i * 1.3;
    card(s, 0.6, y, 6.6, 1.1, C.background2, "law-" + i);
    badge(s, k, 0.8, y + 0.2, 0.7, C.accent1);
    T(s, [{ text: n + "  ", options: { bold: true, color: C.text2 } }, { text: h, options: { bold: true } }], { x: 1.7, y: y + 0.12, w: 5.3, h: 0.4, fontSize: 16 });
    T(s, t, { x: 1.7, y: y + 0.52, w: 5.35, h: 0.5, fontSize: 12, color: C.accent5 });
  });
  T(s, [{ text: "Юрисдикция определяется автоматически: ", options: { bold: true } }, { text: "тенге, ИИН, НБРК, АФМ → законы РК; рубли, Банк России → законы РФ. Статьи сверены с adilet.zan.kz." }],
    { x: 0.6, y: 5.45, w: 6.6, h: 1.1, fontSize: 15 });
  card(s, 7.55, 1.45, 5.15, 5.1, C.text1, "kz-demo");
  badge(s, "flag", 7.85, 1.7, 0.7, C.accent2);
  T(s, "Демо-ТЗ казахстанского банка", { x: 8.75, y: 1.72, w: 3.8, h: 0.7, fontSize: 17, bold: true, color: C.background1, valign: "middle" });
  const kzf = [["КРИТИЧНО", "Проверка по перечню — после зачисления перевода", "ст. 12 Закона № 191-IV"],
    ["КРИТИЧНО", "Персональные данные — в зарубежном облаке", "п. 2 ст. 12 Закона № 94-V"],
    ["ВЫСОКАЯ", "Лимит 1 000 000 ₸ и 2 000 000 ₸ в разных пунктах", "противоречие"],
    ["ВЫСОКАЯ", "Журналы операций хранятся 1 год вместо 5 лет", "п. 4 ст. 11 Закона № 191-IV"]];
  kzf.forEach(([sev, t, ref], i) => {
    const y = 2.65 + i * 0.95;
    T(s, sev, { x: 7.85, y, w: 1.3, h: 0.3, fontSize: 11, bold: true, color: i < 2 ? C.accent4 : C.accent2 });
    T(s, [{ text: t, options: { color: C.background1, breakLine: true } }, { text: ref, options: { color: C.accent6, fontSize: 12 } }],
      { x: 9.15, y: y - 0.04, w: 3.35, h: 0.85, fontSize: 14 });
  });
  s.addNotes("Так как я учусь в Казахстане, я добавила в систему законы Республики Казахстан: о персональных данных, о противодействии отмыванию доходов и о платежах. Статьи я сверила с официальным порталом Әділет. Система сама определяет, к какой стране относится ТЗ: тенге, ИИН, Национальный Банк — значит Казахстан. Справа результат на демонстрационном ТЗ казахстанского банка: система нашла два критических нарушения закона — проверку по перечню после зачисления перевода и хранение персональных данных за рубежом.");

  // ---------- 9. Методика ----------
  pres.addSection({ title: "Эксперимент" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Эксперимент" });
  s.addText("Методика эксперимента", { placeholder: "title" });
  const ds = [["Переводы СБП", "обучающий", "29 треб. · 61 дефект", C.accent5], ["Микрозаймы", "валидационный", "23 треб. · 41 дефект", C.accent5],
    ["Открытие счёта", "отложенный — главный", "22 треб. · 42 дефекта", C.accent2]];
  ds.forEach(([h, role, t, col], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 1.45, 3.8, 1.95, i === 2 ? C.text1 : C.background2, "ds-" + i);
    T(s, role.toUpperCase(), { x: x + 0.3, y: 1.6, w: 3.3, h: 0.35, fontSize: 12, bold: true, color: col });
    T(s, h, { x: x + 0.3, y: 1.98, w: 3.3, h: 0.5, fontSize: 22, bold: true, color: i === 2 ? C.background1 : C.text1 });
    T(s, t, { x: x + 0.3, y: 2.6, w: 3.3, h: 0.5, fontSize: 15, color: i === 2 ? C.accent6 : C.text2 });
  });
  badge(s, "flask", 0.6, 3.8, 0.7);
  T(s, [{ text: "Эталон составлен до запуска системы. ", options: { bold: true } },
    { text: "Третий документ написан после всех доработок, поэтому система на нём не настраивалась — это честная проверка." }],
    { x: 1.5, y: 3.72, w: 11.2, h: 0.9, fontSize: 16, valign: "middle" });
  badge(s, "chart", 0.6, 4.95, 0.7);
  T(s, [{ text: "Метрики: ", options: { bold: true } },
    { text: "Precision — доля верных замечаний; Recall — доля найденных дефектов; F1 — их баланс. Строгое совпадение: требование и критерий; мягкое: требование." }],
    { x: 1.5, y: 4.85, w: 11.2, h: 0.9, fontSize: 16, valign: "middle" });
  badge(s, "layers", 0.6, 6.0, 0.7, C.text2);
  T(s, [{ text: "Сравнение: ", options: { bold: true } }, { text: "словарь «слабых» слов → мультиагентная система → + LLM; абляция агентов." }],
    { x: 1.5, y: 5.95, w: 11.2, h: 0.8, fontSize: 16, valign: "middle" });
  s.addNotes("Для эксперимента я написала три ТЗ с заранее заложенными дефектами и составила эталонную разметку. Первое использовалось для разработки правил, второе — для проверки и доработки, а третье написано уже после всех доработок, поэтому результат на нём честный. Качество измеряла точностью, полнотой и F1.");

  // ---------- 10. Результаты ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Эксперимент" });
  s.addText("Результаты на отложенном наборе", { placeholder: "title" });
  s.addChart(pres.charts.BAR, [{ name: "F1", labels: ["Словарь «слабых» слов", "Мультиагентная, правила", "+ Gemini (строго)", "+ Gemini (мягко)"],
    values: [0.0, 0.82, 0.70, 0.88] }], {
    x: 0.6, y: 1.4, w: 7.4, h: 5.3, barDir: "col", chartColors: [HEX.accent5, HEX.dk2, HEX.accent6, HEX.accent1],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.00", dataLabelFontSize: 14, dataLabelColor: HEX.dk1,
    dataLabelFontFace: "+mn-lt", valAxisMaxVal: 1, valAxisMinVal: 0, valAxisMajorUnit: 0.2, valAxisLabelFormatCode: "0.0",
    catAxisLabelFontSize: 12, valAxisLabelFontSize: 11, catAxisLabelColor: HEX.dk1, valAxisLabelColor: HEX.accent5,
    catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
    valGridLine: { color: "DDE5EC", size: 0.5 }, catGridLine: { style: "none" }, showLegend: false,
    showTitle: true, title: "F1 по конфигурациям", titleFontSize: 16, titleColor: HEX.dk1, titleFontFace: "+mn-lt" });
  const rs = [["1,00", "точность правил — ни одного ложного замечания"], ["0,21 → 0,64", "полнота на уровне требований с LLM — в 3 раза выше"],
    ["0,00", "у простого словаря: он не нашёл ни одного дефекта"]];
  rs.forEach(([n, t], i) => {
    const y = 1.45 + i * 1.8;
    card(s, 8.35, y, 4.35, 1.55, C.background2, "res-" + i);
    T(s, n, { x: 8.6, y: y + 0.12, w: 3.9, h: 0.7, fontSize: 32, bold: true, color: i === 1 ? C.accent3 : i === 2 ? C.accent4 : C.text2, fontFace: THEME.headFontFace });
    T(s, t, { x: 8.6, y: y + 0.82, w: 3.9, h: 0.65, fontSize: 14 });
  });
  s.addNotes("Главные результаты. Простой словарь на новом документе не нашёл ничего. Мультиагентная система на правилах — F1 0,82 при точности 1,00. С моделью Gemini полнота на уровне отдельных требований выросла втрое — с 0,21 до 0,64, а F1 при мягком учёте — 0,88. Строгий F1 ниже, потому что модель иногда относит верный дефект к соседнему критерию.");

  // ---------- 11. Абляция ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Эксперимент" });
  s.addText("Какие агенты важнее всего", { placeholder: "title" });
  s.addChart(pres.charts.BAR, [{ name: "Падение F1", labels: ["ИБ и НФТ", "Compliance (НПА)", "Полноты", "Трассируемости", "Тестируемости", "Лингвистический", "Непротиворечивости"],
    values: [0.24, 0.17, 0.09, 0.03, 0.02, 0.0, 0.0] }], {
    x: 0.6, y: 1.4, w: 7.6, h: 5.3, barDir: "bar", chartColors: [HEX.accent2], showValue: true, dataLabelPosition: "outEnd",
    dataLabelFormatCode: "0.00", dataLabelFontSize: 13, dataLabelColor: HEX.dk1, dataLabelFontFace: "+mn-lt",
    valAxisMaxVal: 0.3, valAxisMinVal: 0, valAxisMajorUnit: 0.1, valAxisLabelFormatCode: "0.0", catAxisOrientation: "maxMin",
    catAxisLabelFontSize: 13, valAxisLabelFontSize: 11, catAxisLabelColor: HEX.dk1, valAxisLabelColor: HEX.accent5,
    catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
    valGridLine: { color: "DDE5EC", size: 0.5 }, catGridLine: { style: "none" }, showLegend: false,
    showTitle: true, title: "Насколько падает F1 без агента", titleFontSize: 16, titleColor: HEX.dk1, titleFontFace: "+mn-lt" });
  badge(s, "shield", 8.6, 1.6, 0.8, C.accent2);
  T(s, "Финтех-специализация решает", { x: 9.6, y: 1.65, w: 3.1, h: 0.8, fontSize: 20, bold: true, valign: "middle" });
  T(s, "Без агента безопасности F1 падает на 0,24, без агента законодательства — на 0,17.", { x: 8.6, y: 2.75, w: 4.1, h: 1.3, fontSize: 16 });
  T(s, "Значит, универсальной проверки текста недостаточно: нужны агенты, которые знают предметную область.", { x: 8.6, y: 4.2, w: 4.1, h: 1.6, fontSize: 16, color: C.text2 });
  s.addNotes("Чтобы понять вклад каждого агента, я по очереди отключала их. Сильнее всего падает качество без агента безопасности и агента законодательства. Это подтверждает главную идею: в финтехе нужны специализированные агенты, а не просто проверка текста.");

  // ---------- 12. Выводы ----------
  pres.addSection({ title: "Итоги" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Итоги" });
  s.addText("Выводы", { placeholder: "title" });
  const concl = [["cubes", "Разработан прототип", "7 агентов + критик + агент уточняющих вопросов, 9 критериев, RAG-обоснование, диалог с заказчиком"],
    ["chart", "Доказана эффективность", "F1 = 0,82 (правила) и 0,88 (с Gemini) против 0,00 у словаря на новом ТЗ"],
    ["brain", "Правила + LLM лучше вместе", "правила точны (P = 1,00), LLM втрое повышает полноту по смыслу"],
    ["shield", "Важна специализация", "агенты ИБ и законодательства дают наибольший вклад в качество"]];
  concl.forEach(([k, h, t], i) => {
    const col = i % 2, row = Math.floor(i / 2);
    const x = 0.6 + col * 6.15, y = 1.45 + row * 2.6;
    card(s, x, y, 5.95, 2.35, C.background2, "concl-" + i);
    badge(s, k, x + 0.3, y + 0.3, 0.8, i === 1 ? C.accent2 : C.accent1);
    T(s, h, { x: x + 1.3, y: y + 0.35, w: 4.4, h: 0.6, fontSize: 20, bold: true, valign: "middle" });
    T(s, t, { x: x + 0.3, y: y + 1.2, w: 5.4, h: 1.0, fontSize: 17 });
  });
  s.addNotes("Итоги. Я разработала рабочий прототип из семи агентов и агента-критика. На честной проверке система показала F1 0,82, а с Gemini — 0,88, тогда как простой словарь не нашёл ничего. Правила и языковая модель хорошо дополняют друг друга, а наибольший вклад дают специализированные финтех-агенты.");

  // ---------- 13. Ограничения и развитие ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Итоги" });
  s.addText("Ограничения и дальнейшее развитие", { placeholder: "title" });
  const fut = [["flag", "Нормы НБРК и АРРФР", "Законы РК уже в базе; следующий шаг — нормативные акты НБРК и АРРФР по информационной безопасности"],
    ["server", "Локальная модель", "Бесплатный Gemini может использовать данные — для реальных банковских ТЗ нужна локальная LLM"],
    ["clock", "Стабильность LLM", "Усреднять ответы нескольких прогонов и защищать замечания правил от ошибок критика"],
    ["db", "Больше данных", "3 документа — достаточно для прототипа; для строгих выводов нужен корпус реальных ТЗ"]];
  fut.forEach(([k, h, t], i) => {
    const y = 1.45 + i * 1.35;
    badge(s, k, 0.6, y + 0.1, 0.75, i === 0 ? C.accent2 : C.text2);
    T(s, h, { x: 1.6, y, w: 3.6, h: 1.0, fontSize: 19, bold: true, valign: "middle" });
    T(s, t, { x: 5.3, y, w: 7.4, h: 1.0, fontSize: 16, valign: "middle" });
  });
  s.addNotes("У работы есть ограничения, и я вижу, как их развивать. Законы Казахстана уже добавлены, следующий шаг — нормативные акты Национального Банка и АРРФР по информационной безопасности. Для реальных банковских документов нужна локальная языковая модель. Также нужно повысить стабильность ответов LLM и расширить набор данных.");

  // ---------- 14. Спасибо ----------
  s = pres.addSlide({ masterName: "TITLE_DARK", sectionTitle: "Итоги" });
  s.addText("Спасибо за внимание!", { placeholder: "title", y: 1.4, h: 1.0 });
  T(s, "Готова ответить на ваши вопросы", { x: 0.8, y: 2.5, w: 11, h: 0.6, fontSize: 24, color: C.accent2 });
  s.addImage({ path: __dirname + "/../burkit-logo.png", x: 10.9, y: 1.2, w: 1.8, h: 1.8, objectName: "burkit-logo-end", altText: "Логотип Burkit AI" });
  badge(s, "code", 0.8, 3.45, 0.75, C.accent1);
  T(s, "github.com/raiko-cyber/burkit-ai", { x: 1.8, y: 3.45, w: 8, h: 0.75, fontSize: 20, color: C.background1, valign: "middle",
    hyperlink: { url: "https://github.com/raiko-cyber/burkit-ai" } });
  badge(s, "globe", 0.8, 4.4, 0.75, C.accent1);
  T(s, "raiko-cyber.github.io/portfolio", { x: 1.8, y: 4.4, w: 8, h: 0.75, fontSize: 20, color: C.background1, valign: "middle",
    hyperlink: { url: "https://raiko-cyber.github.io/portfolio" } });
  badge(s, "robot", 0.8, 5.35, 0.75, C.accent1);
  T(s, "Burkit AI: Python · 9 агентов · законы РФ и РК · Gemini / Claude · 20 автотестов", { x: 1.8, y: 5.35, w: 10, h: 0.75, fontSize: 20, color: C.background1, valign: "middle" });
  s.addNotes("Спасибо за внимание! Код Burkit AI открыт на GitHub. Готова ответить на вопросы и показать работу системы вживую.");

  await pres.writeFile({ fileName: process.argv[2] });
  await applyTheme(process.argv[2], THEME);
  console.log("ok");
})().catch(e => { console.error(e); process.exit(1); });
