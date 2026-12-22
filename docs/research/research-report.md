# گزارش دیپ‌ریسرچ عملیاتی — تمرین ۴ سیستم‌های چندعاملی (A/B/C روی mini_exchange)

تصمیم نهایی: مدل اصلی `google/gemma-4-31b-it:free` روی OpenRouter است، با reasoning خاموش، `temperature=0.2`، سقف خروجی ۸۱۹۲ برای همهٔ معماری‌ها، بودجهٔ ورودی ۲۴K توکن برای هر فراخوانی و یک seed ثابت برای هر trial. Orchestrator با LangGraph 1.x به‌شکل «گراف نازک» ساخته می‌شود. یعنی nodeها مستقیم `BudgetedLLMClient` را صدا می‌زنند و از ChatOpenAI و prebuilt agentها استفاده نمی‌شود. پروتکل عمل هم متنی است: یک هدر JSON کوتاه به‌همراه بلوک فایل جداشده با delimiter. با سقف ۵۰ درخواست در روز، ۱۰ اجرا حدود ۱۰ تا ۱۲ روز طول می‌کشد. پیشنهاد ما این است که fallback کلید پولی خاموش بماند و به‌جای آن «انتظار و ادامه» پیاده شود.

## TL;DR
- **مدل و تنظیمات:** مدل اصلی Gemma 4 31B (:free) است. مدل جایگزین برای کل آزمایش Flint 1.1 (:free) است و گزینهٔ محلی Qwen3.6-35B-A3B با expert offload روی llama.cpp. تنظیمات: `temperature=0.2`، `max_output_tokens=8192`، reasoning خاموش، seed=1405 برای trial 1 و seed=1406 برای trial 2.
- **فریم‌ورک:** LangGraph ایراد جدی ندارد، به‌شرطی که فقط از StateGraph و conditional edges و checkpointer استفاده کنیم. هر سه معماری باید interface عامل–ابزار یکسانی داشته باشند و فقط پروتکل بین‌عاملی آن‌ها فرق کند. Trace فقط با TraceLogger خود تمرین ثبت می‌شود.
- **سهمیه و fallback:** سقف رایگان OpenRouter امروز ۲۰ RPM است، و ۵۰ RPD (یا ۱۰۰۰ RPD بعد از خرید دست‌کم ۱۰ دلار credit).\[1\] ۱۰ اجرا با retry و pilot به حدود ۴۰۰ درخواست نیاز دارد. استفاده از کلید پولی با §6.1 در تعارض است. پس آن را پیش‌فرض خاموش کنید، فقط با تأیید کتبی TA فعالش کنید و ارائه‌دهندهٔ واقعی هر فراخوانی را در Trace ثبت کنید.

## ۱. خلاصهٔ اجرایی (تصمیم‌های نهایی)

| مورد | تصمیم | دلیل |
|---|---|---|
| مدل اصلی | `google/gemma-4-31b-it:free` | از ۲ آوریل ۲۰۲۶ رایگان بوده و پایدارترین مدل رایگان است. context آن ۲۶۲,۱۴۴ و خروجی آن ۳۲,۷۶۸ توکن است.\[2\]\[3\] LiveCodeBench v6 = 80.0 (model card گوگل).\[4\] وزن‌هایش باز است و چند ارائه‌دهندهٔ پولی هم دارد، پس fallback «همان مدل» امکان‌پذیر است.\[2\]\[5\] |
| مدل جایگزین (برای کل آزمایش) | `recursive/flint-v1.1:free` | برای coding agent ساخته شده است. Flint 1.0 طبق گزارش خود Recursive در SWE-bench Verified به 74.2 رسیده است.\[6\]\[7\] ریسک‌ها: فقط یک provider دارد، از ۲ دسامبر ۲۰۲۶ رایگان شده و احتمال دارد دورهٔ رایگانش تمام شود.\[8\]\[9\] |
| گزینهٔ محلی (پلن B کامل) | Qwen3.6-35B-A3B (IQ4_XS) روی llama-server با `--n-cpu-moe` | محدودیت نرخ ندارد، ولی کندتر است (بخش ۴). |
| فریم‌ورک | LangGraph 1.x به‌صورت گراف نازک | بخش ۵ |
| temperature | 0.2 | پیش‌فرض toolkit است و در محدودهٔ ≤0.3 تمرین قرار دارد. |
| max_output_tokens | 8192 (یکسان برای همه) | `exchange.py` کامل احتمالاً از ۲۰۴۸ توکن بیشتر می‌شود. |
| context/ورودی | `max_input_tokens=24000`، سرور محلی روی ۳۲K | برای همهٔ معماری‌ها یکسان است و با گزینهٔ محلی هم کار می‌کند. |
| reasoning | `reasoning_enabled=False` | توکن‌های reasoning بخشی از completion_tokens حساب می‌شوند و از max_tokens کم می‌کنند (مستندات OpenRouter، مشاهده‌شده در 2026-12-20).\[10\]\[11\] |
| seed | trial1=1405، trial2=1406؛ در یک trial برای هر سه معماری یکسان | پشتیبانی واقعی از seed هنوز تأیید نشده است. probe بخش ۲ را اجرا کنید و اگر پشتیبانی نشد null ثبت کنید. |
| پروتکل عمل | متنی: هدر JSON و بلوک `<<<FILE path>>> … <<<END>>>`، با حداکثر ۲ retry | وبلاگ Aider با عنوان «LLMs are bad at returning code in JSON» (14 Aug 2024) می‌گوید: «LLMs write worse code when they're asked to wrap it in JSON». جمع‌بندی Simon Willison (16 Aug 2024) امتیاز Markdown در برابر JSON را این‌طور گزارش می‌کند: Claude 3.5 Sonnet 60.5% در برابر 54.1%، DeepSeek-Coder V2 0724 60.6% در برابر 51.1%، و GPT-4o-2024-08-06 60.8% در برابر 57.6%. |
| سقف‌های اختیاری | پایه ۳۰ call و ۱۰۰K token؛ تغییر ۲۰ call و ۵۰K token؛ یکسان و اعلام‌شده | پیشنهاد §6.4 است و بودجهٔ روزانه را قابل‌پیش‌بینی می‌کند. |
| کلید پولی | پیش‌فرض OFF؛ فقط با تأیید کتبی TA | بخش ۹ |

## ۲. جدول مقایسهٔ مدل‌ها

فهرست مدل‌های رایگان OpenRouter مدام عوض می‌شود. گزارش BetterClaw که در 7 Dec 2026 از models API گرفته شده، ۱۲ ورودی رایگان را فهرست می‌کند.\[12\] Qwen3-Coder، GPT-OSS، DeepSeek و GLM در آن نیستند.\[12\] سایت itsfree.ai در همین بازه از MiniMax M3 و GLM 5.2 در استخر رایگان نام برده است، که با این فهرست تناقض دارد.\[13\] پس روز اجرا خودتان `GET https://openrouter.ai/api/v1/models` را بگیرید و خروجی را snapshot کنید.

| مدل | Context / Max out | seed | tools / tool_choice | structured output | reasoning toggle | کیفیت کد (منبع، تاریخ) | یادداشت |
|---|---|---|---|---|---|---|---|
| gemma-4-31b-it:free | 262,144 / 32,768 | طبق سایت ثالث freellmrouter «بله». هنوز تأیید نشده | بله / بله (سایت ثالث) | response_format در فهرست است (سایت ثالث) | قابل تنظیم | LCB v6 80.0 (Gemma 4 model card، Apr 2026)\[4\] | provider: Google AI Studio. در 7 Dec 2026 دسترس‌پذیری ۳ روزه 99.40% و 31 tok/s.\[12\]\[14\] |
| gemma-4-26b-a4b-it:free | 262,144 / 32,768 | تأییدنشده | بله | تأییدنشده | قابل تنظیم | LCB v6 77.1 (model card)\[4\] | MoE با 3.8B پارامتر فعال.\[15\] provider نسخهٔ رایگان تأیید نشد. |
| flint-v1.1:free | 262,144 / ~235,929 (فقط منابع ثالث) | تأییدنشده | بله / تأییدنشده | JSON output (منبع ثالث) | دارد | Flint 1.0: SWE-bench Verified 74.2. Flint 1.1: Terminal-Bench 2.1 64.5. همه را خود Recursive گزارش داده است.\[7\]\[8\] | 39.8B MoE با ~2.5B فعال. API پولی عمومی ندارد، پس fallback پولی برایش ممکن نیست.\[8\] |
| nemotron-3-ultra-550b-a55b:free | 1,000,000 / 65,536 | تأییدنشده | بله / بله | **خیر** (FAQ OpenRouter)\[16\] | on/off در chat template | SWE-bench Verified 70.7–71.9، LCB v6 89.0 (NVIDIA HF card) | NVIDIA درخواست‌ها را لاگ می‌کند و صریحاً می‌گوید داده‌ٔ محرمانه آپلود نکنید.\[16\] availability حدود 95.9%.\[12\]\[17\] |
| nemotron-3.5-lightning:free | 1,000,000 / 65,536 | تأییدنشده | بله | خیر (تا 11 Sep 2026)\[18\] | قابل تنظیم | ایندکس مستقل پیدا نشد | provider: NVIDIA\[19\] |
| محلی: qwen3.6:35b-a3b | تا 256K نظری؛ روی ۸GB عملاً 16–32K | بله | بله | JSON mode | `reasoning_effort:"none"` | SWE-bench ادعایی 73.4% (runaihome، 2026، منبع ثانویه) | فقط با offload خبره‌ها روی رم سرعت قابل‌قبولی دارد. |
| محلی: qwen3.5:9b | 256K نظری | بله | بله، با گزارش مشکل parser\[20\] | JSON mode | `reasoning_effort:"none"` | — | با Q4_K_M حدود 6.6GB است و کاملاً در VRAM جا می‌شود.\[20\] |

**Probe پیشنهادی:** قبل از هر تصمیم قطعی این را اجرا کنید (حدود ۸ درخواست مصرف می‌کند):
```python
# probe_model.py
import json, os, urllib.request
URL="https://openrouter.ai/api/v1/chat/completions"; KEY=os.environ["OPENROUTER_API_KEY"]
def call(body):
    req=urllib.request.Request(URL,json.dumps(body).encode(),{"Authorization":f"Bearer {KEY}","Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=120) as r: return dict(r.headers), json.load(r)
M="google/gemma-4-31b-it:free"; msg=[{"role":"user","content":"Write a random 12-word sentence."}]
for s in (7,7,8):  # same seed twice, then a different seed
    h,j=call({"model":M,"messages":msg,"temperature":0.2,"seed":s,"max_tokens":64,"reasoning":{"enabled":False},
              "provider":{"require_parameters":True}})
    print(s, j.get("provider"), j["usage"], j["choices"][0]["message"]["content"])
# also: tools+tool_choice="required"; response_format; GET /api/v1/models/<id>/endpoints
```
تفسیر: اگر `require_parameters:true` همراه seed خطا برگرداند، یعنی هیچ endpointی seed را پشتیبانی نمی‌کند. در این حالت در run_start مقدار `seed=null` ثبت کنید. فیلد `provider` در پاسخ را هم ذخیره کنید.

## ۳. محدودیت‌های سطح رایگان OpenRouter و امکان‌سنجی

- **سقف‌ها** (مستند Limits در OpenRouter، مشاهده‌شده در 2026-12-20، و FAQ): مدل‌های `:free` حداکثر ۲۰ درخواست در دقیقه دارند. اگر کمتر از ۱۰ credit خریده باشید سقف روزانه ۵۰ درخواست است و با خرید ۱۰ credit یا بیشتر به ۱۰۰۰ می‌رسد.\[1\]\[21\] Developers Digest به نقل از مستند limits در OpenRouter (خوانده‌شده در 6 Nov 2026) می‌نویسد: «the higher daily ceiling is granted starting one credit below the threshold (currently 9 credits)». شمارندهٔ روزانه 00:00 UTC صفر می‌شود، یعنی 03:30 به وقت تهران.\[22\] در FAQ صفحهٔ Pricing در OpenRouter (مشاهده‌شده در 2026-12-20) آمده است: «Free models are capped at 20 requests per minute and 50 per day, rising to 1,000 per day once your account has bought at least $10 of credits. Failed attempts count toward that daily cap, and a negative balance blocks free models until you add credits.» ساختن حساب یا کلید اضافه سقف را بالا نمی‌برد.
- **بررسی قبل از اجرا:** endpoint `GET /api/v1/key` فیلدهای `is_free_tier` و `free_model_daily_requests: {used, limit, remaining}` را برمی‌گرداند. شیء `rate_limit` منسوخ شده و سقف دقیقه‌ای در این پاسخ نیست. پاسخ‌های 429 هدرهای `X-RateLimit-*` را دارند،\[23\] ولی toolkit آن‌ها را نشان نمی‌دهد. پس Orchestrator قبل از هر اجرا و بعد از هر 429 همین endpoint را صدا بزند.
- **برآورد مصرف:** ۶ اجرای پایه × ۳۰ به‌اضافهٔ ۴ اجرای تغییر × ۲۰ می‌شود ۲۶۰ فراخوانی اسمی. با ۳۰٪ retry ≈۳۴۰، و با ≈۶۰ فراخوانی pilot و smoke جمع به **≈۴۰۰ درخواست** می‌رسد.
  - با ۵۰ RPD حداقل ۸ روز کاری لازم است و با حاشیهٔ اطمینان ۱۰ تا ۱۲ روز.
  - با ۱۰۰۰ RPD همه را می‌شود در یک روز اجرا کرد.
  - سقف ۲۰ RPM گلوگاه نیست. با این حال `min_call_interval=3.5s` بگذارید.
- **برنامهٔ روزبه‌روز (با ۵۰ RPD):** روز ۰: probe و smoke در `scratch/` (۲۰ تا ۳۰ درخواست). روزهای ۱ تا ۶، هر روز یک اجرا به ترتیب s1_A_t1، s1_B_t1، s1_C_t1، s1_C_t2، s1_B_t2، s1_A_t2 (هر کدام ≤۴۰). روزهای ۷ تا ۱۰: s2_B_t1، s2_C_t1، s2_C_t2، s2_B_t2 (هر کدام ≤۲۵) و در روز ۱۰ اجرای evaluate.py. روزهای ۱۱ و ۱۲ بافر هستند. اجرایی که به سقف روزانه بخورد، فردا ادامه پیدا می‌کند (بخش ۵-هـ).

**موضوع خرید ۱۰ دلار (منطقهٔ خاکستری):** خرید credit به خودی خود «استفاده از API پولی» نیست، چون باز هم فقط مدل `:free` صدا زده می‌شود. ولی این خرید ظرفیت را با پول افزایش می‌دهد، چیزی که روح §6.1 جلویش را می‌گیرد. توصیهٔ ما: برنامه را با ۵۰ RPD بچینید. اگر زمان کم آوردید، قبل از خرید از TA تأیید کتبی بگیرید و در README اعلام کنید.

## ۴. گزینهٔ محلی روی RTX 2080 (8GB) + 32GB RAM

- **context پیش‌فرض Ollama:** روی GPUهای زیر ۲۴GiB مقدار context پیش‌فرض فقط **4096** توکن است (مستند Context length در Ollama).\[24\] این مقدار با درخواست `/v1/chat/completions` عوض نمی‌شود. یا `OLLAMA_CONTEXT_LENGTH=32768` را روی سرور ست کنید یا در Modelfile بنویسید `PARAMETER num_ctx 32768`.\[25\] سنجش BESK TECH نشان داده که `num_ctx` داخل درخواست v1 نادیده گرفته می‌شود.\[26\] با `ollama ps` مقدار واقعی را بررسی کنید.\[25\]
- **خاموش کردن thinking:** روی endpoint v1 باید `reasoning_effort:"none"` فرستاد. `think:false` روی v1 بی‌اثر است (issue شمارهٔ 14820 در ollama، 2026).\[27\] toolkit فقط `{"reasoning":{"enabled":false}}` می‌فرستد و معلوم نیست Ollama فیلد `enabled` را بفهمد. با probe تست کنید: اگر completion_tokens برای «Say OK» بیشتر از ۲۰ شد، thinking هنوز روشن است. در آن صورت یا مدل non-thinking بگیرید یا یک proxy محلی کوچک بنویسید که `reasoning_effort:"none"` را اضافه کند. proxy بیرون از toolkit است و منطق آن را تغییر نمی‌دهد.
- **جاشدن و سرعت:**
  - Qwen3.6-35B-A3B با کوانتیزهٔ UD-IQ4_XS حدود 16.5GiB است. روی RTX 3070 لپ‌تاپی ۸GB، با `--n-cpu-moe 28` سرعت تولید از 4.02 به **32.82 tok/s** رسیده و prefill به 341 tok/s (windowsforum، 2026).\[28\]
  - با تنظیمات پیش‌فرض Ollama روی سخت‌افزاری دیگر حدود 18 tok/s گزارش شده است، چون Ollama پارامتر `-ncmoe` را در اختیار کاربر نمی‌گذارد.\[29\]
  - RTX 2080 (448GB/s) هم‌ردهٔ 3070 لپ‌تاپی است، پس انتظار ۲۰ تا ۳۰ tok/s معقول است. باید با `llama-bench` روی سیستم خودتان بسنجید. Flash Attention روی Turing را هم تأیید نکردیم؛ با `llama-bench -fa 0,1` تست کنید.
- **زمان اجرا:** هر فراخوانی (~۱۰K ورودی، ~۳K خروجی) حدود ۲ تا ۳ دقیقه طول می‌کشد. پس هر اجرا حدود ۱ ساعت و کل ۱۰ اجرا ۱۰ تا ۱۲ ساعت است، بدون rate limit و منطبق با قوانین.
- **کیفیت:** مدل‌های dense که کامل در ۸GB جا می‌شوند (qwen3.5:9b، qwen2.5-coder:7b) برای پروژهٔ ۴فایلی با قرارداد دقیق ضعیف‌اند.
- **جمع‌بندی:** Gemma 4 31B روی OpenRouter کیفیت و سرعت بیشتری دارد. گزینهٔ محلی را پلن B کامل نگه دارید، نه fallback وسط آزمایش، چون عوض کردن مدل وسط کار آزمایش را بی‌اعتبار می‌کند.

## ۵. LangGraph: تحلیل و طراحی

**نسخه و پیش‌فرض‌ها:** طبق مستند Graph API، `recursion_limit` پیش‌فرض از نسخهٔ 1.1.4 برابر **10,007 super-step** است و در نسخه‌های 1.0.6 تا 1.1.3 برابر 10,000 بود.\[30\] پس در عمل سقفی وجود ندارد و باید صریحاً تنظیم شود.\[31\] اگر از سقف عبور شود `GraphRecursionError` پرتاب می‌شود. checkpointer در مرز super-stepها snapshot می‌گیرد و بعد از resume، node از ابتدا دوباره اجرا می‌شود.\[30\]

- **(الف) BudgetedLLMClient:** هیچ `BaseChatModel` یا `create_react_agent` یا `ToolNode` به کار نبرید. هر node تابعی ساده است که `gateway.chat(messages, agent_id)` را صدا می‌زند و gateway دور toolkit پیچیده شده است. prebuilt agentها به `bind_tools` نیاز دارند و دقیقاً همان چیزی‌اند که باید کنار بگذاریم.
- **(ب) Trace:** فقط `TraceLogger` toolkit استفاده شود. متغیرهای `LANGSMITH_TRACING` و `LANGCHAIN_TRACING_V2` را ست نکنید. `run_start` باید اولین سطر و `run_end` آخرین سطر باشد. پس TraceLogger را پیش از compile گراف بسازید و `run_end` را در `finally` بنویسید.
- **(ج) tool calling یا JSON متنی:** متن با retry محدود. دلایل:
  1. وبلاگ Aider (14 Aug 2024) گزارش می‌دهد «LLMs write worse code when they're asked to wrap it in JSON». مثلاً Claude 3.5 Sonnet با Markdown به 60.5% و با JSON به 54.1% رسیده است (جمع‌بندی Simon Willison، 16 Aug 2024).
  2. پشتیبانی provider رایگان از `tool_choice="required"` برای Gemma و Flint تأیید نشده است.
  3. OpenRouter بدون `require_parameters` ممکن است tools را بی‌صدا نادیده بگیرد.\[32\]

  در toolkit `action_functions=()` بگذارید تا `native_actions=False` ثبت شود.
- **(د) حلقه و سقف:** `recursion_limit` را حدود `2*max_calls+10` بگذارید. یک شمارندهٔ صریح calls و tokens هم در gateway داشته باشید. `LoopDetector` هش sha256 محتوای هر `file_write` را نگه می‌دارد. اگر ۳ نوشتن متوالی هش یکسانی روی همان مسیر داشته باشند، یا ۳ پاسخ متوالی LLM یکسان باشند، اجرا با `run_end(status="stopped", reason="repetitive_loop")` متوقف می‌شود.
- **(هـ) checkpointها:**
  - `CP_pre_change` و `CP_final` رویدادهای Trace و کپی workspace هستند و هیچ ربطی به checkpointer LangGraph ندارند.
  - SqliteSaver (با `durability="sync"`) فقط برای ادامه دادن بعد از قطع برق یا بسته شدن برنامه است.
  - برای 429 روزانه بهتر است process نمیرد: gateway تا ریست UTC صبر می‌کند تا یک run_start و یک run_end حفظ شود.
  - اگر resume واقعی لازم شد، Trace را append باز کنید، run_start دوم ننویسید و در README ذکر کنید که node نیمه‌کاره دوباره اجرا شده است.
- **(و) دسترسی فقط از طریق toolkit:** nodeها هیچ `open()` یا `subprocess` مستقیمی روی workspace ندارند. هر عملی از `dispatch(action)` می‌گذرد که فقط متدهای `WorkspaceTools` را صدا می‌زند. `_safe_path` برای مسیر خارج از workspace `PermissionError` پرتاب می‌کند ولی آن را ثبت نمی‌کند. پس dispatcher باید آن را بگیرد و یک `tool_call` با `status="rejected"` و `error="PATH_OUTSIDE_WORKSPACE"` ثبت کند.

**حکم نهایی:** LangGraph را مبنا بگیرید، فقط در همین سطح نازک. مزایایش گراف صریح برای دفاع شفاهی، conditional edges خوانا و resume است. یک pure-Python orchestrator با همین ساختار هم کاملاً قابل‌قبول است و اگر تیم با LangGraph آشنا نیست، انتخاب کم‌ریسک‌تری است.

**اصل تفکیک:** interface عامل با ابزار، یعنی اکشن‌های `list_files`، `read_file`، `write_file`، `run_tests`، `inspect_contract`، `post_message` و `done` به‌همراه قالب خروجی، در هر سه معماری یکسان است. تفاوت فقط در **پروتکل بین‌عاملی** است: مسیریابی، اینکه هر عامل چه چیزی را می‌بیند، و قفل مالکیت.

### A — Single ReAct (permissive)
- **State:** `{history_tail, last_test, calls, tokens, write_hashes, done}`
- **Nodes:** `agent_step` یک action می‌سازد، dispatch می‌کند و observation را به history اضافه می‌کند.
- **Edge:** `agent_step → agent_step` تا `done` همراه با آخرین تست سبز، یا cap، یا loop. در پایان `finalize` (CP_final و run_end).
- **Context:** SPEC_COMPACT، فهرست فایل‌ها، آخرین خروجی تست، و فقط ۶ تبادل آخر. هیچ نقش یا persona دیگری در prompt نباشد.
- **رویدادها:** llm_call و tool_call خودکار ثبت می‌شوند. message و handoff نداریم.

### B — Free-Text Team (permissive)
- **State:** `{board: list[{sender,text}], next_speaker, calls, …}`
- **Nodes:** `pm`، `developer`، `reviewer` و `route`.
- **نوبت‌دهی:** اگر پیام آخر `@Developer`، `@Reviewer` یا `@PM` داشته باشد نوبت به همان نقش می‌رسد. وگرنه چرخهٔ ثابت PM→Developer→Reviewer ادامه دارد. هر نقش در نوبت خودش تا ۳ اکشن ابزار می‌زند، روی هر فایلی.
- **چرا B به C تبدیل نمی‌شود:** در B نه artifact نسخه‌دار هست، نه JSON اجباری، نه handoff رسمی، نه owner_map، نه ارجاع خطا به مالک. همهٔ نقش‌ها ۱۲ پیام آخر تابلو را می‌بینند. هرکسی هر فایلی را می‌تواند بازنویسی کند و toolkit این را `file_overwrite` ثبت می‌کند.
- **رویدادها:** هر پیام تابلو با `log_message(sender, "all", text)` ثبت می‌شود.
- **پایان:** Reviewer پیامی با `APPROVE` بنویسد و آخرین تست سبز باشد، یا cap یا loop رخ دهد.

### C — SOP Pipeline (guarded)
- **owner_map:**
```python
OWNER_MAP = {"design_contract.json":"architect","mini_exchange/models.py":"engineer1",
  "mini_exchange/orderbook.py":"engineer1","mini_exchange/exchange.py":"engineer2",
  "mini_exchange/__init__.py":"engineer2","test_report.json":"qa"}
```
- **State:** `{contract_ver, files_ver:{path:v}, report_ver, fix_target, fix_rounds, …}`
- **جریان کار:**
  1. `architect` قرارداد را می‌نویسد.
  2. `handoff(architect→engineer1, "design_contract.json", v)` و بعد `ack(engineer1)` ثبت می‌شود. engineer2 هم قرارداد را با handoff جداگانه دریافت می‌کند.
  3. `engineer1` کار می‌کند، سپس `handoff(engineer1→engineer2, "mini_exchange/orderbook.py", v)` و `ack`.
  4. `engineer2` کار می‌کند، سپس `handoff(engineer2→qa, "mini_exchange/exchange.py", v)` و `ack`.
  5. `qa`: run_tests و inspect_contract، سپس نوشتن `test_report.json`.
  6. `route_qa`: اگر همه سبز باشد `finalize`. اگر خطا باشد `handoff(qa→owner, "test_report.json", v)` و کار به owner می‌رسد. اگر گزارش `contract_issue` داشته باشد، کار به architect می‌رسد که قرارداد v+1 را می‌نویسد و دوباره handoff می‌کند.
- **جفت‌شدن handoff/ack:** `evaluate.py` سه‌تایی `(artifact_ref, receiver, file_version)` را تطبیق می‌دهد. ack را در ابتدای node گیرنده و با **همان version** ثبت کنید، و version را از پاسخ `file_write` بگیرید، نه از شمارندهٔ خودتان. در offline gate تابع HandoffValidity را روی trace ساختگی اجرا کنید؛ نتیجه باید ۱.۰ باشد.
- **مسیریابی خطا به مالک:** QA در گزارش `suspect_file` را پر می‌کند. fallback قطعی این است: آخرین فریم traceback در خروجی pytest که در `mini_exchange/` است پیدا و با `OWNER_MAP` نگاشت می‌شود. برای ImportError، مالک ماژول نام‌برده انتخاب می‌شود. اگر دو منبع نخواندند، traceback برنده است و این تصمیم در payload ثبت می‌شود.
- **محدودیت‌ها:** سقف `fix_rounds` برابر ۴ است. هر Engineer فقط قرارداد، فایل‌های خودش، امضای عمومی فایل‌های وابسته (با AST) و گزارش هدفمند را می‌بیند.

## ۶. ساختار src/ و اسکلت Orchestrator (بدون کد موتور)

```
src/
  config.py  gateway.py  protocol.py  dispatch.py  guards.py  context.py
  prompts/{A,B_pm,B_dev,B_rev,C_arch,C_eng1,C_eng2,C_qa}.md
  arch_a.py  arch_b.py  arch_c.py  runner.py
tests_local/test_offline_gate.py
```

```python
# runner.py (skeleton)
def run(scenario:int, arch:str, trial:int):
    run_id = f"s{scenario}_{arch.upper()}_t{trial}"           # == runs/<dir> == logs/<run_id>.jsonl
    ws = Path("runs")/run_id
    if scenario == 2:                                          # copy BEFORE WorkspaceTools init
        src = Path("runs")/f"s1_{arch.upper()}_t{trial}"
        assert not ws.exists(); shutil.copytree(src, ws)       # S1 dir never touched again
    else: ws.mkdir(parents=True, exist_ok=False)
    trace = TraceLogger(f"logs/{run_id}.jsonl", run_id, scenario, arch.upper(), trial)
    mode = "guarded" if arch.upper()=="C" else "permissive"
    tools = WorkspaceTools(ws, trace, tests_public_dir=TESTS, mode=mode,
                           owner_map=OWNER_MAP if mode=="guarded" else {})
    gw = LLMGateway(trace, cfg)
    trace.log_run_start(model_id=cfg.MODEL, temperature=cfg.TEMP, seed=cfg.SEED[trial],
        mode=mode, owner_map=OWNER_MAP if mode=="guarded" else {}, provider="openrouter",
        reasoning_enabled=False, native_actions=False)
    status, reason = "error", "exception"
    try:
        if scenario == 2:
            trace.log_checkpoint("CP_pre_change", {"files": sha256_tree(ws),
                "s1_final_tests": read_s1_cp_final(src)})     # reuse S1 result: no extra test call
            spec = Path(STARTER/"CHANGE_SPEC.md").read_text()
            trace.log_change_injected("CHANGE_SPEC.md")
        status, reason = GRAPHS[arch.upper()](gw, tools, trace, change_spec=spec if scenario==2 else None)
    except CapReached as e: status, reason = "stopped", str(e)
    finally:
        trace.log_checkpoint("CP_final", {"files": sha256_tree(ws)})
        trace.log_run_end(status, reason)
```

```python
# gateway.py (skeleton) — keys never logged
class LLMGateway:
    def __init__(self, trace, cfg):
        self.primary = BudgetedLLMClient(trace, cfg.MODEL, base_url=OR_URL,
            api_key=os.environ["OPENROUTER_API_KEY"], temperature=cfg.TEMP, seed=cfg.seed,
            max_output_tokens=cfg.MAX_OUT, max_input_tokens=cfg.MAX_IN,
            max_calls=cfg.MAX_CALLS, max_total_tokens=cfg.MAX_TOK,
            min_call_interval=3.5, reasoning_enabled=False)
        self.fallback = make_fallback(cfg) if cfg.ALLOW_PAID_FALLBACK else None  # default None
        self.trace, self.consec_err = trace, 0
    def chat(self, messages, agent_id):
        for attempt in range(6):
            try:
                r = self.primary.chat(messages, agent_id); self.consec_err = 0
                if not r["content"].strip(): raise EmptyContent()   # 200 with empty body
                return r
            except LLMAPIError as e:
                self.consec_err += 1
                if self.consec_err >= 5: raise CapReached("max_consecutive_api_errors")
                q = key_info()                                # GET /api/v1/key (no key in output)
                if q and q["free_model_daily_requests"]["remaining"] == 0:
                    if self.fallback: return self._fallback(messages, agent_id, "daily_quota")
                    self.trace.log("rate_wait", agent_id, {"until":"00:00Z"}); sleep_until_utc_midnight()
                else: time.sleep(min(60, (e.retry_after or 2**attempt*5)))
            except EmptyContent: time.sleep(5)
        raise CapReached("retries_exhausted")
    def _fallback(self, messages, agent_id, why):
        self.trace.log("provider_switch", agent_id, {"to": self.fallback.provider_name,
                       "model": self.fallback.model, "reason": why})   # unknown type: ignored by evaluate
        return self.fallback.client.chat(messages, agent_id)
```
نکته: `llm_call` نام provider را ثبت نمی‌کند. رویداد `provider_switch` و فیلد `provider` در run_start این کمبود را پر می‌کنند، و evaluate رویدادهای ناشناخته را نادیده می‌گیرد. **بودجهٔ مشترک** را هم در gateway جمع بزنید، چون هر instance از BudgetedLLMClient فقط شمارندهٔ خودش را دارد.

```python
# protocol.py — text protocol with bounded retries
HDR = re.compile(r'^\s*(\{.*?\})\s*$', re.M)
FILE = re.compile(r'<<<FILE (?P<p>[\w/.\-]+)>>>\n(?P<c>.*?)\n<<<END>>>', re.S)
def parse_action(text):
    m = HDR.search(text); act = json.loads(m.group(1))          # raises -> retry
    if act["action"] == "write_file":
        f = FILE.search(text); assert f and f["p"] == act["path"]; act["content"] = f["c"]
    return act
def ask(gw, msgs, agent_id, max_retries=2):
    for i in range(max_retries + 1):
        r = gw.chat(msgs, agent_id)
        try: return parse_action(r["content"])
        except Exception as e:
            gw.trace.log("message", agent_id, {"parse_error": str(e)[:200], "retry": i}, status="error")
            msgs = msgs + [{"role":"assistant","content":r["content"][:1500]},
                           {"role":"user","content":FORMAT_REMINDER}]
    raise CapReached("unparseable_output")
```

**سقف خروجی و ابزار edit:** اگر با 8192 هم `BudgetExceededError` دیدید، یک اکشن `replace_in_file(path, old, new)` اضافه کنید که داخل dispatcher با `file_read` و `file_write` پیاده می‌شود. این اکشن را **برای هر سه معماری یکسان** ارائه و در README اعلام کنید. منطق toolkit تغییر نمی‌کند، چون فقط دو ابزار موجود ترکیب می‌شوند. یافتهٔ SWE-agent دربارهٔ Agent-Computer Interface هم پشتوانهٔ این است که ابزار ویرایش تعریف‌شده کیفیت را بالا می‌برد. ریسک: ممکن است این را «ابزار اضافه» تفسیر کنند، پس قبلش از TA بپرسید.

## ۷. دروازهٔ آفلاین (tests_local/test_offline_gate.py)

همهٔ تست‌ها با `MockLLMClient` و روی `tmp_path` اجرا می‌شوند، هرگز روی runs/. پاسخ‌های mock فقط stub بی‌معنی‌اند، مثل `class MiniExchange: pass`.
1. **JSON خراب:** پاسخ‌ها به ترتیب `["{bad json", "still bad", '{"action":"done"}']` باشند. انتظار: `ask` بعد از ۲ retry موفق شود. با `[bad]*3` باید `CapReached("unparseable_output")` پرتاب و run_end با `status=stopped` ثبت شود. تعداد llm_call باید دقیقاً ۳ باشد.
2. **حلقهٔ تکراری:** سه بار همان `write_file` با محتوای یکسان. انتظار: `repetitive_loop` و توقف تمیز. تست دیگر: با `max_calls=2` پیام توقف cap بیاید و llm_call سومی ثبت نشود.
3. **حالت guarded:** engineer1 در `mini_exchange/exchange.py` بنویسد. انتظار: `{"ok":False,"error":"NOT_OWNER"}` و یک رویداد `ownership_rejected`. حالت دیگر: نوشتن `design_contract.json` توسط architect موفق شود.
4. **اعتبار trace و sandbox:** نوشتن در `../x.py` و `/etc/x` و `C:\x` به رویداد rejected ختم شود و هیچ فایلی بیرون از tmp ساخته نشود. بعد trace را با توابع evaluate.py چک کنید: اولین رویداد run_start و آخرین run_end، وجود CP_final، timestamp دارای timezone، token_usage صحیح، و برای C مقدار HandoffValidity برابر ۱.۰. در S2 ساختگی وجود CP_pre_change و change_injected را هم چک کنید.

خروجی: `pytest tests_local -v 2>&1 | tee logs/offline_gate.txt`. evaluate باید از پوشهٔ starter-kit و از طریق `sys.path` import شود.

## ۸. پرامپت نقش‌ها، قرارداد و تزریق تغییر

**اصول برای مدل‌های کوچک:**
1. system prompt کوتاه باشد، زیر ۴۰۰ توکن، با یک مثال کامل از قالب خروجی.
2. در هر پاسخ «فقط یک action» خواسته شود.
3. فایل‌ها کامل نوشته شوند، چون toolkit فقط overwrite دارد. فقط stdlib مجاز است.
4. امضاهای عمومی کلمه‌به‌کلمه از SPEC در prompt کپی شوند. این امضاها کد موتور نیستند.
5. history خلاصه شود: ۶ observation آخر، و خروجی تست بریده‌شده به ۱۵۰۰ کاراکتر آخر.
6. به‌جای کد کامل فایل‌های دیگر، امضاهای استخراج‌شده با AST داده شود.

**قالب خروجی مشترک (در هر سه معماری یکسان):**
```
{"action":"write_file","path":"mini_exchange/models.py"}
<<<FILE mini_exchange/models.py>>>
...full file...
<<<END>>>
```
اکشن‌های دیگر هم یک‌خطی‌اند: `{"action":"read_file","path":...}`، `{"action":"run_tests","phase":"base"}`، `{"action":"post_message","to":"@Reviewer","text":...}` (فقط در B)، `{"action":"done"}`.

**خلاصهٔ پرامپت‌ها:**
- **A:** «تو یک توسعه‌دهندهٔ پایتون هستی. هدف: بستهٔ mini_exchange مطابق SPEC. چرخه: تحلیل، نوشتن یا اصلاح، اجرای تست، تصمیم.» context: SPEC_COMPACT (~۷۰۰ توکن)، فهرست فایل‌ها، آخرین نتیجهٔ تست. هیچ اشاره‌ای به نقش‌های دیگر نباشد.
- **B-PM:** نیازها را به پیام متنی کوتاه تبدیل و اولویت‌بندی می‌کند؛ اجازهٔ نوشتن فایل دارد ولی تشویق نمی‌شود. **B-Developer:** کد می‌نویسد و تست اجرا می‌کند. **B-Reviewer:** تست می‌گیرد، نقد می‌کند و مجاز است مستقیماً فایل را اصلاح کند. هر سه SPEC و ۱۲ پیام آخر تابلو را می‌بینند، فقط با متن آزاد و @mention.
- **C-Architect:** فقط `design_contract.json` را طبق schema زیر می‌نویسد و کد نمی‌نویسد. **C-Engineer1/2:** «فقط فایل‌های خودت؛ قرارداد را دقیق دنبال کن؛ اگر قرارداد ناقص است `{"action":"escalate","reason":...}` بده.» **C-QA:** تست و contract_inspect را اجرا و `test_report.json` را با فیلدهای `{version, passed, failed, failures:[{test, error_type, suspect_file, owner, excerpt}], contract_issue:bool}` می‌نویسد.

**الگوی design_contract.json (فقط schema):**
```json
{"version": 1,
 "modules": {"mini_exchange/models.py": {"owner":"engineer1",
     "exports": [{"name":"Order","kind":"dataclass","fields":[["order_id","int"],["...","..."]]}]},
   "mini_exchange/orderbook.py": {"owner":"engineer1",
     "exports": [{"name":"OrderBook","methods":[{"name":"<internal_method>","params":[["order","Order"]],"returns":"list[Trade]"}]}]},
   "mini_exchange/exchange.py": {"owner":"engineer2","public_api":"copy 7 signatures verbatim from SPEC"},
   "mini_exchange/__init__.py": {"owner":"engineer2","exports":["MiniExchange"]}},
 "imports": [["mini_exchange/exchange.py","mini_exchange/orderbook.py",["OrderBook"]]],
 "error_mapping": [{"condition":"<validation rule id from SPEC>","exception":"ValueError"}],
 "io_types": {"Trade->dict":"<schema keys from SPEC Appendix A>"},
 "change_log": []}
```

**تزریق CHANGE_SPEC در سناریوی ۲:**
- **B:** متن کامل CHANGE_SPEC.md (~۳۵۰ توکن) با فرستنده `orchestrator` روی تابلو گذاشته می‌شود. PM شروع می‌کند و بقیه مثل سناریوی ۱ است.
- **C:** CHANGE_SPEC فقط به Architect داده می‌شود. Architect قرارداد v2 را می‌نویسد که در `change_log` آن نقاط تغییر C1 تا C4 (IOC، FOK، EXPIRED) با فایل مالک هر کدام مشخص شده است. بعد handoff جدید به engineer1 و engineer2 با version جدید انجام می‌شود، و QA اول با `phase="change"` و بعد با `phase="base"` تست می‌گیرد تا رگرسیون پیدا شود.

## ۹. لایهٔ rate limit و fallback، و بحث انطباق با قوانین

- **ترتیب رفتار در gateway:**
  1. با 429 یا 5xx، backoff نمایی 5، 10، 20 تا سقف 60 ثانیه.
  2. سپس `GET /api/v1/key`؛ اگر `remaining==0` بود، صبر تا 00:00 UTC.
  3. با ۵ خطای متوالی، پایان اجرا با وضعیت stopped.
  4. هر خطا را toolkit خودش به‌صورت `api_error` ثبت می‌کند.
- **کلیدها:** فقط از env خوانده شوند و `.env` در `.gitignore` و بیرون از zip باشد. قبل از zip، `grep -r "sk-or-\|sk-" logs runs` باید خالی باشد. subprocess تست‌ها env پاک‌شده دارد (طبق toolkit).
- **ارزیابی صادقانه:** §6.1 خرید API پولی را صراحتاً ممنوع کرده و §6.4 برای rate limit «صبر و ادامه» را تجویز کرده است. صبر کردن طبق بخش ۳ عملاً ۱۰ تا ۱۲ روز زمان می‌برد و ممکن است. پس fallback پولی **ضرورتی ندارد** و ریسک بی‌اعتبار شدن آزمایش را بالا می‌برد، چون «همان مدل» روی ارائه‌دهندهٔ دیگر ممکن است quantization، serving، tokenizer یا رفتار seed متفاوتی داشته باشد. توصیه:
  1. `ALLOW_PAID_FALLBACK=False` پیش‌فرض باشد.
  2. اگر فعال شد، فقط با تأیید کتبی TA و برای همان model ID، با ثبت `provider_switch` و گزارش درصد فراخوانی‌های fallback برای هر اجرا در README و report.
  3. اگر این سهم در یک اجرا از ۱۰٪ بیشتر شد، آن را در Threats to validity بیاورید.
  4. گزینهٔ منطبق دیگر اجرای کامل محلی است (بخش ۴).
- **ریزش مدل و حریم خصوصی:** BetterClaw (Dec 2026) هشدار می‌دهد «Free variants can be throttled or removed without notice».\[12\] endpointهای رایگان NVIDIA صراحتاً لاگ می‌گیرند.\[16\] در تنظیمات privacy حساب OpenRouter اجازهٔ endpointهای رایگان را خودتان بررسی کنید؛ متن دقیقش در این تحقیق تأیید نشد. در run_start پاسخ `/api/v1/models/<id>/endpoints` را snapshot کنید.

## ۱۰. پشتوانهٔ علمی و پیش‌بینی‌ها

- **MetaGPT (Hong et al., ICLR 2024):** SOP و خروجی‌های ساخت‌یافته جای گفت‌وگو را می‌گیرند. با GPT-4 به HumanEval 85.9% و MBPP 87.7% رسیده است. در SoftwareDev، executability برای MetaGPT 3.75 و برای ChatDev 2.25 بوده و هزینهٔ بازبینی انسانی 0.83.\[33\]\[34\] هزینه‌اش توکن بیشتر است.\[35\] **پیش‌بینی:** C کمترین import/attribute error و بیشترین APICompliance را دارد، ولی بیشترین توکن را مصرف می‌کند.
- **ChatDev (Qian et al., ACL 2024):** chat chain بین نقش‌ها. پیش‌بینی: B که نزدیک‌ترین معماری به ChatDev است، hallucination آبشاری و `file_overwrite` بالا خواهد داشت.
- **AgentVerse (Chen et al., ICLR 2024):** recruitment پویای نقش‌ها و رفتارهای emergent مثبت و منفی. پیش‌بینی: بدون پروتکل، واریانس بین دو trial بالاست (اثر روی Reliable@2). جزئیات کمّی آن در این تحقیق دوباره بررسی نشد.
- **Wang et al. (ACL 2024):** تک‌عامل با prompt قوی تقریباً به بهترین روش بحث چندعامله می‌رسد.\[36\] پیش‌بینی: A احتمالاً بهترین TPR به‌ازای توکن را دارد.
- **Anthropic (13 Jun 2025):** در پست مهندسی «How we built our multi-agent research system» آمده است: «In our data, agents typically use about 4× more tokens than chat interactions, and multi-agent systems use about 15× more tokens than chats». همان پست می‌گوید «most coding tasks involve fewer truly parallelizable tasks than research». پیش‌بینی: هزینهٔ B و C چند برابر A است.
- **Cognition (Walden Yan، «Don't Build Multi-Agents»، 2025-06-12):** دو اصل مطرح می‌کند: «Principle 1: Share context, and share full agent traces, not just individual messages» و «Principle 2: Actions carry implicit decisions, and conflicting decisions carry bad results». این دیدگاه با رویکرد «فقط artifact» در C در تنش است؛ نکتهٔ خوبی برای Threats to validity.
- **MAST (Cemri et al., NeurIPS 2025 D&B):** ۱۴ حالت شکست در ۳ دسته، از ۱۶۴۲ trace، با κ=0.88. سهم دسته‌ها: System design 44.2%، Inter-agent misalignment 32.3%، Task verification 23.5%.\[37\]\[38\] نسخهٔ قبلی مقاله 41.77/36.94/21.30 گزارش کرده بود.\[39\] ادعای مقاله: بهتر شدن مدل پایه به‌تنهایی کافی نیست.\[40\]

**نگاشت MAST به رویدادهای Trace (برای postmortem):**

| حالت MAST | نشانه در Trace | معماری محتمل |
|---|---|---|
| 1.1 Disobey task spec | contract_inspect شکست، امضای غلط | A, B |
| 1.2 Disobey role spec | Reviewer در B فایل اصلی را بازنویسی می‌کند | B |
| 1.3 Step repetition | هش write تکراری، loop stop | A, B |
| 1.5 Unaware of termination | ادامهٔ کار بعد از سبز شدن تست‌ها، رسیدن به cap | B |
| 2.4 Information withholding | قرارداد ناقص و ImportError بین ماژول‌ها | C |
| 2.5 Ignored other agent's input | گزارش QA نادیده گرفته و همان خطا تکرار می‌شود | B, C |
| 2.6 Reasoning-action mismatch | پیام می‌گوید «X را درست کردم» ولی file_write ندارد | همه |
| 3.1 Premature termination | `done` قبل از اجرای تست | A |
| 3.3 Incorrect verification | QA گزارش pass می‌دهد ولی تست fail است | C |

برای هر postmortem ثبت کنید: بخشی از trace، دستهٔ MAST، علت ریشه‌ای (مدل یا معماری)، نقش مقصر، و اصلاح معماری.

## ۱۱. پروتکل اجرا و جدول ریسک

- **ترتیب:** S1 در t1 به ترتیب A، B، C و در t2 به ترتیب C، B، A. S2 در t1 به ترتیب B، C و در t2 به ترتیب C، B. seed برای t1 برابر 1405 و برای t2 برابر 1406. هر S2 فقط بعد از تمام شدن S1 متناظرش اجرا می‌شود.
- **قبل و بعد:** model ID، تاریخ، provider و snapshot مدل در README و run_start ثبت شوند. بعد از هر اجرا `runs/s1_*` فقط‌خواندنی شود (`chmod -R a-w`) و hash آن ثبت شود.

| ریسک | تشخیص | راهکار |
|---|---|---|
| JSON یا قالب خراب | parse_error در trace | پروتکل متنی، ۲ retry، یادآوری قالب |
| ImportError بین ماژول‌ها | `detected_error_types` | قرارداد imports در C؛ در A و B تزریق امضاهای AST |
| پر شدن context | BudgetExceededError ورودی | history کوتاه، امضا به‌جای کد، `max_input_tokens` |
| خروجی بریده‌شده | SyntaxError، فایل ناقص | سقف 8192، reasoning خاموش، replace_in_file یکسان |
| reasoning پنهان سقف را مصرف می‌کند | completion_tokens زیاد با محتوای کوتاه | `reasoning_enabled=False` و probe |
| حذف مدل رایگان وسط کار | 404/429 مداوم | اجرای فشرده و snapshot؛ در بدترین حالت تکرار هر ۱۰ اجرا با مدل جایگزین |
| ویرایش دستی کد موتور | hash workspace در مقایسه با trace | قانون تیمی و کپی فقط‌خواندنی |
| تغییر پوشهٔ S1 | hash ذخیره‌شده | copytree به S2 و قفل فایل‌سیستم |
| نشت کلید | grep پیش از zip | کلید فقط در env، بدون لاگ هدر |
| تست قبل از تغییر IntegrationErrors را بالا می‌برد | — | CP_pre_change نتیجهٔ S1 را دوباره استفاده می‌کند |
| HandoffValidity کمتر از ۱ | evaluate روی smoke | ack با version خروجی file_write |

## ۱۲. چک‌لیست عملیاتی

1. یک repo بسازید و starter-kit را بدون تغییر در `starter/` بگذارید. `pip install langgraph langgraph-checkpoint-sqlite pytest` و نسخه‌ها را pin کنید.
2. `GET /api/v1/key` را صدا بزنید و models API را snapshot کنید.
3. `probe_model.py` را روی Gemma 4 31B و Flint 1.1 اجرا کنید و بعد مدل را **قفل کنید**.
4. اگر گزینهٔ محلی را می‌خواهید، llama-server با `--n-cpu-moe` و `llama-bench` را تست کنید.
5. `config.py`، `gateway.py`، `protocol.py`، `dispatch.py` و `guards.py` را پیاده کنید.
6. چهار تست offline gate را بنویسید و `logs/offline_gate.txt` را بسازید.
7. پرامپت‌ها و گراف‌های A، B و C را بنویسید و تفاوت پروتکل‌ها را در README جدول کنید.
8. smoke run را در `scratch/` اجرا کنید و evaluate.py را روی آن بگیرید.
9. README را تکمیل کنید: مدل، تاریخ، provider، تنظیمات، capها، seedها، ترتیب، سیاست fallback و درخواست تأیید TA.
10. ۱۰ اجرا را طبق برنامهٔ روزبه‌روز انجام دهید و بعد از هر اجرا hash بگیرید و پوشه را قفل کنید.
11. evaluate.py را دو بار اجرا کنید و `metrics_summary.json` را diff بگیرید: باید یکسان باشند.
12. نمودار TPR در برابر توکن، مقایسهٔ CPR و RegressionRate بین B و C، دو postmortem با نگاشت MAST، report.pdf و ai_chats.md را آماده کنید.

## Caveats
- مشخصات مدل‌های رایگان مربوط به 7 تا 20 دسامبر 2026 است. seed، tool_choice و response_format برای Gemma و Flint فقط از منابع ثالث آمده‌اند و پرچم `reasoning.mandatory` هیچ‌کدام تأیید نشد. probe بخش ۲ مرجع نهایی است.
- بنچمارک‌ها را سازندگان گزارش کرده‌اند، نه ارزیاب مستقل.
- سرعت‌های محلی از سخت‌افزار مشابه گرفته شده‌اند، نه از RTX 2080.
- پیش از نقل عدد از AgentVerse و ChatDev در report.pdf، متن اصلی را ببینید.

## Sources

1. [Pricing](https://openrouter.ai/pricing)
2. [Gemma 4 31B (free) - API Pricing & Benchmarks](https://openrouter.ai/google/gemma-4-31b-it:free)
3. [Gemma 4 31B - Free Multimodal Model on OpenRouter, 262K Context](https://freemodels.net/en/providers/openrouter/google_gemma-4-31b-itfree_free/)
4. [Gemma 4 Benchmarks - Full scores for all five model sizes](https://gemmai4.com/benchmark/)
5. [Free Google: Gemma 4 31B (free) AI Model & API by OpenRouter — Rate Limits & Config](https://www.free-model.com/models/openrouter/google-gemma-4-31b-it/)
6. [Recursive Flint 1.1 - Free Coding Model on OpenRouter, 262K Context](https://freemodels.net/en/providers/openrouter/recursive_flint-v1.1free_free/)
7. [Recursive Releases Flint, an Open-Weights Coding Model Built to Run on a Laptop](https://digintoai.com/en/articles/recursive-flint-open-weights-coding-model)
8. [Recursive Releases Flint 1.1 Coding Model](https://chats-llm.com/en/blog/flint-1-1-release)
9. [Recursive’s Flint 1.1 goes free on OpenRouter - Sulat AI & Tech News](https://news.sulat.com/2026/12/03/recursive-flint-openrouter/)
10. [Coolhand Labs](https://coolhandlabs.com/inference-apis/openrouter-google-gemma-4-31b-it-free)
11. <https://openrouter.ai/docs/guides/best-practices/reasoning-tokens>
12. [OpenRouter Free Models (Dec 2026): List, Limits, Picks](https://www.betterclaw.io/blog/openrouter-free-models)
13. [OpenRouter free tier — limits, API key and code](https://itsfree.ai/provider/openrouter/)
14. [Google: Gemma 4 31B (free) (Google) - Free on OpenRouter](https://freellmrouter.com/models/google/gemma-4-31b-it:free)
15. [What Is Google Gemma 4? Architecture, Benchmarks, and Why It Matters](https://wavespeed.ai/blog/posts/what-is-google-gemma-4/)
16. [Nemotron 3 Ultra (free) - API Pricing & Benchmarks](https://openrouter.ai/nvidia/nemotron-3-ultra-550b-a55b:free/providers)
17. [nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16 · Hugging Face](https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16)
18. [What Is Nemotron 3.5 Lightning? Specs, Context, and API](https://openrouter.ai/blog/insights/nemotron-3-5-lightning/)
19. [Nemotron 3.5 Lightning (free) - API Pricing & Benchmarks](https://openrouter.ai/nvidia/nemotron-3.5-lightning:free)
20. [Best Ollama Model for Coding (2026): Picks by VRAM Tier](https://www.agenticwire.news/article/best-ollama-model-for-coding)
21. [OpenRouter FAQ](https://openrouter.ai/docs/faq)
22. [OpenRouter Free Tier 2026: Free Models, Limits, 50 or 1,000/Day](https://klymentiev.com/blog/openrouter-free-tier)
23. <https://openrouter.ai/docs/api_reference/limits>
24. [Context length - Ollama](https://docs.ollama.com/context-length)
25. [Ollama Context Length: Check and Increase num\_ctx (2026)](https://freakyjolly.com/ollama-context-length/)
26. [Ollama Context Length: What Happens When Your Prompt Does Not Fit · BESK TECH](https://besk.tech/articles/ollama-context-length)
27. [Benchmarking Ollama thinking models: my agent CLI never sent thinking off - DEV Community](https://dev.to/iam-tech/benchmarking-ollama-thinking-models-my-agent-cli-never-sent-thinking-off-2i7c)
28. [llama.cpp n-cpu-moe: Run Qwen3 35B Faster on 8GB RTX Laptop GPUs](https://windowsforum.com/news/llama-cpp-n-cpu-moe-run-qwen3-35b-faster-on-8gb-rtx-laptop-gpus.449607/)
29. [Running Qwen3.6 35B at 40 TPS on Consumer Hardware — Compiled Thoughts](https://www.compiledthoughts.dev/blog/anantamatrix_blog_01.html)
30. [Graph API overview - Docs by LangChain](https://docs.langchain.com/oss/python/langgraph/graph-api)
31. [Hierarchical planning: when a subtask tree actually helps (and when it's just overhead) — ACHIVX Forum](https://forum.achivx.com/threads/hierarchical-planning-when-a-subtask-tree-actually-helps-and-when-it-s-j)
32. [Research: OpenRouter — tool-calling models, limits, data policy · Issue #204 · Kevin-RB/possum-receipt · GitHub](https://github.com/Kevin-RB/possum-receipt/issues/204)
33. [Published as a conference paper at ICLR 2024 METAGPT: META PROGRAMMING FOR A](https://arxiv.org/pdf/2308.00352)
34. [Foundations: MetaGPT: Meta Programming for Multi-Agent Collaborative Framework · Issue #1495 · jjakimoto/research-issues · GitHub](https://github.com/jjakimoto/research-issues/issues/1495)
35. [agent-research-book/docs/91-metagpt-deep.md at main · ndqkhanh/agent-research-book · GitHub](https://github.com/ndqkhanh/agent-research-book/blob/main/docs/91-metagpt-deep.md)
36. [\[2402.18272\] Rethinking the Bounds of LLM Reasoning: Are Multi-Agent Discussions the Key?](https://arxiv.org/abs/2402.18272)
37. [Why Multi-Agent LLM Systems Fail: The Failure Modes, Mapped](https://tacnode.io/post/why-multi-agent-systems-fail)
38. [Why Do Multi-Agent LLM Systems Fail?](https://www.alphaxiv.org/abs/2503.13657)
39. [Silent Failure in LLM Agent Systems: The Entropy Principle and the Inevitable Disorder of Autonomous Agents](https://arxiv.org/pdf/2606.08162)
40. [The Six Sigma Agent: Achieving Enterprise-Grade Reliability in LLM Systems Through Consensus-Driven Decomposed Execution](https://arxiv.org/pdf/2601.22290)
