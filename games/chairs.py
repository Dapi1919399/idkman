import asyncio
import random

from discord.ext import commands

from core import base, images


async def play(s):
    players = await base.lobby(s, "كراسي")
    if not players:
        return
    while len(players) > 1:
        count = len(players) - 1
        taken = set()
        view = base.Collector(
            {p.id for p in players},
            check=lambda uid, v: "الكرسي مأخوذ، جرب غيره." if v in taken else taken.add(v),
            done=lambda picks, n=count: len(picks) >= n,
            reply=lambda uid, v: "جلست!")
        for i in range(count):
            view.button(f"كرسي {i + 1}", i, base.GREY, disabled=True)
        message = await s.send(images.card("استعدوا", [
            f"الكراسي {count} واللاعبين {len(players)}", "انتظروا الأزرار تصير خضراء"]), view=view)
        await asyncio.sleep(random.uniform(3, 10))
        for item in view.children:
            item.disabled = False
            item.style = base.GREEN
        try:
            await message.edit(view=view)
            picks = await view.wait_picks(10)
        finally:
            await base.close(message, view)
        if not picks:
            await s.card("انتهت اللعبة", ["محد جلس"])
            return
        out = [p for p in players if p.id not in picks]
        players = [p for p in players if p.id in picks]
        await s.card("ما لحق على كرسي", [base.name_of(p) for p in out])
        await asyncio.sleep(3)
    await s.champion(players[0])


class Chairs(commands.Cog):
    @commands.command(name="كراسي")
    @commands.guild_only()
    async def chairs(self, ctx):
        await base.start_game(ctx, play)


async def setup(bot):
    await bot.add_cog(Chairs())
