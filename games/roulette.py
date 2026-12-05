import asyncio
import random

from discord.ext import commands

from core import base, images


async def play(s):
    players = await base.lobby(s, "روليت")
    if not players:
        return
    while len(players) > 1:
        index = random.randrange(len(players))
        chosen = players[index]
        gif = await asyncio.to_thread(images.wheel_gif, [p.display_name for p in players], index)
        await s.send(gif, filename="wheel.gif")
        await asyncio.sleep(4)
        if len(players) == 2:
            # بين لاعبين: المختار من العجلة هو الفائز
            players = [chosen]
            break
        view = base.Collector({chosen.id})
        others = [p for p in players if p.id != chosen.id]
        for p in others:
            view.button(base.name_of(p), p.id, base.BLUE)
        view.button("انسحاب", chosen.id, base.RED)
        buf = images.card("اختر من تطرد", [base.name_of(chosen), "عندك 20 ثانية"])
        picks = await base.ask(s, buf, view, 20, content=chosen.mention)
        out_id = picks.get(chosen.id, chosen.id)
        out = next(p for p in players if p.id == out_id)
        players.remove(out)
        await s.card("طلع من اللعبة", [base.name_of(out)])
        await asyncio.sleep(2)
    await s.champion(players[0])


class Roulette(commands.Cog):
    @commands.command(name="روليت")
    @commands.guild_only()
    async def roulette(self, ctx):
        await base.start_game(ctx, play)


async def setup(bot):
    await bot.add_cog(Roulette())
