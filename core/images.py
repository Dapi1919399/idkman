"""رسم كل صور البوت بمكتبة Pillow."""
import contextvars
import io
import logging
import math
import urllib.request
import unicodedata
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

ASSETS = Path(__file__).resolve().parent.parent / "assets"
BG, PANEL, WHITE, MUTED = (24, 26, 36), (37, 40, 55), (245, 246, 250), (165, 170, 190)
ACCENT, RED, YELLOW = (130, 110, 255), (235, 80, 90), (250, 200, 60)
PALETTE = [(235, 80, 90), (70, 140, 240), (250, 190, 50), (60, 180, 120),
           (160, 100, 230), (240, 130, 60), (50, 185, 200), (225, 95, 165)]
W = 800
RAQM = features.check("raqm")
GAME = contextvars.ContextVar("game", default="general")

# لكل لعبة: (لون فوق، لون تحت، لون مميز، الاسم)
THEMES = {
    "general": ((52, 48, 110), (17, 16, 38), (150, 135, 255), "ألعاب"),
    "roulette": ((120, 32, 52), (35, 10, 20), (255, 112, 128), "روليت"),
    "xo": ((22, 82, 128), (8, 22, 42), (80, 200, 255), "اكس او"),
    "mafia": ((72, 24, 34), (10, 8, 12), (230, 70, 80), "مافيا"),
    "chairs": ((130, 72, 24), (38, 20, 8), (255, 168, 76), "كراسي"),
    "dice": ((24, 108, 82), (6, 30, 26), (80, 230, 170), "نرد"),
    "flags": ((26, 70, 150), (8, 18, 48), (110, 165, 255), "خمن الدولة"),
    "mine": ((86, 86, 36), (22, 22, 10), (224, 226, 84), "لغم"),
    "connect4": ((42, 52, 150), (12, 14, 46), (255, 205, 70), "وصل أربعة"),
    "spy": ((96, 40, 128), (26, 10, 40), (214, 125, 255), "برا السالفة"),
    "rps": ((132, 38, 100), (36, 10, 30), (255, 110, 200), "حجرة ورقة مقص"),
    "hide": ((18, 96, 108), (6, 24, 32), (75, 224, 226), "غميضة"),
    "win": ((138, 104, 22), (40, 28, 6), (255, 214, 90), "مبروك"),
}

ALEXANDRIA = ASSETS / "Alexandria.ttf"
ALEXANDRIA_URL = ("https://raw.githubusercontent.com/google/fonts/main/ofl/alexandria/"
                  "Alexandria%5Bwght%5D.ttf")
WEIGHT = 800  # سماكة الخط: من 100 إلى 900

FONTS = [ALEXANDRIA,
         ASSETS / "font.ttf",
         Path("C:/Windows/Fonts/tahomabd.ttf"),
         Path("C:/Windows/Fonts/arialbd.ttf"),
         Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
         Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")]


def _download_alexandria():
    """يحمل خط Alexandria أول مرة ويحفظه في assets."""
    if ALEXANDRIA.exists():
        return
    try:
        with urllib.request.urlopen(ALEXANDRIA_URL, timeout=30) as response:
            raw = response.read()
        ImageFont.truetype(io.BytesIO(raw), 20)  # نتأكد إنه خط سليم قبل الحفظ
        ASSETS.mkdir(parents=True, exist_ok=True)
        ALEXANDRIA.write_bytes(raw)
        logging.warning("تم تحميل خط Alexandria.")
    except Exception as error:
        logging.warning("ما قدرت أحمل خط Alexandria: %s", error)


def _usable(path):
    """بدون raqm لازم الخط فيه أشكال الحروف المتصلة، وإلا تطلع مربعات."""
    if RAQM or path.parent != ASSETS:
        return True
    test = ImageFont.truetype(str(path), 40, layout_engine=ImageFont.Layout.BASIC)
    missing = bytes(test.getmask("\uffff"))
    ok = all(bytes(test.getmask(c)) != missing for c in "\ufee3\ufea4\ufee4\ufeaa")
    if not ok:
        logging.warning("الخط %s ما يدعم العربي هنا، استخدمت خط غيره.", path.name)
    return ok


@lru_cache(maxsize=1)
def font_path():
    _download_alexandria()
    for path in FONTS:
        if path.exists() and _usable(path):
            return str(path)
    raise RuntimeError("ما لقيت خط عربي. حط ملف خط باسم assets/font.ttf")


@lru_cache(maxsize=None)
def font(size):
    layout = ImageFont.Layout.RAQM if RAQM else ImageFont.Layout.BASIC
    loaded = ImageFont.truetype(font_path(), size, layout_engine=layout)
    try:
        loaded.set_variation_by_axes([WEIGHT])
    except OSError:  # خط عادي مو متغير السماكة
        pass
    return loaded


def clean(text):
    """يشيل الإيموجي والرموز اللي الخط ما يرسمها."""
    kept = "".join(c for c in unicodedata.normalize("NFKC", str(text))
                   if unicodedata.category(c)[0] in "LNPZM" and ord(c) < 0x3000)
    return kept.strip() or "لاعب"


def _shape(text):
    if RAQM:
        return text, {"direction": "rtl"}
    import arabic_reshaper
    from bidi.algorithm import get_display
    shaped = arabic_reshaper.reshape(text).translate(_isolated_fixes())
    return get_display(shaped, base_dir="R"), {}


@lru_cache(maxsize=1)
def _isolated_fixes():
    """بعض الخطوط (مثل Alexandria) ما فيها أشكال الحروف المنفصلة،
    فنرجعها للحرف العادي لأنه يرسم بنفس الشكل."""
    test = ImageFont.truetype(font_path(), 40, layout_engine=ImageFont.Layout.BASIC)
    missing = bytes(test.getmask("\uffff"))
    fixes = {}
    for code in range(0xFE70, 0xFEFD):
        parts = unicodedata.decomposition(chr(code)).split()
        if len(parts) == 2 and parts[0] == "<isolated>" and bytes(test.getmask(chr(code))) == missing:
            fixes[code] = int(parts[1], 16)
    return fixes


def text(draw, xy, value, size=32, fill=WHITE, max_width=None):
    shaped, kw = _shape(str(value))
    while max_width and size > 12 and draw.textlength(shaped, font=font(size), **kw) > max_width:
        size -= 2
    draw.text(xy, shaped, font=font(size), fill=fill, anchor="mm", **kw)


def shadow_text(img, xy, value, size, fill=WHITE, max_width=None):
    """نص تحته ظل ناعم."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    offset = max(3, size // 14)
    text(ImageDraw.Draw(layer), (xy[0], xy[1] + offset), value, size, (0, 0, 0, 170), max_width)
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(max(2, size // 20))))
    text(ImageDraw.Draw(img), xy, value, size, fill, max_width)


def to_png(img):
    buf = io.BytesIO()
    img.save(buf, "PNG")
    buf.seek(0)
    return buf


def _background(width, height, key):
    """تدرج لوني هادي مع إضاءة خفيفة من فوق."""
    top, bottom, accent, _ = THEMES[key]
    column = Image.new("RGB", (1, height))
    for y in range(height):
        t = (y / max(1, height - 1)) ** 0.8
        column.putpixel((0, y), tuple(int(a * .9 + (b - a * .9) * t) for a, b in zip(top, bottom)))
    img = column.resize((width, height)).convert("RGBA")
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((width * .22, -height * .42, width * .78, height * .38),
                                 fill=accent + (80,))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(width // 11)))
    return img


def _round_corners(img, radius=38):
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, img.width - 1, img.height - 1), radius, fill=255)
    img.putalpha(mask)
    accent_line = ImageDraw.Draw(img)
    accent_line.rounded_rectangle((1, 1, img.width - 2, img.height - 2), radius,
                                  outline=(255, 255, 255, 30), width=2)
    return img


def _icon(key, size, badge=True):
    """أيقونة كل لعبة، مرسومة بحجم كبير ثم تصغر عشان تطلع ناعمة."""
    accent = THEMES[key][2]
    img = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if badge:
        d.ellipse((6, 6, 394, 394), fill=(0, 0, 0, 80), outline=accent, width=12)
    w, a, dark = WHITE, WHITE, (20, 20, 28)
    if key == "roulette":
        for i in range(8):
            d.pieslice((75, 75, 325, 325), i * 45, i * 45 + 45, fill=w if i % 2 else (255, 255, 255, 80))
        d.ellipse((165, 165, 235, 235), fill=dark)
    elif key == "xo":
        d.line((80, 130, 180, 270), fill=w, width=32)
        d.line((180, 130, 80, 270), fill=w, width=32)
        d.ellipse((215, 135, 345, 265), outline=a, width=32)
    elif key == "mafia":
        d.rounded_rectangle((135, 90, 265, 230), 40, fill=w)
        d.rectangle((135, 185, 265, 205), fill=dark)
        d.ellipse((70, 205, 330, 265), fill=w)
        d.polygon([(165, 275), (200, 300), (235, 275), (235, 335), (200, 305), (165, 335)], fill=a)
    elif key == "chairs":
        d.rounded_rectangle((130, 80, 170, 330), 15, fill=w)
        d.rounded_rectangle((130, 200, 290, 240), 15, fill=a)
        d.rounded_rectangle((250, 220, 290, 330), 15, fill=w)
    elif key == "dice":
        d.rounded_rectangle((95, 95, 305, 305), 42, fill=w)
        for x, y in ((145, 145), (255, 145), (200, 200), (145, 255), (255, 255)):
            d.ellipse((x - 22, y - 22, x + 22, y + 22), fill=dark)
    elif key == "flags":
        d.rounded_rectangle((105, 75, 128, 330), 10, fill=w)
        d.polygon([(128, 90), (320, 110), (270, 160), (320, 215), (128, 200)], fill=a)
    elif key == "mine":
        for i in range(8):
            ang = math.radians(i * 45)
            d.line((200, 210, 200 + 130 * math.cos(ang), 210 + 130 * math.sin(ang)), fill=w, width=24)
        d.ellipse((115, 125, 285, 295), fill=w)
        d.ellipse((150, 160, 195, 205), fill=dark)
    elif key == "connect4":
        for r in range(3):
            for c in range(3):
                x, y = 125 + c * 75, 125 + r * 75
                d.ellipse((x - 30, y - 30, x + 30, y + 30), fill=w if r + c == 2 else (255, 255, 255, 90))
    elif key == "spy":
        d.arc((130, 80, 270, 220), 180, 90, fill=w, width=40)
        d.line((200, 200, 200, 255), fill=w, width=40)
        d.ellipse((173, 285, 227, 339), fill=a)
    elif key == "rps":
        for box, color in (((85, 150, 215, 280), w), ((185, 150, 315, 280), a),
                           ((135, 75, 265, 205), (255, 255, 255, 255))):
            d.ellipse(box, fill=color, outline=dark, width=10)
    elif key == "hide":
        d.chord((70, 100, 330, 360), 215, 325, fill=w)
        d.chord((70, 40, 330, 300), 35, 145, fill=w)
        d.ellipse((150, 150, 250, 250), fill=a)
        d.ellipse((178, 178, 222, 222), fill=dark)
    elif key == "win":
        d.arc((90, 100, 190, 220), 90, 270, fill=a, width=22)
        d.arc((210, 100, 310, 220), 270, 90, fill=a, width=22)
        d.chord((130, 20, 270, 250), 0, 180, fill=a)
        d.rectangle((130, 90, 270, 136), fill=a)
        d.rectangle((184, 240, 216, 300), fill=w)
        d.rounded_rectangle((130, 295, 270, 330), 10, fill=w)
    else:
        points = []
        for i in range(10):
            ang, r = math.radians(i * 36 - 90), 135 if i % 2 == 0 else 60
            points.append((200 + r * math.cos(ang), 205 + r * math.sin(ang)))
        d.polygon(points, fill=w)
    return img.resize((size, size), Image.Resampling.LANCZOS)


def _theme_for(title):
    if title.startswith(("الفائز", "فاز", "خمنها")):
        return "win"
    return GAME.get()


def _base(title, height):
    """خلفية لوحات اللعب (اكس او، وصل، النرد، الأعلام)."""
    key = GAME.get()
    img = _background(W, height, key)
    icon = _icon(key, 76)
    img.alpha_composite(icon, (22, 22))
    d = ImageDraw.Draw(img)
    shadow_text(img, (W / 2, 60), title, 40, max_width=W - 230)
    d = ImageDraw.Draw(img)
    return img, d


def card(title, lines=()):
    """الأيقونة فوق، تحتها العنوان، وبعدها الأسطر في لوحة وحدة."""
    key = _theme_for(title)
    _, _, accent, label = THEMES[key]
    width, row = 1200, 68
    subtitle = label if label != title else ""
    top = 350 + (46 if subtitle else 0)
    height = max(520, top + row * len(lines) + 70)
    img = _background(width, height, key)
    offset = 0 if lines else 70

    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = width // 2
    d.rounded_rectangle((cx - 72, 42 + offset, cx + 72, 186 + offset), 44,
                        fill=(255, 255, 255, 24), outline=accent + (150,), width=2)
    if lines:
        d.rounded_rectangle((150, top, width - 150, top + row * len(lines) + 16), 30,
                            fill=(0, 0, 0, 60), outline=(255, 255, 255, 22), width=2)
        for i in range(1, len(lines)):
            y = top + 8 + i * row
            d.line((210, y, width - 210, y), fill=(255, 255, 255, 20), width=2)
    img.alpha_composite(layer)
    img.alpha_composite(_icon(key, 112, badge=False), (cx - 56, 58 + offset))

    d = ImageDraw.Draw(img)
    shadow_text(img, (cx, 262 + offset), title, 92, max_width=width - 160)
    d = ImageDraw.Draw(img)
    if subtitle:
        text(d, (cx, 344 + offset), subtitle, 32, accent)
    if not lines:
        d.rounded_rectangle((cx - 40, 340 + offset, cx + 40, 348 + offset), 4, fill=accent)
    for i, line in enumerate(lines):
        shadow_text(img, (cx, top + 8 + row * i + row // 2), line, 34,
                  max_width=width - 380)
    return to_png(_round_corners(img))


def _wheel(names):
    size = 640
    wheel = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(wheel)
    step = 360 / len(names)
    for i, name in enumerate(names):
        color = PALETTE[i % len(PALETTE)]
        if i == len(names) - 1 and i % len(PALETTE) == 0:
            color = PALETTE[3]
        d.pieslice((0, 0, size - 1, size - 1), i * step, (i + 1) * step,
                   fill=color, outline=WHITE, width=3)
        label = Image.new("RGBA", (200, 44), (0, 0, 0, 0))
        text(ImageDraw.Draw(label), (100, 22), clean(name), 26, max_width=190)
        mid = (i + 0.5) * step
        label = label.rotate(-mid, expand=True, resample=Image.Resampling.BICUBIC)
        cx = size / 2 + 200 * math.cos(math.radians(mid))
        cy = size / 2 + 200 * math.sin(math.radians(mid))
        wheel.alpha_composite(label, (int(cx - label.width / 2), int(cy - label.height / 2)))
    return wheel


def wheel_gif(names, winner):
    """عجلة تلف وتوقف على names[winner]. المؤشر على اليمين (زاوية صفر)."""
    wheel = _wheel(names)
    target = (winner + 0.5) * 360 / len(names)  # دوران عكس الساعة يوصل المختار للمؤشر
    total = 360 * 3 + target
    frames = []
    count = 30
    background = _background(700, 660, "roulette").convert("RGB")
    for n in range(count + 1):
        eased = 1 - (1 - n / count) ** 3
        frame = background.copy()
        turned = wheel.rotate(total * eased, resample=Image.Resampling.BICUBIC)
        frame.paste(turned, (10, 10), turned)
        d = ImageDraw.Draw(frame)
        d.ellipse((4, 4, 656, 656), outline=THEMES["roulette"][2], width=10)
        for k in range(24):
            ang = math.radians(k * 15)
            x, y = 330 + 321 * math.cos(ang), 330 + 321 * math.sin(ang)
            d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=WHITE)
        d.ellipse((285, 285, 375, 375), fill=BG, outline=THEMES["roulette"][2], width=8)
        d.polygon([(620, 330), (690, 300), (690, 360)], fill=WHITE)
        frames.append(frame.convert("P", palette=Image.Palette.ADAPTIVE))
    buf = io.BytesIO()
    # بدون loop عشان تلف مرة واحدة وتوقف
    frames[0].save(buf, "GIF", save_all=True, append_images=frames[1:],
                   duration=[80] * count + [5000])
    buf.seek(0)
    return buf


def xo_board(cells, title):
    img, d = _base(title, 620)
    for i, mark in enumerate(cells):
        x, y = 160 + (i % 3) * 160, 110 + (i // 3) * 160
        d.rounded_rectangle((x + 6, y + 6, x + 154, y + 154), 18, fill=PANEL)
        if mark == "X":
            d.line((x + 40, y + 40, x + 120, y + 120), fill=RED, width=16)
            d.line((x + 120, y + 40, x + 40, y + 120), fill=RED, width=16)
        elif mark == "O":
            d.ellipse((x + 35, y + 35, x + 125, y + 125), outline=YELLOW, width=16)
        else:
            text(d, (x + 80, y + 80), str(i + 1), 40, MUTED)
    return to_png(_round_corners(img))


def connect4_board(grid, title):
    img, d = _base(title, 800)
    d.rounded_rectangle((50, 110, 750, 710), 20, fill=(45, 75, 180))
    for r, row in enumerate(grid):
        for c, v in enumerate(row):
            x, y = 100 + c * 100, 160 + r * 100
            d.ellipse((x - 40, y - 40, x + 40, y + 40), fill=[(18, 20, 52), RED, YELLOW][v])
    for c in range(7):
        text(d, (100 + c * 100, 750), str(c + 1), 34)
    return to_png(_round_corners(img))


def _die(d, x, y, value):
    d.rounded_rectangle((x, y, x + 90, y + 90), 16, fill=WHITE)
    a, b, c = 22, 45, 68
    pips = {1: [(b, b)], 2: [(a, a), (c, c)], 3: [(a, a), (b, b), (c, c)],
            4: [(a, a), (c, a), (a, c), (c, c)],
            5: [(a, a), (c, a), (b, b), (a, c), (c, c)],
            6: [(a, a), (c, a), (a, b), (c, b), (a, c), (c, c)]}
    for px, py in pips[value]:
        d.ellipse((x + px - 9, y + py - 9, x + px + 9, y + py + 9), fill=BG)


def dice_card(title, results):
    """results: قائمة (اسم، رقم)."""
    rows = math.ceil(len(results) / 4)
    img, d = _base(title, 120 + rows * 150)
    for i, (name, value) in enumerate(results):
        x, y = 600 - (i % 4) * 190, 110 + (i // 4) * 150
        _die(d, x + 25, y, value)
        text(d, (x + 70, y + 115), clean(name), 24, max_width=180)
    return to_png(_round_corners(img))


def flag_card(title, flag_path):
    img, d = _base(title, 500)
    with Image.open(flag_path) as flag:
        flag = flag.convert("RGBA")
        flag.thumbnail((560, 340))
        pos = ((W - flag.width) // 2, 120 + (340 - flag.height) // 2)
        d.rectangle((pos[0] - 3, pos[1] - 3, pos[0] + flag.width + 2,
                     pos[1] + flag.height + 2), fill=MUTED)
        img.paste(flag, pos, flag)
    return to_png(_round_corners(img))