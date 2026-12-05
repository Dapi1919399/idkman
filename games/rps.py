import discord
from discord.ext import commands

from core import base, images

CHOICES = ["حجرة", "ورقة", "مقص"]


def beats(a, b):
    return (a, b) in {("حجرة", "مقص"), ("ورقة", "حجرة"), ("مقص", "ورقة")}


async def play(s, opponent):
    if not await base.duel(s, opponent, "حجرة ورقة مقص"):
        return
    a, b = s.host, opponent
    score = {a.id: 0, b.id: 0}
    for _ in range(10):  # حد أعلى عشان التعادل ما يستمر للأبد
        view = base.Collector(score)
        for choice in CHOICES:
            view.button(choice, choice, base.BLUE)
        buf = images.card("اختاروا", [
            f"{base.name_of(a)} {score[a.id]}  -  {score[b.id]} {base.name_of(b)}",
            "عندكم 15 ثانية"])
        picks = await base.ask(s, buf, view, 15)
        if not picks:
            await s.card("انتهت اللعبة", ["محد اختار"])
            return
        x, y = picks.get(a.id), picks.get(b.id)
        if x and (not y or beats(x, y)):
            win = a
        elif y and (not x or beats(y, x)):
            win = b
        else:
            win = None
        if win:
            score[win.id] += 1
        await s.card("تعادل" if win is None else f"الجولة لـ {base.name_of(win)}", [
            f"{base.name_of(a)}: {x or 'ما اختار'}", f"{base.name_of(b)}: {y or 'ما اختار'}"])
        if win and score[win.id] == 2:
            await s.champion(win)
            return
    await s.card("انتهت بالتعادل")


class RPS(commands.Cog):
    @commands.command(name="حجرة", aliases=["حجره"])
    @commands.guild_only()
    async def rps(self, ctx, opponent: discord.Member):
        await base.start_game(ctx, lambda s: play(s, opponent))


async def setup(bot):
    await bot.add_cog(RPS())
