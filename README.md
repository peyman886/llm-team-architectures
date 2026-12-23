<div dir="rtl">

# مقایسهٔ معماری تیم‌های عامل روی `mini_exchange`

تمرین ۴ سامانه‌های چندعاملی، پیمان ناصری، شمارهٔ دانشجویی 405922512

سه تیم از عامل‌های زبانی یک صرافی کوچک را از صفر می‌سازند و بعد با تغییر نیازمندی روبه‌رو می‌شوند. مدل، ابزار، مشخصات و سقف‌ها برای همه یکی است و فقط روش همکاری فرق دارد:

- **A (Single ReAct):** یک عامل با همهٔ ابزارها، حالت permissive
- **B (Free-Text Team):** سه نقش PM و Developer و Reviewer با تابلوی پیام آزاد، حالت permissive
- **C (SOP Pipeline):** چهار نقش Architect و Engineer1 و Engineer2 و QA با قرارداد، مالکیت فایل و تحویل رسمی، حالت guarded

کد بستهٔ `mini_exchange` در همهٔ پوشه‌های `runs/` فقط خروجی عامل‌های همان اجراست و از راه `BudgetedLLMClient` تولید شده است.

## کجا چه چیزی هست

| مسیر | محتوا |
|---|---|
| `src/teamlab/` | ارکستریتور و معماری‌ها |
| `configs/` | مدل‌ها، ترتیب اجرا و سقف‌ها |
| `tests_local/` | دروازهٔ آفلاین و تست‌های ارکستریتور با مدل ساختگی |
| `tests_extra/` | تست‌های پنهان ما که عامل‌ها ندیده‌اند |
| `runs/`, `logs/`, `metrics_summary.json` | ده اجرای رسمی، Traceها و سنجه‌ها |
| `experiments/` | سری دوم مدل و بخش‌های امتیازی، هر کدام با همان ساختار |
| `report.pdf`, `report.html` | گزارش تحلیلی |
| `web/` | سایت نتایج، بازپخش اجراها و مستندات کد |
| `docs/` | تصمیم‌ها، نقشهٔ راه و پژوهش پیشینه |
| `starter_kit/` | بستهٔ درس، بدون تغییر |

## تنظیمات آزمایش

| | اجراهای رسمی (`runs/`) | سری دوم (`experiments/gemini-flash-lite/`) |
|---|---|---|
| شناسهٔ مدل | `qwen4-35b-a3b-ud-iq3_s` | `gemini-3.5-flash-lite` |
| وزن‌ها و نسخه | `unsloth/Qwen4-35B-A3B-GGUF`، فشرده‌سازی `UD-IQ3_S` | مدل میزبانی‌شده |
| ارائه‌دهنده | لوکال با `llama.cpp b13638` روی RTX 2080 Max-Q 8 GB | سهمیهٔ رایگان Google AI Studio |
| تاریخ اجرا | 2026-12-23 | 2026-12-23 |
| `temperature` | 0.2 | 0.2 |
| سقف خروجی هر فراخوانی | 8192 توکن | 8192 توکن |
| سقف ورودی هر فراخوانی | 24000 توکن | 24000 توکن |
| `seed` | تکرار ۱: 1405، تکرار ۲: 1406 | سرویس قبول نمی‌کند، در Trace برابر `null` |

**سقف‌های اختیاری**، یکسان برای همهٔ معماری‌های هر سناریو:

- سناریوی ۱: حداکثر 30 فراخوانی و 200,000 توکن
- سناریوی ۲: حداکثر 20 فراخوانی و 150,000 توکن

**ترتیب اجرا** در هر دو سری (تکرار دوم برعکس تکرار اول است تا اثر زمان پخش شود):

</div>

```text
s1_A_t1  s1_B_t1  s1_C_t1  s1_C_t2  s1_B_t2  s1_A_t2  s2_B_t1  s2_C_t1  s2_C_t2  s2_B_t2
```

<div dir="rtl">

سناریوی ۲ روی یک کپی مستقل از فضای کار نهایی همان معماری و همان تکرار شروع می‌شود (Checkpoint با نام `CP_pre_change`).

## نصب

پیش‌نیاز: [uv](https://docs.astral.sh/uv/)، و برای سایت Node.js 22 یا بالاتر با `pnpm`.

</div>

```powershell
uv sync
```

<div dir="rtl">

بدون `uv` هم می‌شود: Python 3.12 بسازید و `pip install -r requirements.txt` و بعد `pip install --no-deps -e .` را اجرا کنید.

## بازتولید سنجه‌ها

این دستور به مدل نیاز ندارد و دقیقاً همان `metrics_summary.json` را می‌سازد:

</div>

```powershell
uv run python starter_kit/evaluate.py --runs-dir runs --logs-dir logs --public-tests starter_kit/tests_public --output metrics_summary.json
```

<div dir="rtl">

## دروازهٔ آفلاین و تست‌ها

</div>

```powershell
uv run pytest -n 6
```

<div dir="rtl">

اگر با `pip` نصب کرده‌اید، همان `pytest` بدون `-n 6` کافی است.

خروجی ثبت‌شدهٔ دروازه، که قبل از اولین اجرای واقعی گرفته شده، در `logs/offline_gate.txt` است.

## اجرای دوبارهٔ آزمایش

۱. وزن‌ها را بگیرید (حدود 30 GB) و سرور مدل را بالا بیاورید. باینری `llama.cpp b13638` (نسخهٔ CUDA ویندوز) باید در `.local/llama.cpp` باشد.

</div>

```powershell
uv run python scripts/fetch_model.py
```

```powershell
powershell -ExecutionPolicy Bypass -File scripts\serve_local.ps1
```

<div dir="rtl">

۲. در یک ترمینال دیگر آزمایش را اجرا و ارزیابی کنید. نام آزمایش همان نام فایل در `configs/experiments` است: `main`، `gemini-flash-lite`، `contract-net`، `contract-net-from-c`، `faulty-peer` و `trading-fee`. برنامه روی اجرای تمام‌شده نمی‌نویسد، مگر با `--overwrite`.

</div>

```powershell
uv run teamlab run main
```

```powershell
uv run teamlab evaluate main
```

<div dir="rtl">

برای سری دوم، فایل `.env.example` را با نام `.env` کپی کنید و کلید رایگان Google AI Studio را در آن بگذارید. کلید هیچ‌وقت در Trace نوشته نمی‌شود.

## سایت و مستندات

</div>

```powershell
pnpm --dir web install
```

```powershell
pnpm --dir web dev
```

<div dir="rtl">

بعد `http://localhost:3003` را باز کنید. بخش «مستندات» همهٔ کد را از صفر توضیح می‌دهد.

## استفاده از ابزار هوش مصنوعی

پیاده‌سازی و نگارش با کمک Claude Code (Anthropic) انجام شد و پژوهش پیشینه با یک پرامپت deep research (فایل‌های `docs/research/research-prompt.md` و `docs/research/research-report.md`). جزئیات در `ai_chats.md` است.

</div>
