"""خمن الدولة: صورة شارع من Mapillary، وأقرب تخمين للمكان ياخذ 10 نقاط."""
import asyncio
import io
import json
import logging
import math
import os
import random
import re
from pathlib import Path

import aiohttp
import discord
from discord.ext import commands
from PIL import Image, ImageDraw, ImageOps

from core import base, images

ROUNDS, SECONDS, POINTS = 10, 30, 10
TRIES = 25
API = "https://graph.mapillary.com/images"
# خريطة العالم من Natural Earth (ملكية عامة)، تتحمل مرة وحدة
MAP_URL = ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
           "v5.1.2/geojson/ne_50m_admin_0_countries.geojson")
MAP_FILE = Path(__file__).resolve().parent.parent / "assets" / "world.geojson"

# رمز الدولة|خط العرض,خط الطول (مدن نبحث حولها عن صور)
SPOT_DATA = """SA|24.71,46.68;21.54,39.17;18.22,42.50
AE|25.20,55.27;24.45,54.38
KW|29.38,47.99
QA|25.29,51.53
BH|26.23,50.58
OM|23.59,58.41
IQ|33.31,44.37
JO|31.95,35.93;29.53,35.00
LB|33.89,35.50
PS|31.90,35.20
EG|30.04,31.24;31.20,29.92
MA|33.57,-7.59;31.63,-8.00
TN|36.81,10.17
DZ|36.75,3.06
TR|41.01,28.98;39.93,32.86
CY|35.17,33.36;34.68,33.04
JP|35.68,139.76;34.69,135.50;43.06,141.35
KR|37.57,126.98
CN|31.23,121.47;39.90,116.40
TW|25.03,121.57
TH|13.75,100.50;18.79,98.98
ID|-6.20,106.82;-8.65,115.22
MY|3.14,101.69
SG|1.30,103.85
PH|14.60,120.98
VN|21.03,105.85;10.82,106.63
KH|11.56,104.92
IN|28.61,77.21;12.97,77.59
PK|33.68,73.05;24.86,67.00
BD|23.81,90.41
LK|6.93,79.85
NP|27.72,85.32
KZ|43.24,76.89
GE|41.72,44.79
AZ|40.41,49.87
RU|55.75,37.62;59.93,30.34
UA|50.45,30.52
GB|51.51,-0.13;53.48,-2.24
IE|53.35,-6.26
FR|48.86,2.35;45.76,4.84
DE|52.52,13.40;48.14,11.58
IT|41.90,12.50;45.46,9.19
ES|40.42,-3.70;37.39,-5.98
PT|38.72,-9.14;41.15,-8.61
NL|52.37,4.90
BE|50.85,4.35
CH|47.37,8.54
AT|48.21,16.37
DK|55.68,12.57
NO|59.91,10.75
SE|59.33,18.07
FI|60.17,24.94
IS|64.15,-21.94
PL|52.23,21.01;50.06,19.94
CZ|50.08,14.44
HU|47.50,19.04
RO|44.43,26.10
BG|42.70,23.32
RS|44.79,20.45
HR|45.81,15.98
GR|37.98,23.73;40.64,22.94
US|40.71,-74.00;34.05,-118.24;41.88,-87.63
CA|43.65,-79.38;45.50,-73.57
MX|19.43,-99.13
GT|14.63,-90.51
CR|9.93,-84.08
CU|23.11,-82.37
BR|-23.55,-46.63;-22.91,-43.17
AR|-34.60,-58.38
CL|-33.45,-70.67
PE|-12.05,-77.04
CO|4.71,-74.07;6.24,-75.58
EC|-0.18,-78.47
UY|-34.90,-56.16
AU|-33.87,151.21;-37.81,144.96
NZ|-36.85,174.76;-41.29,174.78
ZA|-33.92,18.42;-26.20,28.05
KE|-1.29,36.82
TZ|-6.79,39.21
NG|6.52,3.38
GH|5.60,-0.19
SN|14.72,-17.47
ET|9.03,38.74"""
SPOTS = {line.split("|")[0]: [tuple(map(float, p.split(",")))
                              for p in line.split("|")[1].split(";")]
         for line in SPOT_DATA.split("\n")}

# أسماء مختصرة يكتبها اللاعبين، وأول اسم هو اللي يظهر في النتيجة
SHORT = {
    "SA": ["السعودية"], "AE": ["الإمارات"], "US": ["أمريكا", "الولايات المتحدة"],
    "GB": ["بريطانيا", "المملكة المتحدة", "انجلترا"], "KR": ["كوريا الجنوبية", "كوريا"],
    "CN": ["الصين"], "OM": ["عمان", "سلطنة عمان"], "PS": ["فلسطين"], "EG": ["مصر"],
    "RU": ["روسيا"], "CZ": ["التشيك"], "ZA": ["جنوب أفريقيا"], "TW": ["تايوان"],
    "IE": ["أيرلندا"], "PH": ["الفلبين"], "SY": ["سوريا"], "LY": ["ليبيا"],
}


class BadToken(Exception):
    pass


def normalize(value):
    """يوحد الكتابة: الهمزات والتاء المربوطة وأل التعريف والمسافات."""
    value = re.sub(r"[ً-ْـ]", "", value.strip())
    value = value.translate(str.maketrans("أإآةى", "اااهي"))
    words = [w[2:] if w.startswith("ال") and len(w) > 3 else w for w in value.split()]
    return "".join(words)


class World:
    """حدود الدول وأسماؤها ومراكزها من ملف الخريطة."""

    def __init__(self, data):
        self.polygons, self.names, self.centers, self.lookup = [], {}, {}, {}
        for feature in data["features"]:
            props, geometry = feature["properties"], feature["geometry"]
            parts = (geometry["coordinates"] if geometry["type"] == "MultiPolygon"
                     else [geometry["coordinates"]])
            self.polygons += [part[0] for part in parts]
            code = props.get("ISO_A2_EH") or props.get("ISO_A2")
            arabic = props.get("NAME_AR")
            if not code or code == "-99" or not arabic or code in self.centers:
                continue
            self.centers[code] = (props["LABEL_Y"], props["LABEL_X"])
            self.names[code] = SHORT.get(code, [arabic])[0]
            for name in SHORT.get(code, []) + [arabic]:
                self.lookup[normalize(name)] = code

    def find(self, message):
        return self.lookup.get(normalize(message))


async def load_world(http):
    if not MAP_FILE.exists():
        async with http.get(MAP_URL, timeout=aiohttp.ClientTimeout(total=90)) as response:
            response.raise_for_status()
            raw = await response.read()
        json.loads(raw)  # ما نحفظ ملف ناقص
        MAP_FILE.parent.mkdir(parents=True, exist_ok=True)
        MAP_FILE.write_bytes(raw)
    return World(json.loads(MAP_FILE.read_text(encoding="utf-8")))


def distance(a, b):
    """المسافة بالكيلومتر بين نقطتين (خط العرض، خط الطول)."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 6371 * 2 * math.asin(math.sqrt(h))


def score_round(world, answer, spot, guesses):
    """guesses: {لاعب: رمز}. يرجع المسافات ومجموعة أصحاب أقرب تخمين."""
    km = {uid: 0 if code == answer else distance(world.centers[code], spot)
          for uid, code in guesses.items()}
    if not km:
        return km, set()
    best = min(km.values())
    return km, {uid for uid, value in km.items() if value - best < 1}


async def random_photo(http, token, lat, lon):
    lat += random.uniform(-0.03, 0.03)
    lon += random.uniform(-0.03, 0.03)
    params = {"fields": "id,thumb_1024_url", "limit": "50", "is_pano": "false",
              "bbox": f"{lon - 0.005:.5f},{lat - 0.005:.5f},{lon + 0.005:.5f},{lat + 0.005:.5f}"}
    # التوكن في الترويسة عشان ما يطلع في رسائل الأخطاء
    async with http.get(API, params=params,
                        headers={"Authorization": f"OAuth {token}"}) as response:
        if response.status in (401, 403):
            raise BadToken
        response.raise_for_status()
        found = (await response.json()).get("data", [])
    urls = [item["thumb_1024_url"] for item in found if item.get("thumb_1024_url")]
    if not urls:
        return None
    async with http.get(random.choice(urls)) as response:
        response.raise_for_status()
        return await response.read()


async def next_photo(http, token, world, used):
    """يرجع (رمز الدولة، مكان البحث، الصورة)."""
    for _ in range(TRIES):
        choices = [c for c in SPOTS if c in world.centers]
        code = random.choice([c for c in choices if c not in used] or choices)
        spot = random.choice(SPOTS[code])
        try:
            raw = await random_photo(http, token, *spot)
        except BadToken:
            raise
        except Exception as error:
            logging.warning("ما تحملت صورة (%s): %s", code, type(error).__name__)
            continue
        if raw:
            used.add(code)
            return code, spot, raw
    return None


def photo_card(title, raw):
    with Image.open(io.BytesIO(raw)) as photo:
        photo = photo.convert("RGB")
        photo.thumbnail((740, 560))
    img, _ = images._base(title, photo.height + 150)
    img.paste(photo, ((img.width - photo.width) // 2, 120))
    return images.to_png(images._round_corners(img))


def avatar_circle(raw, name, size, ring):
    try:
        face = ImageOps.fit(Image.open(io.BytesIO(raw)).convert("RGBA"), (size * 4, size * 4))
    except Exception:  # ما قدرنا نجيب الصورة: نحط أول حرف
        face = Image.new("RGBA", (size * 4, size * 4), (70, 90, 140, 255))
        images.text(ImageDraw.Draw(face), (size * 2, size * 2), name[:1], size * 2)
    mask = Image.new("L", face.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
    face.putalpha(mask)
    ImageDraw.Draw(face).ellipse((4, 4, size * 4 - 5, size * 4 - 5), outline=ring, width=14)
    return face.resize((size, size), Image.Resampling.LANCZOS)


def result_card(world, number, answer, spot, rows):
    """rows: قوائم فيها name, avatar, code, km, gained, total (مرتبة بالمجموع)."""
    width, map_w, map_h = 1200, 1120, 520
    height = 110 + map_h + 25 + 82 * len(rows) + 20
    accent = images.THEMES["flags"][2]
    gold, miss, white = (255, 214, 90), (255, 130, 120), images.WHITE
    green = (60, 220, 135)
    img = images._background(width, height, "flags")
    d = ImageDraw.Draw(img)
    images.shadow_text(img, (width - 300, 58), f"الجواب : {world.names[answer]}", 46, max_width=500)
    d = ImageDraw.Draw(img)
    images.text(d, (130, 58), f"الجولة {number}/{ROUNDS}", 28, accent)

    def project(point):  # من (عرض، طول) إلى بكسل داخل الخريطة
        lat, lon = point
        return ((lon + 180) / 360 * map_w, (84 - lat) / 142 * map_h)

    # البحر واليابسة بنفس درجات أزرق البطاقة
    scale = 2
    world_map = Image.new("RGBA", (map_w * scale, map_h * scale), (10, 24, 62, 255))
    m = ImageDraw.Draw(world_map)
    for ring in world.polygons:
        points = [tuple(v * scale for v in project((lat, lon))) for lon, lat, *_ in ring]
        m.polygon(points, fill=(48, 86, 160, 255), outline=(135, 180, 255, 255))
    world_map = world_map.resize((map_w, map_h), Image.Resampling.LANCZOS)
    m = ImageDraw.Draw(world_map)

    target = project(spot)
    for row in rows:
        if row["code"]:
            pos = project(world.centers[row["code"]])
            for i in range(0, 30, 2):  # خط متقطع للمكان الصحيح
                m.line([tuple(a + (b - a) * t / 30 for a, b in zip(pos, target))
                        for t in (i, i + 1)], fill=white, width=3)
    stacked = {}
    for row in rows:
        if row["code"]:
            x, y = project(world.centers[row["code"]])
            same = stacked.get(row["code"], 0)  # نفس الدولة: نصفهم جنب بعض
            stacked[row["code"]] = same + 1
            x += same * 30
            face = avatar_circle(row["avatar"], row["name"], 46, gold if row["gained"] else miss)
            world_map.paste(face, (int(x) - 23, int(y) - 23), face)
    x, y = target  # دبوس المكان الصحيح
    m.polygon([(x - 15, y - 28), (x + 15, y - 28), (x, y)], fill=green)
    m.ellipse((x - 19, y - 54, x + 19, y - 16), fill=green)
    m.ellipse((x - 7, y - 42, x + 7, y - 28), fill=white)

    world_map = images._round_corners(world_map, 30)
    img.alpha_composite(world_map, (40, 110))

    top = 110 + map_h + 25
    panel = Image.new("RGBA", img.size, (0, 0, 0, 0))
    p = ImageDraw.Draw(panel)
    for i, row in enumerate(rows):
        y = top + i * 82
        p.rounded_rectangle((40, y, width - 40, y + 70), 22, fill=(255, 255, 255, 26),
                            outline=gold + (170,) if row["gained"] else None, width=2)
    img.alpha_composite(panel)
    d = ImageDraw.Draw(img)
    for i, row in enumerate(rows):
        y = top + i * 82 + 35
        face = avatar_circle(row["avatar"], row["name"], 52, accent)
        img.paste(face, (width - 112, y - 26), face)
        images.text(d, (width - 280, y), row["name"], 30, max_width=300)
        guess = (f"{world.names[row['code']]}  ·  {row['km']:,.0f} كم"
                 if row["code"] else "ما خمّن")
        images.text(d, (width / 2 - 40, y), guess, 28, max_width=420)
        images.text(d, (240, y), f"المجموع {row['total']}", 24, accent, max_width=150)
        d.text((105, y), f"+{row['gained']}", font=images.font(32), anchor="mm",
               fill=gold if row["gained"] else images.MUTED)  # أرقام من اليسار لليمين
    return images.to_png(images._round_corners(img))


async def read_avatar(member):
    try:
        return await member.display_avatar.replace(size=128, format="png").read()
    except Exception:
        return b""


async def collect_guesses(s, bot, world, players, buf):
    """أول دولة صحيحة الاسم يكتبها كل لاعب هي تخمينه."""
    guesses, finished = {}, asyncio.Event()

    async def listen(message):
        uid = message.author.id
        if message.channel.id != s.channel.id or uid not in players or uid in guesses:
            return
        code = world.find(message.content)
        if not code:
            return
        guesses[uid] = code
        if len(guesses) == len(players):
            finished.set()
        try:
            await message.add_reaction("✅")
        except discord.HTTPException:
            pass

    bot.add_listener(listen, "on_message")
    try:
        await s.send(buf, content=f"عندكم {SECONDS} ثانية، اكتبوا اسم الدولة (محاولة وحدة) · Mapillary")
        try:
            await asyncio.wait_for(finished.wait(), SECONDS)
        except asyncio.TimeoutError:
            pass
    finally:
        bot.remove_listener(listen, "on_message")
    return guesses


async def play(s, bot):
    token = os.getenv("MAPILLARY_TOKEN", "").strip()
    if not token:
        await s.card("ناقص إعداد", ["حط MAPILLARY_TOKEN في ملف .env"])
        return
    joined = await base.lobby(s, "خمن الدولة", minimum=2, maximum=10)
    if not joined:
        return
    players = {p.id: p for p in joined}
    totals = dict.fromkeys(players, 0)
    avatars = {uid: await read_avatar(p) for uid, p in players.items()}
    used = set()
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as http:
        try:
            world = await load_world(http)
        except Exception:
            logging.exception("فشل تحميل الخريطة")
            await s.card("ما قدرت أحمل الخريطة", ["تأكد من الإنترنت وجرب مرة ثانية"])
            return
        for number in range(1, ROUNDS + 1):
            try:
                item = await next_photo(http, token, world, used)
            except BadToken:
                await s.card("توكن Mapillary غلط", ["تأكد منه في ملف .env"])
                return
            if item is None:
                await s.card("ما قدرت أحمل الصور", ["جرب مرة ثانية"])
                break
            answer, spot, raw = item
            guesses = await collect_guesses(
                s, bot, world, players, photo_card(f"الجولة {number}: وين هالمكان؟", raw))
            km, winners = score_round(world, answer, spot, guesses)
            for uid in winners:
                totals[uid] += POINTS
            rows = [{"name": base.name_of(players[uid]), "avatar": avatars[uid],
                     "code": guesses.get(uid), "km": km.get(uid),
                     "gained": POINTS if uid in winners else 0, "total": totals[uid]}
                    for uid in sorted(players, key=lambda u: -totals[u])]
            buf = await asyncio.to_thread(result_card, world, number, answer, spot, rows)
            await s.send(buf)
            await asyncio.sleep(6)
    best = max(totals.values())
    if best == 0:
        await s.card("انتهت اللعبة", ["محد أخذ نقاط"])
        return
    champions = [players[uid] for uid, total in totals.items() if total == best]
    s.win(*champions)
    await s.card("الفائز", [base.name_of(c) for c in champions] + [f"المجموع: {best}"])


class Flags(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="خمن_الدولة", aliases=["خمن", "خمن_الدوله"])
    @commands.guild_only()
    async def flags(self, ctx):
        await base.start_game(ctx, lambda s: play(s, self.bot))


async def setup(bot):
    await bot.add_cog(Flags(bot))