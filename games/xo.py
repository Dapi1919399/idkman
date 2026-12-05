import random

import discord
from discord.ext import commands

from core import base, images

LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8),
         (0, 4, 8), (2, 4, 6)]


def winner(cells):
    for a, b, c in LINES:
        if cells[a] and cells[a] == cells[b] == cells[c]:
            return cells[a]
    return None


async def play(s, opponent):
    if not await base.duel(s, opponent, "اكس او"):
        return
    players = [s.host, opponent]
    random.shuffle(players)
    cells = [""] * 9
    for turn in range(9):
        player, mark = players[turn % 2], "XO"[turn % 2]
        view = base.Collector({player.id})
        for i in range(9):
            view.button(cells[i] or str(i + 1), i, row=i // 3, disabled=bool(cells[i]))
        buf = images.xo_board(cells, f"دور {base.name_of(player)} ({mark})")
        picks = await base.ask(s, buf, view, 30, content=player.mention)
        if player.id not in picks:
            await s.card("انتهى الوقت", [f"{base.name_of(player)} خسر"])
            await s.champion(players[(turn + 1) % 2])
            return
        cells[picks[player.id]] = mark
        if winner(cells):
            await s.send(images.xo_board(cells, "انتهت اللعبة"))
            await s.champion(player)
            return
    await s.send(images.xo_board(cells, "تعادل"))


class XO(commands.Cog):
    @commands.command(name="اكس_او", aliases=["اكس", "إكس_أو", "xo"])
    @commands.guild_only()
    async def xo(self, ctx, opponent: discord.Member):
        await base.start_game(ctx, lambda s: play(s, opponent))


async def setup(bot):
    await bot.add_cog(XO())
