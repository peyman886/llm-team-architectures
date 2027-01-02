"""Figures that explain the ideas behind the code: the workshop, object orientation, one step, one run."""

from __future__ import annotations

import itertools
import json
from pathlib import Path

from diagrams.canvas import TONES, Canvas

# --- the workshop ---------------------------------------------------------------------------------------


def workshop() -> Canvas:
    """Every important class as a thing in one room. The colours are the colours of the layers."""
    c = Canvas(1160, 772)
    c.band(10, 10, 1140, 752, "warn", radius=18)
    c.raw(
        '<g transform="translate(1100,58) scale(0.8)" fill="var(--surface)" stroke="var(--slot-4)" '
        'stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">'
    )
    clipboard(c)
    c.raw("</g>")
    c.text(1060, 52, "ExperimentRunner", size=19, bold=True, anchor="end")
    c.text(1060, 79, "سرپرست: کارگاه را باز می‌کند، وسیله‌ها را می‌چیند و آخر کار می‌بندد", size=16, anchor="end")
    station(c, 40, 116, "TeamContext", "جعبهٔ شروع: برای همهٔ تیم‌ها یکی", "b", kit)
    station(c, 430, 116, "Architecture", "تابلوی نوبت: حالا نوبت کیست؟", "b", turn_board)
    station(c, 820, 116, "HandoffDesk", "دبیرخانه: تحویل و رسید", "c", envelope)
    station(c, 40, 344, "LLMGateway", "تلفن به مدل: اشغال بود؟ دوباره بگیر", "d", phone)
    station(c, 430, 344, "Agent", "کارگر: فکر می‌کند و دستور می‌دهد", "c", worker)
    station(c, 820, 344, "Workbench", "میز کار: فایل‌ها، تست و قفل", "c", desk)
    station(c, 40, 572, "briefing()", "برگهٔ کار: چه می‌بینی و چه باید بکنی", "c", sheet)
    station(c, 430, 572, "LoopGuard", "نگهبان: سه تکرار بی‌اثر، پایان", "c", guard)
    station(c, 820, 572, "TraceLogger", "دفتر رویداد: هر اتفاق، یک خط", "grey", logbook)
    c.arrow((340, 197), (430, 197), tone="b", label="می‌دهد به")
    c.arrow((730, 197), (820, 197), tone="b", label="سند آماده")
    c.arrow((580, 278), (580, 344), tone="b", label="نوبت توست", shift=(44, 4))
    c.arrow((430, 424), (340, 424), tone="d", both=True, label="متن")
    c.arrow((730, 424), (820, 424), tone="c", both=True, label="دستور")
    c.arrow((340, 652), (385, 652), (385, 539), (510, 539), (510, 506), tone="c", label="بخوان", at=0.72)
    c.arrow((880, 506), (880, 539), (690, 539), (690, 572), tone="c", label="هر گام")
    c.arrow((1000, 506), (1000, 572), tone="grey", label="ثبت", shift=(24, 4))
    return c


def station(c: Canvas, x: float, y: float, name: str, role: str, tone: str, icon) -> None:
    """A white card with a drawing, the class name and its job in one line."""
    stroke = TONES[tone][1]
    c.raw(
        f'<rect x="{x}" y="{y}" width="300" height="162" rx="14" fill="var(--surface)" stroke="{stroke}" stroke-width="1.8"/>'
    )
    fill = TONES[tone][0]
    line = "var(--muted)" if tone == "grey" else stroke
    c.raw(
        f'<g transform="translate({x + 150},{y + 52})" fill="{fill}" stroke="{line}" stroke-width="2.4" '
        'stroke-linecap="round" stroke-linejoin="round">'
    )
    icon(c)
    c.raw("</g>")
    c.text(x + 150, y + 118, name, size=17.5, bold=True)
    c.text(x + 150, y + 143, role, size=15, muted=True)


def clipboard(c: Canvas) -> None:
    c.raw(
        '<rect x="-30" y="-34" width="60" height="74" rx="6"/><rect x="-14" y="-42" width="28" height="14" rx="4"/>'
    )
    for y in (-10, 6, 22):
        c.raw(f'<path d="M-18,{y} l5,5 l8,-10 M2,{y} h17" fill="none"/>')


def turn_board(c: Canvas) -> None:
    c.raw(
        '<rect x="-76" y="-38" width="152" height="70" rx="6"/><path d="M-50,32 l-8,12 M50,32 l8,12" fill="none"/>'
    )
    for x in (-50, 0, 50):
        c.raw(f'<circle cx="{x}" cy="-3" r="13" fill="var(--surface)"/>')
    c.raw('<path d="M-32,-3 h12 m-5,-5 l5,5 l-5,5 M18,-3 h12 m-5,-5 l5,5 l-5,5" fill="none"/>')


def kit(c: Canvas) -> None:
    c.raw('<path d="M-16,-22 v-10 q0,-6 6,-6 h20 q6,0 6,6 v10" fill="none"/>')
    c.raw(
        '<rect x="-54" y="-22" width="108" height="60" rx="8"/><path d="M-54,4 h40 M14,4 h40" fill="none"/>'
    )
    c.raw('<rect x="-14" y="-5" width="28" height="18" rx="4" fill="var(--surface)"/>')


def phone(c: Canvas) -> None:
    c.raw(
        '<path d="M-22,-38 q-14,4 -14,20 q0,30 28,48 q20,14 34,2 l-10,-20 l-14,5 q-12,-8 -16,-24 l10,-9 z"/>'
        '<path d="M14,-26 q16,4 20,20 M10,-10 q8,2 10,10" fill="none"/>'
    )


def sheet(c: Canvas) -> None:
    c.raw('<path d="M-32,-40 h46 l18,18 v62 h-64 z"/><path d="M14,-40 v18 h18" fill="none"/>')
    for y, width in ((-12, 40), (2, 40), (16, 26)):
        c.raw(f'<path d="M-20,{y} h{width}" fill="none"/>')


def worker(c: Canvas) -> None:
    c.raw('<path d="M-34,42 q0,-36 34,-36 q34,0 34,36 z"/><circle cx="0" cy="-16" r="18"/>')
    c.raw(
        '<path d="M30,-34 h56 q6,0 6,6 v18 q0,6 -6,6 h-42 l-12,10 v-10 q-8,0 -8,-6 v-18 q0,-6 6,-6 z" fill="var(--surface)"/>'
    )
    c.raw('<path d="M36,-24 h42 M36,-14 h28" fill="none"/>')


def desk(c: Canvas) -> None:
    c.raw('<path d="M-92,8 h184 l-10,14 h-164 z"/><path d="M-70,22 v22 M70,22 v22" fill="none"/>')
    for x in (-72, -34, 4):
        c.raw(
            f'<path d="M{x},-34 h20 l8,8 v30 h-28 z" fill="var(--surface)"/><path d="M{x + 6},-14 h14 M{x + 6},-5 h14" fill="none"/>'
        )
    c.raw(
        '<path d="M52,-18 v-7 q0,-9 9,-9 q9,0 9,9 v7" fill="none"/><rect x="46" y="-18" width="30" height="22" rx="4"/>'
    )


def envelope(c: Canvas) -> None:
    c.raw(
        '<rect x="-62" y="-28" width="84" height="56" rx="6"/><path d="M-60,-24 l40,30 l40,-30" fill="none"/>'
    )
    c.raw(
        '<path d="M36,-28 h34 v56 l-6,-5 l-5,5 l-6,-5 l-6,5 l-5,-5 l-6,5 z" fill="var(--surface)"/><path d="M42,-4 l7,7 l13,-15" fill="none"/>'
    )


def guard(c: Canvas) -> None:
    c.raw(
        '<path d="M-52,-36 q22,2 34,-6 q12,8 34,6 q4,52 -34,76 q-38,-24 -34,-76 z" transform="translate(-8,0)"/>'
    )
    c.raw('<path d="M-34,-8 h16 M-34,4 h16 M-34,16 h16" transform="translate(0,0)" fill="none"/>')
    c.raw('<path d="M44,-22 a24,24 0 1 1 -14,42 M44,-22 l12,-4 M44,-22 l7,10" fill="none"/>')


def logbook(c: Canvas) -> None:
    c.raw(
        '<path d="M0,-26 q-26,-12 -62,-6 v60 q36,-6 62,6 q26,-12 62,-6 v-60 q-36,-6 -62,6 z"/><path d="M0,-26 v60" fill="none"/>'
    )
    for y in (-12, 0, 12):
        c.raw(f'<path d="M-50,{y} q22,-4 38,2 M12,{y + 2} q16,-6 38,-2" fill="none"/>')


# --- object orientation in four pictures ----------------------------------------------------------------


def four_ideas() -> Canvas:
    c = Canvas(1160, 830)
    panels = [
        ("warn", "1. کلاس و شیء", "یک نقشه، چند شیء؛ هر شیء حافظهٔ خودش را دارد"),
        ("b", "2. ارث‌بری", "مادر ترتیب کار را می‌نویسد، فرزند جای خالی را پر می‌کند"),
        ("c", "3. چندریختی", "یک صدا زدن، چند رفتار"),
        ("d", "4. توافق (Protocol)", "مهم نیست چه هستی؛ مهم این است که چه بلدی"),
    ]
    for i, (tone, title, note) in enumerate(panels):
        x, y = (590 if i % 2 == 0 else 10), (10 if i < 2 else 420)
        c.band(x, y, 560, 400, tone, radius=18)
        c.text(x + 540, y + 36, title, size=19, bold=True, anchor="end")
        c.text(x + 540, y + 64, note, size=15, muted=True, anchor="end")
    _class_and_objects(c, 590, 10)
    _inheritance(c, 10, 10)
    _polymorphism(c, 590, 420)
    _agreement(c, 10, 420)
    return c


def _class_and_objects(c: Canvas, x: float, y: float) -> None:
    c.box(
        x + 150,
        y + 92,
        260,
        100,
        "class Agent",
        "role, memory",
        "step(), decide(), act()",
        tone="plain",
        dashed=True,
    )
    objects = [("architect", "حافظه ندارد"), ("engineer1", "یک گام آخر"), ("qa", "حافظه ندارد")]
    for i, (name, memory) in enumerate(objects):
        left = x + 20 + i * 177
        c.box(left, y + 282, 166, 88, name, "نقش خودش را دارد", memory, tone="warn", size=16)
        c.arrow(
            (x + 280, y + 192), (x + 280, y + 236), (left + 83, y + 236), (left + 83, y + 282), tone="warn"
        )
    c.text(x + 294, y + 222, "ساختن سه شیء از یک کلاس", size=14.5, muted=True, anchor="start")


def _inheritance(c: Canvas, x: float, y: float) -> None:
    c.raw(
        f'<rect x="{x + 130}" y="{y + 88}" width="300" height="158" rx="12" fill="var(--surface)" stroke="var(--arch-b)" stroke-width="1.8"/>'
    )
    c.text(x + 280, y + 112, "Architecture", size=17, bold=True, italic=True)
    c.box(x + 146, y + 122, 268, 32, "run(): شروع", tone="b", size=14.5)
    c.box(x + 146, y + 161, 268, 34, "build_graph(): جای خالی", tone="plain", size=14.5, dashed=True)
    c.box(x + 146, y + 202, 268, 32, "run(): پایان", tone="b", size=14.5)
    kids = [("SingleAgent", "یک حلقه"), ("FreeTextTeam", "تابلوی پیام"), ("SopPipeline", "خط تولید")]
    for i, (name, graph) in enumerate(kids):
        left = x + 20 + i * 177
        c.box(left, y + 306, 166, 72, name, f"build_graph(): {graph}", tone="b", size=15)
        c.arrow(
            (left + 83, y + 306),
            (left + 83, y + 276),
            (x + 280, y + 276),
            (x + 280, y + 246),
            tone="b",
            head="triangle",
        )


def _polymorphism(c: Canvas, x: float, y: float) -> None:
    c.box(x + 110, y + 96, 340, 66, "team_class(context).run()", "همین یک خط برای همهٔ تیم‌ها", tone="plain")
    kids = [
        ("A", "یک نفر کار می‌کند", "a"),
        ("B", "سه نفر حرف می‌زنند", "b"),
        ("C", "خط تولید راه می‌افتد", "c"),
    ]
    for i, (letter, behaviour, tone) in enumerate(kids):
        left = x + 20 + i * 177
        c.box(left, y + 250, 166, 74, letter, behaviour, tone=tone)
        c.arrow((x + 280, y + 162), (x + 280, y + 206), (left + 83, y + 206), (left + 83, y + 250), tone=tone)
    c.text(x + 280, y + 364, "تیم تازه اضافه شود، این خط عوض نمی‌شود", size=15, muted=True)


def _agreement(c: Canvas, x: float, y: float) -> None:
    c.box(x + 20, y + 96, 150, 62, "Agent", "متن می‌خواهد", tone="c")
    c.box(x + 205, y + 96, 150, 62, "ChatModel", "chat()", tone="plain", dashed=True, italic=True)
    c.box(x + 390, y + 96, 150, 62, "LLMGateway", "chat() دارد", tone="d")
    c.arrow((x + 170, y + 127), (x + 205, y + 127), tone="c")
    c.arrow((x + 390, y + 127), (x + 355, y + 127), tone="d", dashed=True, head="triangle")
    c.box(x + 180, y + 232, 200, 52, "client", tone="plain", dashed=True, italic=True)
    c.arrow((x + 465, y + 158), (x + 465, y + 258), (x + 380, y + 258), tone="d")
    c.text(x + 456, y + 200, "کلاینت را از بیرون می‌گیرد", size=14.5, muted=True, anchor="end")
    c.box(x + 20, y + 322, 166, 62, "MockLLMClient", "در تست", tone="grey", size=15.5)
    c.box(x + 197, y + 322, 166, 62, "Qwen4", "روی لپ‌تاپ", tone="d", size=15.5)
    c.box(x + 374, y + 322, 166, 62, "Gemini", "روی اینترنت", tone="d", size=15.5)
    for left, tone in ((20, "grey"), (197, "d"), (374, "d")):
        c.arrow(
            (x + left + 83, y + 322),
            (x + left + 83, y + 303),
            (x + 280, y + 303),
            (x + 280, y + 284),
            tone=tone,
        )


# --- one step through all layers ------------------------------------------------------------------------


def journey() -> Canvas:
    """A real step: call 5 of run s1_C_t1, in which engineer1 repairs models.py."""
    actors = [
        ("SopPipeline", "b"),
        ("Agent", "c"),
        ("prompts", "c"),
        ("LLMGateway", "d"),
        ("مدل", "d"),
        ("actions", "c"),
        ("Workbench", "c"),
        ("ابزار درس", "grey"),
    ]
    messages = [
        (0, 1, "1. step: باگ را رفع کن"),
        (1, 2, "2. پیام را بساز"),
        (1, 3, "3. chat"),
        (3, 4, "4. ورودی: 8,259 توکن"),
        (4, 1, "5. متن جواب: 1,113 توکن"),
        (1, 5, "6. parse_reply: متن را بفهم"),
        (5, 1, "7. دو دستور: write_file و run_tests"),
        (1, 6, "8. execute: هر دو را اجرا کن"),
        (6, 7, "9. نوشتن فایل"),
        (6, 1, "10. فایل ذخیره شد؛ run_tests رد شد، چون کار این نقش نیست"),
        (1, 0, "11. Step: نتیجه‌ها"),
    ]
    gap, left, top, row = 142, 78, 84, 44
    height = top + len(messages) * row + 40
    c = Canvas(left * 2 + gap * 7, height)
    for i, (name, tone) in enumerate(actors):
        x = left + i * gap
        c.raw(
            f'<line x1="{x}" x2="{x}" y1="60" y2="{height - 16}" stroke="var(--control)" stroke-width="1.6" stroke-dasharray="3 6"/>'
        )
        c.box(x - 64, 14, 128, 46, name, tone=tone, size=15.5)
    for i, (start, end, label) in enumerate(messages):
        y = top + 26 + i * row
        tone = actors[max(start, end, key=lambda k: abs(k - 1))][1] if 1 in (start, end) else actors[end][1]
        x1, x2 = left + start * gap, left + end * gap
        c.arrow((x1, y), (x2, y), tone=tone, dashed=end < start)
        centre = (x1 + x2) / 2
        width = sum(0.3 if ch in " .,:،؛" else 0.5 for ch in label) * 14.5
        centre = max(width / 2 + 8, min(c.width - width / 2 - 8, centre))
        c.raw(
            f'<rect x="{centre - width / 2 - 4:.0f}" y="{y - 24}" width="{width + 8:.0f}" height="20" fill="var(--surface)"/>'
        )
        c.text(centre, y - 8, label, size=14.5)
    return c


# --- who creates whom -----------------------------------------------------------------------------------


def assembly() -> Canvas:
    """What ExperimentRunner.run puts together for one run, from the files to the agents."""
    c = Canvas(1160, 560)
    c.band(10, 10, 1140, 540, "warn", radius=18)
    c.text(
        1130,
        44,
        "ExperimentRunner.run: تنها جایی که قطعه‌ها به هم وصل می‌شوند",
        size=18,
        bold=True,
        anchor="end",
    )
    c.box(30, 80, 210, 66, "Experiment", "از فایل YAML آزمایش", tone="plain")
    c.box(30, 200, 210, 66, "ModelProfile", "از فایل YAML مدل", tone="plain")
    c.box(30, 320, 210, 66, "TraceLogger", "logs/s1_C_t1.jsonl", tone="grey")
    c.box(30, 440, 210, 66, "WorkspaceTools", "runs/s1_C_t1", tone="grey")
    c.box(315, 200, 215, 66, "BudgetedLLMClient", "سقف و شمارش توکن", tone="grey")
    c.box(315, 440, 215, 66, "Workbench", "با یک LoopGuard", tone="c")
    c.box(605, 200, 190, 66, "LLMGateway", "تلاش دوباره", tone="d")
    c.box(605, 320, 190, 66, "TeamContext", "با متن مشخصات تمرین", tone="b", size=16)
    c.box(870, 320, 250, 66, "SopPipeline", "از روی حرف C در نام اجرا", tone="b")
    c.box(870, 440, 250, 66, "Agent × 4", "architect, engineer1, ...", tone="c")
    c.arrow((135, 146), (135, 200), tone="warn", label="نام مدل", shift=(-36, 4))
    c.arrow((240, 233), (315, 233), tone="warn", label="می‌سازد")
    c.arrow((530, 233), (605, 233), tone="d", label="داخلِ")
    c.arrow((240, 473), (315, 473), tone="c", label="داخلِ")
    c.arrow((700, 266), (700, 320), tone="b")
    c.arrow((240, 353), (605, 353), tone="b", label="دفتر رویداد", at=0.78)
    c.arrow((530, 473), (700, 473), (700, 386), tone="b")
    c.arrow((795, 353), (870, 353), tone="b", label="می‌گیرد")
    c.arrow((995, 386), (995, 440), tone="c", label="make_agent()", shift=(58, 4))
    c.arrow((240, 113), (422, 113), (422, 200), tone="warn", label="سقف‌ها و seed", at=0.3)
    return c


# --- beside the core ------------------------------------------------------------------------------------


def tooling() -> Canvas:
    """Everything that reads the results or the code but never changes them."""
    c = Canvas(1160, 450)
    c.box(20, 20, 250, 78, "src/teamlab", "کد اصلی پروژه", tone="c")
    c.box(20, 186, 250, 78, "runs/ و logs/", "خروجی هر اجرا", tone="warn")
    c.box(20, 352, 250, 78, "metrics_*.json", "نمرهٔ ارزیاب درس", tone="warn")
    c.box(430, 20, 270, 78, "build_diagrams.py", "شکل‌ها را با پایتون می‌کشد", tone="a")
    c.box(430, 186, 270, 78, "web/src/lib/data.ts", "موقع ساخت، فایل‌ها را می‌خواند", tone="a")
    c.box(430, 352, 270, 78, "build_report.py", "عددها را در قالب HTML می‌گذارد", tone="a")
    c.box(850, 20, 290, 78, "diagrams/*.svg", "همهٔ شکل‌های این مستندات", tone="b")
    c.box(850, 186, 290, 78, "سایت", "نتیجه‌ها، بازپخش، مستندات", tone="b")
    c.box(850, 352, 290, 78, "report.pdf", "گزارش تحلیلی، همراه با HTML", tone="b")
    for y in (59, 225, 391):
        c.arrow((270, y), (430, y), tone="a", label="می‌خواند")
    c.arrow((145, 352), (145, 310), (565, 310), (565, 264), tone="a")
    c.arrow((700, 59), (850, 59), tone="b")
    c.arrow((700, 225), (850, 225), tone="b", label="Next.js")
    c.arrow((700, 391), (850, 391), tone="b", label="چاپ با مرورگر")
    c.arrow((995, 98), (995, 186), tone="b", label="داخل صفحه‌ها", shift=(56, 4))
    return c


# --- a real run -----------------------------------------------------------------------------------------

LOG = Path(__file__).resolve().parents[2] / "logs" / "s1_C_t1.jsonl"
JOBS = {  # call number -> what it delivered
    1: ("قرارداد", ""),
    2: ("models", "orderbook"),
    3: ("exchange", "init"),
    4: ("تشخیص", "models"),
    5: ("تعمیر", "models"),
    6: ("تشخیص", "exchange"),
    7: ("تعمیر", "exchange"),
}


def one_run() -> Canvas:
    """Run s1_C_t1 as lanes over time. Order, tokens and test results are read from the trace."""
    lanes = {"architect": "a", "engineer1": "b", "engineer2": "c", "qa": "d"}
    events = [json.loads(line) for line in LOG.read_text(encoding="utf-8").splitlines()]
    stops = [
        event
        for event in events
        if event["event_type"] == "llm_call" or event["payload"].get("tool") == "run_public_tests"
    ]
    left, step, lane = 128, 102, 108
    c = Canvas(left + len(stops) * step + 16, 4 * lane + 62)
    middle = {}
    for i, (agent, tone) in enumerate(lanes.items()):
        c.band(10, 10 + i * lane, c.width - 20, lane - 8, tone)
        middle[agent] = 10 + i * lane + (lane - 8) / 2
        c.text(24, middle[agent] + 5, agent, size=16.5, bold=True, anchor="start")
    places = [(left + i * step, middle[event["agent_id"]]) for i, event in enumerate(stops)]
    for (x1, y1), (x2, y2) in itertools.pairwise(places):
        if y1 == y2:
            c.arrow((x1 + 88, y1), (x2, y2))
        else:
            edge = y2 - 37 if y2 > y1 else y2 + 37
            c.arrow((x1 + 88, y1), (x2 + 44, y1), (x2 + 44, edge))
    for event, (x, y) in zip(stops, places, strict=True):
        payload = event["payload"]
        if event["event_type"] == "llm_call":
            call = payload["call_index"]
            title, file = JOBS[call]
            tokens = f"{event['token_usage']['total_tokens']:,}"
            lines = [file, tokens] if file else [tokens]
            c.box(x, y - 37, 88, 74, title, *lines, tone="plain", size=14.5)
            c.raw(f'<circle cx="{x}" cy="{y - 36}" r="11" fill="var(--ink)"/>')
            c.text(x, y - 31.5, str(call), size=13, bold=True, color="var(--surface)")
        else:
            total = payload["passed"] + payload["failed"] + payload["errors"]
            good = event["status"] == "ok"
            c.box(
                x,
                y - 30,
                88,
                60,
                f"{payload['passed']}/{total}",
                "تست",
                tone="good" if good else "bad",
                size=16,
            )
    c.text(
        c.width / 2,
        4 * lane + 40,
        "زمان از چپ به راست. عدد داخل دایره: شمارهٔ فراخوانی مدل؛ عدد پایین هر کارت: توکن آن فراخوانی.",
        size=15.5,
    )
    return c
