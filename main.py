import asyncio
import logging
import os

import discord
from discord.ext import commands
from dotenv import load_dotenv

from core import db

GAMES = ["general", "roulette", "xo", "mafia", "chairs", "dice", "flags",
         "mine", "connect4", "spy", "rps", "hide"]

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="-", intents=intents, help_command=None,
                   allowed_mentions=discord.AllowedMentions(everyone=False, roles=False))


@bot.event
async def on_ready():
    print(f"البوت شغال: {bot.user}")


@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return
    if isinstance(error, (commands.MissingRequiredArgument, commands.BadArgument)):
        await ctx.send("اكتب الأمر مع منشن الخصم، مثال: `-اكس_او @صاحبك`")
        return
    if isinstance(error, commands.NoPrivateMessage):
        await ctx.send("الألعاب تشتغل داخل السيرفر فقط.")
        return
    logging.error("خطأ في أمر", exc_info=error)


async def main():
    load_dotenv()
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise SystemExit("ما لقيت DISCORD_TOKEN. سو ملف .env وحط التوكن فيه.")
    logging.basicConfig(level=logging.INFO)
    db.init()
    async with bot:
        for name in GAMES:
            await bot.load_extension(f"games.{name}")
        await bot.start(token)


if __name__ == "__main__":
    asyncio.run(main())
