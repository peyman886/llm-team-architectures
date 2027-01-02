"""The catalogue of all modules of ``src/teamlab``: one source for the figures, the module map and its table.

The list goes from the foundation to the entry point. The dependencies are not written here; they are read
from the real imports, and an import that points to a higher layer is an error.
"""

from __future__ import annotations

import ast
import json
from dataclasses import asdict, dataclass
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2] / "src" / "teamlab"


@dataclass(frozen=True)
class Layer:
    id: str
    tone: str
    title: str
    question: str


@dataclass(frozen=True)
class Module:
    name: str
    layer: str
    role: str  # a few words, fits on a card
    does: str  # one sentence
    symbols: str  # the names worth knowing
    page: str  # documentation page that explains it


LAYERS = [
    Layer("entry", "a", "ورودی", "چه دستوری رسید؟"),
    Layer("experiments", "warn", "آزمایش", "کدام اجرا، با چه مدلی و چه سقفی؟"),
    Layer("architectures", "b", "معماری‌ها", "نوبت کیست و چه چیزی می‌بیند؟"),
    Layer("core", "c", "هسته", "یک عامل چطور یک گام برمی‌دارد؟"),
    Layer("llm", "d", "مدل زبانی", "جواب را چطور از مدل بگیریم؟"),
    Layer("base", "grey", "پایه", "همه به چه چیزی تکیه می‌کنند؟"),
]

MODULES = [
    Module(
        "harness",
        "base",
        "تنها در به ابزار درس",
        "آدرس پوشهٔ درس را می‌داند و ابزارهای آن را به بقیهٔ کد می‌رساند. هیچ فایل دیگری مستقیم سراغ آن پوشه نمی‌رود.",
        "TraceLogger, WorkspaceTools, BudgetedLLMClient, evaluate_all",
        "architecture",
    ),
    Module(
        "core.errors",
        "base",
        "دو پیام مشترک",
        "دو استثنا دارد: «قالب جواب غلط است» و «اجرا همین‌جا تمام شود». چون همهٔ لایه‌ها لازمش دارند، در پایه می‌نشیند.",
        "ProtocolError, StopRun",
        "python",
    ),
    Module(
        "llm.gateway",
        "llm",
        "صبر، تلاش دوباره",
        "بین عامل و کلاینت درس می‌ایستد: خطای موقت را با صبر حل می‌کند و سقف پرشده را به توقف تمیز تبدیل می‌کند.",
        "ChatModel, LLMGateway",
        "llm",
    ),
    Module(
        "llm.profiles",
        "llm",
        "تنظیمات مدل و کلید",
        "فایل تنظیمات یک مدل را می‌خواند و از روی آن کلاینت درس را می‌سازد. کلید فقط از این‌جا رد می‌شود.",
        "ModelProfile, load_env_file",
        "llm",
    ),
    Module(
        "core.actions",
        "core",
        "متن را به دستور تبدیل می‌کند",
        "زبان مشترک ما با مدل: متن جواب را می‌خواند و فهرست دستورها را بیرون می‌کشد.",
        "WriteFile, RunTests, Reply, parse_reply",
        "core-actions",
    ),
    Module(
        "core.guards",
        "core",
        "نگهبان کار تکراری",
        "اگر سه گام پشت سر هم یکسان و بی‌اثر باشد، اجرا را تمیز متوقف می‌کند.",
        "LoopGuard",
        "core-actions",
    ),
    Module(
        "core.workbench",
        "core",
        "میز کار: فایل، تست، پایان",
        "دستورها را با ابزار درس اجرا می‌کند، نقش و قفل را رعایت می‌کند و می‌داند کار کِی تمام است.",
        "Workbench, FileView, TestOutcome",
        "core-actions",
    ),
    Module(
        "core.prompts",
        "core",
        "ساختن پیام مدل",
        "متن نقش‌ها را از پوشهٔ prompts می‌خواند و بخش‌های یک پیام را کنار هم می‌گذارد.",
        "system_prompt, briefing, render_files",
        "core-agent",
    ),
    Module(
        "core.handoff",
        "core",
        "تحویل و رسید",
        "هر سند را با شمارهٔ نسخه تحویل می‌دهد و وقتی گیرنده شروع به کار کرد، رسید ثبت می‌کند.",
        "HandoffDesk, Handoff",
        "core-agent",
    ),
    Module(
        "core.agent",
        "core",
        "عامل: تصمیم و عمل",
        "از مدل می‌پرسد، جواب را بررسی می‌کند، دستورها را به میز کار می‌دهد و نتیجه را به خاطر می‌سپارد.",
        "Agent, Step",
        "core-agent",
    ),
    Module(
        "architectures.base",
        "architectures",
        "قالب همهٔ تیم‌ها",
        "کلاس مادر تیم‌ها و بستهٔ شرایط برابر. اجرا و ساختن عامل فقط یک بار و در همین فایل نوشته شده است.",
        "Architecture, TeamContext",
        "architectures",
    ),
    Module(
        "architectures.artifacts",
        "architectures",
        "شکل سندهای C",
        "می‌گوید قرارداد و گزارش تست چه چیزهایی باید داشته باشند و سند ناقص را رد می‌کند.",
        "check_contract, check_diagnosis, merge_report",
        "architectures",
    ),
    Module(
        "architectures.single_agent",
        "architectures",
        "A: یک نفر",
        "یک عامل که فکر می‌کند، انجام می‌دهد و نتیجه را می‌بیند تا تست‌ها سبز شوند.",
        "SingleAgent",
        "architectures",
    ),
    Module(
        "architectures.free_text_team",
        "architectures",
        "B: تابلوی پیام",
        "سه نقش که روی یک تابلوی مشترک پیام آزاد می‌نویسند و با @ نوبت را به هم می‌دهند.",
        "FreeTextTeam",
        "architectures",
    ),
    Module(
        "architectures.sop_pipeline",
        "architectures",
        "C: خط تولید",
        "معمار، دو مهندس و بازرس که با سند رسمی، قفل فایل و تحویل کار می‌کنند.",
        "SopPipeline",
        "architectures",
    ),
    Module(
        "architectures.contract_net",
        "architectures",
        "D: مناقصه",
        "مدیر کار را اعلام می‌کند، کارگرها پیشنهاد می‌دهند و برنده قفل فایل‌ها را می‌گیرد.",
        "ContractNet, Task",
        "bonus",
    ),
    Module(
        "architectures.faulty_peer",
        "architectures",
        "C با همکار معیوب",
        "همان خط تولید با یک مهندس دروغگو: یک نسخه باور می‌کند و یک نسخه بررسی می‌کند.",
        "TrustingFaultyTeam, GuardedFaultyTeam",
        "bonus",
    ),
    Module(
        "architectures",
        "architectures",
        "فهرست تیم‌ها",
        "فایل __init__.py این پوشه: یک دیکشنری که حرف داخل نام اجرا را به کلاس تیم وصل می‌کند.",
        "ARCHITECTURES",
        "experiments",
    ),
    Module(
        "experiments.plan",
        "experiments",
        "فایل YAML به شیء",
        "فایل آزمایش و نام هر اجرا را به شیءهای ساده و تغییرناپذیر تبدیل می‌کند.",
        "Experiment, RunSpec, Limits",
        "experiments",
    ),
    Module(
        "experiments.runner",
        "experiments",
        "یک اجرا، از اول تا آخر",
        "پوشه و دفتر رویداد را آماده می‌کند، تیم را می‌سازد، اجرا می‌کند و پایان را ثبت می‌کند.",
        "ExperimentRunner, fingerprint",
        "experiments",
    ),
    Module(
        "evaluation.report_data",
        "experiments",
        "صدا زدن ارزیاب درس",
        "ارزیاب دست‌نخوردهٔ درس را روی یک آزمایش اجرا می‌کند و فایل سنجه‌ها را می‌نویسد.",
        "evaluate_experiment",
        "experiments",
    ),
    Module(
        "cli",
        "entry",
        "خواندن دستور کاربر",
        "دستورهای run و evaluate را می‌خواند و کار را به لایهٔ آزمایش می‌سپارد.",
        "main",
        "experiments",
    ),
]


def file_of(name: str) -> Path:
    path = PACKAGE / Path(*name.split("."))
    return path / "__init__.py" if path.is_dir() else path.with_suffix(".py")


def imports() -> dict[str, list[str]]:
    """For every module the modules it imports, in catalogue order. Fails when the catalogue is wrong."""
    order = [module.name for module in MODULES]
    if missing := _existing() ^ set(order):
        raise ValueError(f"the module catalogue does not match the code: {sorted(missing)}")
    rank = {layer.id: i for i, layer in enumerate(LAYERS)}  # 0 is the top layer
    layer_of = {module.name: rank[module.layer] for module in MODULES}
    used = {}
    for name in order:
        tree = ast.parse(file_of(name).read_text(encoding="utf-8"))
        found = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
        targets = {m.removeprefix("teamlab.") for m in found if m.startswith("teamlab.")}
        for target in targets:
            if layer_of[target] < layer_of[name] or order.index(target) >= order.index(name):
                raise ValueError(f"{name} imports {target}, which is not below it")
        used[name] = sorted(targets, key=order.index)
    return used


def export(path: Path) -> None:
    """Write the catalogue with its dependencies for the interactive map of the website."""
    used = imports()
    data = {
        "layers": [asdict(layer) for layer in LAYERS],
        "modules": [
            {
                **asdict(module),
                "file": file_of(module.name).relative_to(PACKAGE.parents[1]).as_posix(),
                "lines": len(file_of(module.name).read_text(encoding="utf-8").splitlines()),
                "uses": used[module.name],
            }
            for module in MODULES
        ],
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def _existing() -> set[str]:
    """All modules with code; an ``__init__`` that only holds a docstring does not count."""
    names = set()
    for path in PACKAGE.rglob("*.py"):
        parts = path.relative_to(PACKAGE).with_suffix("").parts
        if parts[-1] != "__init__":
            names.add(".".join(parts))
        elif "import" in path.read_text(encoding="utf-8"):
            names.add(".".join(parts[:-1]))
    return names
