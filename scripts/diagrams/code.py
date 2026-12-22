"""Figures about the code. The dependency matrix is computed from the real imports."""

from __future__ import annotations

import ast
from pathlib import Path

from diagrams.canvas import Canvas

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "teamlab"


def layers() -> Canvas:
    c = Canvas(1100, 676)
    rows = [
        ("a", "ورودی", ["cli.py"], "دستور run و evaluate"),
        (
            "warn",
            "آزمایش",
            ["experiments/plan.py", "experiments/runner.py", "evaluation/report_data.py"],
            "چه چیزی، با چه ترتیبی، با چه سقفی",
        ),
        (
            "b",
            "معماری‌ها",
            ["single_agent", "free_text_team", "sop_pipeline", "contract_net", "faulty_peer"],
            "چه کسی، چه وقت، با چه کسی حرف می‌زند",
        ),
        (
            "c",
            "هسته",
            ["agent", "actions", "workbench", "handoff", "guards", "prompts"],
            "یک عامل چطور یک گام برمی‌دارد",
        ),
        ("d", "مدل زبانی", ["llm/gateway.py", "llm/profiles.py"], "یک در به هر مدل، لوکال یا API"),
        (
            "grey",
            "ابزار درس",
            ["toolkit.py", "evaluate.py", "tests_public"],
            "بدون هیچ تغییری، فقط از راه harness.py",
        ),
    ]
    for i, (tone, title, modules, note) in enumerate(rows):
        y = 14 + i * 104
        c.band(10, y, 1080, 90, tone)
        c.text(1070, y + 40, title, size=18, bold=True, anchor="end")
        c.text(1070, y + 66, note, size=14.5, muted=True, anchor="end")
        room = 760
        gap = 10
        width = min(230, (room - gap * (len(modules) - 1)) / len(modules))
        for j, module in enumerate(modules):
            size = 14.5 if width > 130 else 13
            c.box(26 + j * (width + gap), y + 20, width, 50, module, tone="plain", size=size)
    c.text(
        550,
        656,
        "هر لایه فقط لایه‌های پایین‌تر از خودش را می‌شناسد؛ هیچ فلشی رو به بالا نیست",
        size=16,
        bold=True,
    )
    return c


def surroundings() -> Canvas:
    c = Canvas(1100, 430)
    c.band(330, 20, 440, 390, "c", radius=20)
    c.text(550, 54, "src/teamlab", size=19, bold=True)
    c.text(550, 80, "تنها کدی که آزمایش را اجرا می‌کند", size=15.5, muted=True)
    c.box(370, 100, 360, 60, "معماری‌ها و هسته", "عامل‌ها، تیم‌ها، قوانین", tone="plain")
    c.box(370, 185, 360, 60, "اجرای آزمایش", "Workspace تازه، Trace، سقف مصرف", tone="plain")
    c.box(370, 330, 360, 60, "خروجی‌های ثابت روی دیسک", "runs, logs, metrics_summary.json", tone="warn")
    c.arrow((550, 245), (550, 330), tone="c", label="می‌نویسد", shift=(-34, 4))
    c.box(20, 40, 250, 70, "configs/", "مدل، seed، سقف، ترتیب اجرا", tone="a")
    c.box(20, 180, 250, 70, "starter_kit/", "ابزار و تست‌های درس", tone="grey")
    c.box(20, 320, 250, 70, "llama-server یا API", "خود مدل زبانی", tone="d")
    c.arrow((270, 75), (330, 75), tone="a")
    c.arrow((270, 215), (330, 215))
    c.arrow((270, 355), (330, 300), tone="d", both=True)
    c.box(830, 40, 250, 70, "scripts/", "دانلود، سرو، نمودار، بسته‌بندی", tone="a")
    c.box(830, 180, 250, 70, "web/", "داشبورد و همین مستندات", tone="b")
    c.box(830, 320, 250, 70, "report.pdf", "گزارش HTML و PDF", tone="b")
    c.arrow((770, 345), (800, 345), (800, 215), (830, 215), tone="b")
    c.arrow((770, 355), (830, 355), tone="b", label="", shift=(0, 0))
    c.arrow((830, 75), (770, 75), tone="a")
    return c


def dependencies() -> Canvas:
    """Row uses column. A mark above the diagonal would mean that a lower layer knows an upper one."""
    order = [
        "harness",
        "core.errors",
        "core.actions",
        "core.guards",
        "core.workbench",
        "core.prompts",
        "core.handoff",
        "llm.gateway",
        "llm.profiles",
        "core.agent",
        "architectures.artifacts",
        "architectures.base",
        "architectures.single_agent",
        "architectures.free_text_team",
        "architectures.sop_pipeline",
        "architectures.contract_net",
        "architectures.faulty_peer",
        "architectures",
        "experiments.plan",
        "experiments.runner",
        "evaluation.report_data",
        "cli",
    ]
    tones = {
        "harness": "grey",
        "core": "c",
        "llm": "d",
        "architectures": "b",
        "experiments": "warn",
        "evaluation": "warn",
        "cli": "a",
    }
    used = {name: _imports(name) for name in order}
    unknown = {target for targets in used.values() for target in targets} - set(order)
    missing = {n for n in _modules() if n not in order}
    if unknown or missing:
        raise ValueError(f"update the module order in code.dependencies: {unknown | missing}")
    cell, left, top = 28, 230, 128
    size = len(order) * cell
    c = Canvas(left + size + 30, top + size + 62)
    for i, name in enumerate(order):
        tone = tones[name.split(".")[0]]
        y, x = top + i * cell, left + i * cell
        c.band(10, y + 1, left - 14 + size, cell - 2, tone if i % 2 == 0 else "plain", radius=4)
        c.text(left - 14, y + 18, name.replace("architectures", "arch"), size=14.5, anchor="end")
        c.raw(
            f'<text transform="translate({x + 18},{top - 8}) rotate(-60)" font-size="12.5" fill="var(--muted)">{name.split(".")[-1]}</text>'
        )
        c.raw(
            f'<rect x="{x + 2}" y="{y + 2}" width="{cell - 4}" height="{cell - 4}" rx="4" fill="var(--control)"/>'
        )
    for i, name in enumerate(order):
        for target in used[name]:
            j = order.index(target)
            color = (
                "var(--bad)"
                if j > i
                else {
                    "grey": "var(--arch-neutral)",
                    "c": "var(--arch-c)",
                    "d": "var(--arch-d)",
                    "b": "var(--arch-b)",
                    "warn": "var(--slot-4)",
                }[tones[target.split(".")[0]]]
            )
            c.raw(
                f'<circle cx="{left + j * cell + cell / 2}" cy="{top + i * cell + cell / 2}" r="7.5" fill="{color}"/>'
            )
    if any(order.index(t) > i for i, n in enumerate(order) for t in used[n]):
        raise ValueError("an import points from a lower layer to an upper one")
    c.text(
        (left + size) / 2,
        top + size + 32,
        "هر سطر از ستون‌هایی که دایره دارند استفاده می‌کند. همهٔ دایره‌ها زیر قطرند، پس هیچ چرخه‌ای نیست.",
        size=16,
    )
    return c


def _modules() -> set[str]:
    names = set()
    for path in PACKAGE.rglob("*.py"):
        parts = path.relative_to(PACKAGE).with_suffix("").parts
        if parts[-1] == "__init__":
            if "import" in path.read_text(encoding="utf-8"):
                names.add(".".join(parts[:-1]))
        else:
            names.add(".".join(parts))
    return names


def _imports(name: str) -> set[str]:
    path = PACKAGE / Path(*name.split("."))
    file = path / "__init__.py" if path.is_dir() else path.with_suffix(".py")
    tree = ast.parse(file.read_text(encoding="utf-8"))
    found = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    return {m.removeprefix("teamlab.") for m in found if m.startswith("teamlab.")} - {name}


def classes() -> Canvas:
    c = Canvas(1200, 800)
    c.box(
        425,
        16,
        350,
        122,
        "Architecture (ABC)",
        "run() برای همه یکی است",
        "build_graph() را هر تیم می‌نویسد",
        tone="b",
        italic=True,
    )
    c.box(20, 30, 290, 96, "TeamContext", "llm, workbench, trace, spec", "شرایط برابر برای همه", tone="warn")
    c.arrow((425, 78), (310, 78), label="دارد", tone="warn")
    kids = [("SingleAgent", "A"), ("FreeTextTeam", "B"), ("SopPipeline", "C"), ("ContractNet", "D")]
    for i, (name, letter) in enumerate(kids):
        x = 20 + i * 225
        c.box(x, 206, 205, 66, name, f"معماری {letter}", tone="b")
        c.arrow((x + 102, 206), (x + 102, 174), (600, 174), (600, 138), tone="b", head="triangle")
    c.box(935, 176, 250, 66, "TrustingFaultyTeam", "C-TRUST", tone="b")
    c.box(935, 306, 250, 66, "GuardedFaultyTeam", "C-GUARD", tone="b")
    c.arrow((960, 242), (960, 288), (572, 288), (572, 272), tone="b", head="triangle")
    c.arrow((1090, 306), (1090, 242), tone="b", head="triangle")
    c.text(300, 340, "مثلث توخالی یعنی ارث‌بری: «یک نوع از ... است»", size=15.5, muted=True)
    c.band(20, 400, 1165, 385, "grey", radius=18)
    c.text(1165, 436, "ابزارهای مشترک همهٔ تیم‌ها", size=18, bold=True, anchor="end")
    c.box(425, 440, 350, 104, "Agent", "step() یعنی decide() و بعد act()", "نقش، مدل، حافظهٔ کوتاه", tone="c")
    c.arrow((685, 138), (685, 440), label="با make_agent() می‌سازد", at=0.72, shift=(98, 0))
    c.box(
        45,
        450,
        280,
        84,
        "ChatModel (Protocol)",
        "chat(messages, agent_id)",
        tone="d",
        dashed=True,
        italic=True,
    )
    c.box(45, 660, 280, 84, "LLMGateway", "تلاش دوباره، توقف در سقف", tone="d")
    c.arrow((425, 492), (325, 492), tone="d", label="استفاده")
    c.arrow((185, 660), (185, 534), tone="d", dashed=True, head="triangle", label="پیاده‌سازی", shift=(46, 4))
    c.box(
        425,
        650,
        350,
        104,
        "Workbench",
        "execute(), run_tests(), is_green",
        "تنها راه رسیدن به فایل‌ها",
        tone="c",
    )
    c.arrow((600, 544), (600, 650), tone="c", label="اقدام‌ها", shift=(38, 4))
    c.box(880, 480, 280, 84, "HandoffDesk", "send() و accept()", tone="c")
    c.box(880, 660, 280, 84, "LoopGuard", "سه گام تکراری یعنی توقف", tone="c")
    c.arrow(
        (880, 522), (828, 522), (828, 676), (775, 676), tone="c", label="نسخهٔ فایل", at=0.55, shift=(-42, 0)
    )
    c.arrow((775, 722), (880, 722), tone="c")
    return c


def agent_step() -> Canvas:
    c = Canvas(1100, 430)
    c.box(20, 60, 200, 92, "1. خلاصهٔ وضعیت", "مشخصات، فایل‌ها، وظیفه", "حافظهٔ چند گام قبل", tone="warn")
    c.box(300, 60, 200, 92, "2. پرسش از مدل", "LLMGateway.chat", "در سقف توکن درس", tone="d")
    c.box(580, 60, 200, 92, "3. فهمیدن پاسخ", "parse_reply", "متن + فهرست اقدام", tone="c")
    c.box(860, 60, 220, 92, "4. اجرا", "Workbench.execute", "نوشتن، تست، پایان", tone="c")
    for x in (220, 500, 780):
        c.arrow((x, 106), (x + 80, 106), tone="grey")
    c.arrow(
        (680, 60),
        (680, 26),
        (400, 26),
        (400, 60),
        tone="bad",
        dashed=True,
        label="قالب غلط: دلیل را بگو، حداکثر دو بار دیگر",
        shift=(0, -6),
    )
    c.arrow(
        (970, 152),
        (970, 196),
        (120, 196),
        (120, 152),
        tone="good",
        label="نتیجهٔ هر اقدام به حافظه می‌رود و در گام بعد دیده می‌شود",
        shift=(0, -8),
    )
    c.band(20, 234, 1060, 176, "grey")
    c.text(550, 264, "نمونهٔ یک پاسخ مدل", size=15.5, bold=True)
    reply = [
        "I will add the EXPIRED status.",
        '{"action": "write_file", "path": "mini_exchange/models.py"}',
        "```python   ... full file ...   ```",
        '{"action": "run_tests"}',
    ]
    for i, line in enumerate(reply):
        c.text(60, 294 + i * 28, line, size=15.5, anchor="start")
    notes = ["متن برای هم‌تیمی‌ها", "اقدام اول", "محتوای کامل فایل", "اقدام دوم"]
    for i, note in enumerate(notes):
        c.text(1040, 294 + i * 28, note, size=15.5, muted=True, anchor="end")
        c.raw(
            f'<line x1="560" x2="880" y1="{289 + i * 28}" y2="{289 + i * 28}" stroke="var(--control)" stroke-dasharray="3 5"/>'
        )
    return c


def run_lifecycle() -> Canvas:
    c = Canvas(1100, 400)
    top = [
        ("a", "configs/*.yaml", "Experiment.load", "سقف، seed، ترتیب"),
        ("warn", "Workspace", "تازه و خالی در s1", "کپی مستقل در s2"),
        ("b", "تیم", "ARCHITECTURES[...]", "Architecture.run()"),
        ("good", "CP_final", "اثر انگشت فایل‌ها", "run_end"),
        ("d", "ارزیابی", "evaluate.py درس", "metrics_summary.json"),
    ]
    for i, (tone, title, *lines) in enumerate(top):
        c.box(20 + i * 218, 40, 180, 96, title, *lines, tone=tone)
        if i:
            c.arrow((200 + (i - 1) * 218, 88), (20 + i * 218, 88))
    c.band(20, 200, 1060, 180, "grey")
    c.text(1060, 232, "Trace: هر اتفاق، یک خط JSON", size=16, bold=True, anchor="end")
    events = [
        ("a", "run_start"),
        ("warn", "change_injected"),
        ("d", "llm_call"),
        ("c", "tool_call"),
        ("b", "handoff"),
        ("good", "checkpoint"),
        ("grey", "run_end"),
    ]
    for i, (tone, name) in enumerate(events):
        c.box(40 + i * 147, 262, 136, 44, name, tone=tone, size=14.5)
    c.text(
        550,
        346,
        "ارزیاب درس فقط همین فایل و پوشهٔ نهایی را می‌بیند؛ به گفتهٔ عامل‌ها اعتماد نمی‌کند",
        size=16,
        muted=True,
    )
    c.arrow((547, 136), (547, 200))
    c.arrow((1000, 200), (1000, 136), tone="d")
    return c
