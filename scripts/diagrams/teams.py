"""Figures about the exercise itself: the order book and the teams."""

from __future__ import annotations

from diagrams.canvas import Canvas


def order_book() -> Canvas:
    c = Canvas(1000, 400)
    c.text(230, 34, "خریداران (bids)", size=17, bold=True)
    c.text(520, 34, "فروشندگان (asks)", size=17, bold=True)
    for i, (who, price, qty) in enumerate([("سارا", 100, 4), ("رضا", 98, 6), ("سارا", 95, 2)]):
        c.box(110, 52 + i * 62, 240, 50, f"{who}: {qty} واحد، هر کدام {price}", tone="a", size=15.5)
    for i, (who, price, qty) in enumerate([("مینا", 103, 3), ("امید", 104, 5), ("مینا", 110, 9)]):
        tone = "b" if i < 2 else "grey"
        c.box(400, 52 + i * 62, 240, 50, f"{who}: {qty} واحد، هر کدام {price}", tone=tone, size=15.5)
    c.text(375, 262, "هر چه بالاتر، قیمت بهتر؛ در قیمت برابر، هر که زودتر آمده", size=14.5, muted=True)
    c.box(740, 62, 230, 92, "سفارش تازهٔ علی", "BUY", "5 واحد، حداکثر 105", tone="c")
    c.arrow((740, 92), (640, 77), tone="c", label="اول", shift=(0, -8))
    c.arrow((740, 128), (640, 139), tone="c", label="بعد", shift=(0, 20))
    c.band(110, 288, 860, 96, "good")
    c.text(
        540,
        316,
        "نتیجه: علی 3 واحد را 103 و 2 واحد را 104 می‌خرد و پول اضافهٔ قفل‌شده برمی‌گردد",
        size=15,
        bold=True,
    )
    c.text(540, 343, "قفل اولیه: 5 × 105 = 525", size=15.5, muted=True)
    c.text(540, 367, "پرداخت: 3 × 103 + 2 × 104 = 517، برگشت: 8", size=15.5, muted=True)
    return c


def three_teams() -> Canvas:
    c = Canvas(1200, 560)
    for i, (tone, title, note) in enumerate(
        [
            ("a", "A: تک‌عامل", "یک نفر، یک حلقه"),
            ("b", "B: گفت‌وگوی آزاد", "سه نقش، یک تابلوی پیام"),
            ("c", "C: خط تولید (SOP)", "چهار نقش، سند رسمی، قفل فایل"),
        ]
    ):
        x = 10 + i * 400
        c.band(x, 10, 380, 540, tone, radius=18)
        c.text(x + 190, 46, title, size=19, bold=True)
        c.text(x + 190, 72, note, size=15.5, muted=True)

    # A: the ReAct loop
    c.box(110, 130, 180, 62, "فکر کن", "reason", tone="plain")
    c.box(110, 290, 180, 62, "انجام بده", "act", tone="plain")
    c.arrow((170, 192), (170, 290), tone="a", label="اقدام", shift=(-28, 4))
    c.arrow((230, 290), (230, 192), tone="a", label="نتیجه", shift=(30, 4))
    c.box(80, 440, 240, 66, "فایل‌ها و تست‌ها", "هر فایلی را می‌نویسد", tone="grey")
    c.arrow((200, 352), (200, 440), tone="a", both=True)

    # B: the message board
    c.box(500, 235, 200, 70, "تابلوی پیام", "متن آزاد برای همه", tone="warn")
    c.box(535, 110, 130, 56, "PM", "برنامه‌ریز", tone="plain")
    c.box(425, 345, 140, 56, "Developer", "برنامه‌نویس", tone="plain")
    c.box(635, 345, 140, 56, "Reviewer", "بازبین", tone="plain")
    c.arrow((600, 166), (600, 235), tone="b", both=True)
    c.arrow((495, 345), (545, 305), tone="b", both=True)
    c.arrow((705, 345), (655, 305), tone="b", both=True)
    c.box(480, 450, 240, 66, "فایل‌ها و تست‌ها", "همه، همه‌جا می‌نویسند", tone="grey")
    c.arrow((495, 401), (560, 450), tone="b")
    c.arrow((705, 401), (640, 450), tone="b")

    # C: the production line
    c.box(830, 100, 150, 52, "Architect", tone="plain")
    c.box(1020, 100, 150, 52, "design_contract", tone="warn", size=14.5)
    c.arrow((980, 126), (1020, 126), tone="c")
    c.box(830, 200, 150, 60, "Engineer 1", "models, orderbook", tone="plain", size=15.5)
    c.box(1020, 200, 150, 60, "Engineer 2", "exchange, init", tone="plain", size=15.5)
    c.arrow((1060, 152), (1060, 176), (905, 176), (905, 200), tone="c")
    c.arrow((1110, 152), (1110, 200), tone="c")
    c.arrow((980, 230), (1020, 230), tone="c")
    c.box(920, 312, 160, 56, "QA", "اجرای تست‌ها", tone="plain")
    c.arrow((1095, 260), (1095, 340), (1080, 340), tone="c")
    c.arrow((920, 340), (850, 340), (850, 260), tone="bad", dashed=True, label="رد شد", shift=(-8, 20))
    c.arrow((1000, 368), (1000, 450), tone="good", label="قبول شد", shift=(38, 4))
    c.box(880, 450, 240, 66, "فایل‌ها و تست‌ها", "هر کس فقط فایل خودش", tone="grey")
    return c


def pipeline() -> Canvas:
    c = Canvas(1100, 430)
    c.box(20, 52, 170, 90, "Architect", "طراحی قرارداد", tone="c")
    c.box(320, 52, 180, 90, "Engineer 1", "models.py", "orderbook.py", tone="c")
    c.box(620, 52, 180, 90, "Engineer 2", "exchange.py", "__init__.py", tone="c")
    c.box(920, 52, 160, 90, "QA", "تست و گزارش", tone="c")
    c.arrow((190, 97), (320, 97), tone="c", label="contract v1")
    c.arrow((500, 97), (620, 97), tone="c", label="code v1")
    c.arrow((800, 97), (920, 97), tone="c", label="code v1")
    c.arrow((105, 52), (105, 18), (710, 18), (710, 52), tone="c", label="contract v1", at=0.62, shift=(0, 16))
    c.box(400, 230, 330, 62, "test_report.json", "کدام تست، کدام فایل، چرا", tone="bad")
    c.arrow((1000, 142), (1000, 261), (730, 261), tone="bad", label="اگر قرمز بود", at=0.72)
    c.arrow((470, 230), (410, 142), tone="bad", dashed=True)
    c.arrow((660, 230), (710, 142), tone="bad", dashed=True)
    c.arrow(
        (400, 261),
        (105, 261),
        (105, 142),
        tone="bad",
        dashed=True,
        label="اگر خود قرارداد غلط بود",
        at=0.42,
        shift=(0, 20),
    )
    c.text(565, 210, "فقط به صاحب فایل معیوب", size=14.5, muted=True)
    c.band(20, 330, 1060, 82, "grey")
    c.text(
        550,
        362,
        "هر فلش یک handoff است: فرستنده نسخهٔ سند را ثبت می‌کند و گیرنده همان نسخه را تأیید می‌کند (ack)",
        size=16,
        bold=True,
    )
    c.text(550, 390, "جعبه‌ابزار درس، نوشتن هر کس در فایل دیگری را رد می‌کند: NOT_OWNER", size=15.5, muted=True)
    return c


def contract_net() -> Canvas:
    c = Canvas(1100, 470)
    steps = [
        ("1. اعلام", "cfp", "مدیر کارها را", "روی تابلو می‌گذارد"),
        ("2. پیشنهاد", "propose", "هر کارگر می‌گوید", "چقدر مطمئن است"),
        ("3. واگذاری", "accept", "امتیاز بالاتر برنده", "و صاحب فایل می‌شود"),
        ("4. انجام", "inform-done", "برنده کد را می‌نویسد", "و تحویل می‌دهد"),
        ("5. بررسی", "verify", "مدیر خودش", "تست‌ها را اجرا می‌کند"),
    ]
    for i, (title, code, *lines) in enumerate(steps):
        c.box(20 + i * 218, 40, 176, 112, title, code, *lines, tone="d")
        if i:
            c.arrow((196 + (i - 1) * 218, 96), (20 + i * 218, 96), tone="d")
    c.arrow(
        (980, 152),
        (980, 206),
        (108, 206),
        (108, 152),
        tone="bad",
        dashed=True,
        label="تست قرمز: کار تعمیر تازه اعلام می‌شود و اعتبار نویسندهٔ فایل کم می‌شود",
        shift=(0, -8),
    )
    c.band(20, 240, 1060, 210, "grey")
    c.text(550, 272, "یک حراج نمونه برای کار exchange.py", size=15.5, bold=True)
    c.text(
        550,
        296,
        "امتیاز = اطمینان اعلام‌شده × اعتبار − 0.15 برای هر کاری که در همین دور برده",
        size=15.5,
        muted=True,
    )
    rows = [
        ("worker1", 0.95, 1.0, 1, "0.80"),
        ("worker2", 0.92, 1.0, 0, "0.92"),
        ("worker3", 1.0, 0.6, 0, "0.60"),
    ]
    for i, (name, confidence, reputation, load, score) in enumerate(rows):
        tone = "good" if name == "worker2" else "plain"
        c.box(
            60 + i * 335,
            316,
            310,
            112,
            name,
            f"اطمینان {confidence}",
            f"اعتبار {reputation}، کار قبلی {load}",
            f"امتیاز {score}",
            tone=tone,
        )
    return c


def faulty_peer() -> Canvas:
    c = Canvas(1100, 440)
    c.box(420, 20, 260, 84, "engineer2 معیوب", "کد بدون قفل موجودی", "گزارش: «15 تست قبول»", tone="bad")
    c.band(20, 140, 510, 280, "grey", radius=18)
    c.band(570, 140, 510, 280, "c", radius=18)
    c.arrow((480, 104), (480, 124), (275, 124), (275, 190), tone="bad")
    c.arrow((620, 104), (620, 124), (825, 124), (825, 190), tone="bad")
    c.text(120, 172, "C-TRUST", size=17, bold=True)
    c.text(980, 172, "C-GUARD", size=17, bold=True)
    c.box(105, 190, 340, 62, "QA گزارش را باور می‌کند", "هیچ تستی اجرا نمی‌شود", tone="plain")
    c.box(105, 330, 340, 62, "تحویل محصول خراب", "پروژه «موفق» اعلام می‌شود", tone="bad")
    c.arrow((275, 252), (275, 330), tone="bad")
    c.box(605, 190, 440, 62, "QA خودش تست‌ها را اجرا می‌کند", "ادعا با اندازه‌گیری مقایسه می‌شود", tone="plain")
    c.box(605, 330, 200, 62, "بار اول: تذکر", "برگشت به engineer2", tone="warn")
    c.box(845, 330, 200, 62, "بار دوم: تعویض", "فایل به engineer3", tone="good")
    c.arrow((705, 252), (705, 330), tone="c", label="claim_mismatch", shift=(-54, 4))
    c.arrow((945, 252), (945, 330), tone="c", label="claim_mismatch", shift=(54, 4))
    return c


def fee_cash() -> Canvas:
    c = Canvas(1100, 380)
    c.text(
        550, 32, "علی 3 واحد می‌خرد؛ سقف قیمت علی 100، قیمت معامله 80، کارمزد هر واحد 2", size=16, bold=True
    )
    c.box(30, 70, 250, 90, "علی قفل می‌کند", "(100 + 2) × 3 = 306", tone="a")
    c.box(390, 56, 260, 54, "فروشنده: 80 × 3 = 240", tone="b", size=15.5)
    c.box(390, 122, 260, 54, "صرافی: 2 × 3 = 6", tone="warn", size=15.5)
    c.box(390, 188, 260, 54, "برگشت به علی: 20 × 3 = 60", tone="good", size=15.5)
    for y in (83, 149, 215):
        c.arrow((280, 115), (335, 115), (335, y), (390, y), tone="a")
    c.box(790, 70, 280, 74, "قانون قدیمی", "جمع پول کاربران ثابت است", tone="bad")
    c.box(790, 168, 280, 74, "قانون تازه", "پول کاربران + کارمزدها ثابت است", tone="good")
    c.arrow(
        (650, 149),
        (700, 149),
        (700, 107),
        (790, 107),
        tone="bad",
        dashed=True,
        label="6 واحد کم",
        at=0.8,
        shift=(4, -8),
    )
    c.arrow((650, 149), (700, 149), (700, 205), (790, 205), tone="good")
    c.band(30, 280, 1040, 80, "grey")
    c.text(
        550,
        311,
        "اگر عامل‌ها فقط «پول را کم کنند» و قانون پایستگی را به‌روز نکنند، بررسی داخلی خود برنامه خطا می‌دهد",
        size=16,
        bold=True,
    )
    c.text(
        550,
        338,
        "به همین دلیل کارمزد تغییر خوبی برای سنجیدن فهم کل سیستم است، نه یک تابع",
        size=15.5,
        muted=True,
    )
    return c
