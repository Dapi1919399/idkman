import asyncio
import random

from discord.ext import commands

from core import base, images


async def play(s):
    players = await base.lobby(s, "لغم")
    if not players:
        return
    random.shuffle(players)
    turn = 0
    while len(players) > 1:
        size = min(25, max(9, len(players) + 3))
        mine = random.randrange(size)
        opened = set()
        await s.card("جولة جديدة", ["فيه لغم واحد مخفي", f"عدد اللاعبين {len(players)}"])
        while True:
            turn %= len(players)
            player = players[turn]
            view = base.Collector({player.id})
            for i in range(size):
                view.button("آمن" if i in opened else i + 1, i,
                            base.GREEN if i in opened else base.GREY,
                            row=i // 5, disabled=i in opened)
            buf = images.card("وين اللغم؟", [f"دور {base.name_of(player)}", "15 ثانية"])
            picks = await base.ask(s, buf, view, 15, content=player.mention)
            pick = picks.get(player.id)
            if pick is None or pick == mine:
                title = "انتهى وقتك" if pick is None else "بووم! انفجر اللغم"
                await s.card(title, [f"طلع {base.name_of(player)}"])
                players.pop(turn)
                break
            opened.add(pick)
            turn += 1
        await asyncio.sleep(2)
    await s.champion(players[0])


class Mine(commands.Cog):
    @commands.command(name="لغم")
    @commands.guild_only()
    async def mine(self, ctx):
        await base.start_game(ctx, play)


async def setup(bot):
    await bot.add_cog(Mine())
