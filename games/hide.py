import random

from discord.ext import commands

from core import base, images

PLACES = ["غرفة النوم", "المطبخ", "الحديقة", "السطح", "القبو", "الحمام",
          "الصالة", "الكراج", "الخزانة", "تحت الدرج", "المكتبة", "المخزن"]


async def play(s):
    players = await base.lobby(s, "غميضة")
    if not players:
        return
    seeker = random.choice(players)
    hiders = [p for p in players if p.id != seeker.id]

    view = base.Collector({p.id for p in hiders},
                          reply=lambda uid, v: f"تخبيت في: {PLACES[v]}")
    for i, place in enumerate(PLACES):
        view.button(place, i, row=i // 4)
    buf = images.card("تخبوا!", [f"الباحث: {base.name_of(seeker)}", "عندكم 20 ثانية"])
    spots = await base.ask(s, buf, view, 20)
    hidden = {p.id: p for p in hiders if p.id in spots}  # اللي ما تخبى يطلع
    if not hidden:
        await s.card("انتهت اللعبة", ["محد تخبى"])
        return

    searched = set()
    for attempt in range(6):
        view = base.Collector({seeker.id})
        for i, place in enumerate(PLACES):
            view.button(place, i, row=i // 4, disabled=i in searched)
        buf = images.card("وين تدور؟", [
            base.name_of(seeker), f"المحاولات الباقية {6 - attempt}",
            f"المتخبين {len(hidden)}"])
        picks = await base.ask(s, buf, view, 15, content=seeker.mention)
        place = picks.get(seeker.id)
        if place is None:
            await s.card("راحت المحاولة", ["انتهى الوقت"])
            continue
        searched.add(place)
        found = [uid for uid in hidden if spots[uid] == place]
        names = [base.name_of(hidden.pop(uid)) for uid in found]
        await s.card(PLACES[place], ["انكشف:"] + names if names else ["ما فيه أحد"])
        if not hidden:
            await s.champion(seeker)
            return
    s.win(*hidden.values())
    await s.card("فاز المتخبين", [base.name_of(p) for p in hidden.values()])


class Hide(commands.Cog):
    @commands.command(name="غميضة", aliases=["غميضه", "هايد"])
    @commands.guild_only()
    async def hide(self, ctx):
        await base.start_game(ctx, play)


async def setup(bot):
    await bot.add_cog(Hide())
