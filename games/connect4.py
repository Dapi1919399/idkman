import random

import discord
from discord.ext import commands

from core import base, images


def drop(grid, col, value):
    """ينزل القرص ويرجع رقم الصف."""
    for row in range(5, -1, -1):
        if grid[row][col] == 0:
            grid[row][col] = value
            return row
    raise ValueError("العمود ممتلئ")


def is_win(grid, row, col):
    value = grid[row][col]
    for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
        count = 1
        for sign in (1, -1):
            r, c = row + dr * sign, col + dc * sign
            while 0 <= r < 6 and 0 <= c < 7 and grid[r][c] == value:
                count += 1
                r, c = r + dr * sign, c + dc * sign
        if count >= 4:
            return True
    return False


async def play(s, opponent):
    if not await base.duel(s, opponent, "وصل أربعة"):
        return
    players = [s.host, opponent]
    random.shuffle(players)
    grid = [[0] * 7 for _ in range(6)]
    for turn in range(42):
        player = players[turn % 2]
        color = ["الأحمر", "الأصفر"][turn % 2]
        view = base.Collector({player.id})
        for c in range(7):
            view.button(c + 1, c, base.BLUE, row=c // 4, disabled=grid[0][c] != 0)
        buf = images.connect4_board(grid, f"دور {base.name_of(player)} ({color})")
        picks = await base.ask(s, buf, view, 30, content=player.mention)
        if player.id not in picks:
            await s.card("انتهى الوقت", [f"{base.name_of(player)} خسر"])
            await s.champion(players[(turn + 1) % 2])
            return
        col = picks[player.id]
        row = drop(grid, col, turn % 2 + 1)
        if is_win(grid, row, col):
            await s.send(images.connect4_board(grid, "انتهت اللعبة"))
            await s.champion(player)
            return
    await s.send(images.connect4_board(grid, "تعادل"))


class Connect4(commands.Cog):
    @commands.command(name="وصل")
    @commands.guild_only()
    async def connect(self, ctx, opponent: discord.Member):
        await base.start_game(ctx, lambda s: play(s, opponent))


async def setup(bot):
    await bot.add_cog(Connect4())
