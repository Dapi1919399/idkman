import asyncio
import random

from discord.ext import commands

from core import base, images


async def roll_round(s, players):
    rolls = {}

    def reply(uid, value):
        rolls[uid] = random.randint(1, 6)
        return f"طلع لك: {rolls[uid]}"

    view = base.Collector({p.id for p in players}, reply=reply)
    view.button("ارمِ النرد", 0, base.BLUE)
    buf = images.card("ارمُوا النرد", [base.name_of(p) for p in players] + ["20 ثانية"])
    await base.ask(s, buf, view, 20)
    return rolls


async def play(s):
    players = await base.lobby(s, "نرد")
    if not players:
        return
    while len(players) > 1:
        rolls = await roll_round(s, players)
        players = [p for p in players if p.id in rolls]  # اللي ما رمى يطلع
        if not players:
            await s.card("انتهت اللعبة", ["محد رمى"])
            return
        await s.send(images.dice_card("النتائج", [(p.display_name, rolls[p.id]) for p in players]))
        if len(players) == 1:
            break
        lowest = [p for p in players if rolls[p.id] == min(rolls[x.id] for x in players)]
        while len(lowest) > 1:  # تعادل على الأقل: يعيدون بينهم
            await s.card("تعادل على أقل رقم", ["المتعادلين يرمون مرة ثانية"])
            again = await roll_round(s, lowest)
            missed = [p for p in lowest if p.id not in again]
            if missed:
                players = [p for p in players if p not in missed]
                lowest = []
                break
            await s.send(images.dice_card("الإعادة", [(p.display_name, again[p.id]) for p in lowest]))
            low = min(again.values())
            lowest = [p for p in lowest if again[p.id] == low]
        if lowest:
            players.remove(lowest[0])
            await s.card("طلع من اللعبة", [base.name_of(lowest[0])])
        await asyncio.sleep(3)
    if players:
        await s.champion(players[0])


class Dice(commands.Cog):
    @commands.command(name="نرد")
    @commands.guild_only()
    async def dice(self, ctx):
        await base.start_game(ctx, play)


async def setup(bot):
    await bot.add_cog(Dice())
