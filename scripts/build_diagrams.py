"""Draw all figures of the documentation: ``uv run python scripts/build_diagrams.py``."""

from __future__ import annotations

from pathlib import Path

from diagrams import code, teams

OUTPUT = Path(__file__).resolve().parents[1] / "web" / "public" / "diagrams"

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
}

if __name__ == "__main__":
    for name, (draw, title) in FIGURES.items():
        draw().save(OUTPUT / f"{name}.svg", title)
        print(f"drew {name}.svg")
