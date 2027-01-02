"""Draw all figures of the documentation: ``uv run python scripts/build_diagrams.py``."""

from __future__ import annotations

from pathlib import Path

from diagrams import code, ideas, modules, teams

OUTPUT = Path(__file__).resolve().parents[1] / "web" / "public" / "diagrams"
MODULE_MAP = OUTPUT.parents[1] / "src" / "content" / "modules.json"

FIGURES = {
    "order-book": (teams.order_book, "نمونهٔ دفتر سفارش"),
    "three-teams": (teams.three_teams, "سه معماری تیمی"),
    "pipeline": (teams.pipeline, "خط تولید معماری C"),
    "contract-net": (teams.contract_net, "پروتکل Contract Net"),
    "faulty-peer": (teams.faulty_peer, "همکار معیوب"),
    "fee-cash": (teams.fee_cash, "کارمزد و پایستگی پول"),
    "layers": (code.layers, "لایه‌های کد"),
    "surroundings": (code.surroundings, "هسته و پیرامون"),
    "dependencies": (code.dependencies, "وابستگی ماژول‌ها"),
    "classes": (code.classes, "کلاس‌های اصلی"),
    "agent-step": (code.agent_step, "یک گام عامل"),
    "run": (code.run_lifecycle, "چرخهٔ یک اجرا"),
    "workshop": (ideas.workshop, "کارگاه: هر کلاس یک وسیله"),
    "four-ideas": (ideas.four_ideas, "شیءگرایی در چهار شکل"),
    "journey": (ideas.journey, "سفر یک گام بین لایه‌ها"),
    "assembly": (ideas.assembly, "ساخته شدن قطعه‌های یک اجرا"),
    "one-run": (ideas.one_run, "یک اجرای واقعی تیم C"),
    "tooling": (ideas.tooling, "ابزارهای کنار هسته"),
}

if __name__ == "__main__":
    for name, (draw, title) in FIGURES.items():
        draw().save(OUTPUT / f"{name}.svg", title)
        print(f"drew {name}.svg")
    modules.export(MODULE_MAP)
    print(f"wrote {MODULE_MAP.name}")
