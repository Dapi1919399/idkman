import json
import random
from collections import Counter
from pathlib import Path

from discord.ext import commands

from core import base, images

WORDS = json.loads((Path(__file__).resolve().parent.parent / "data" / "words.json")
                   .read_text(encoding="utf-8"))


async def play(s):
    players = await base.lobby(s, "برا السالفة")
    if not players:
        return
    category = random.choice(list(WORDS))
    word = random.choice(WORDS[category])
    spy = random.choice(players)
    ids = {p.id for p in players}

    def secret(uid, value):
        if uid == spy.id:
            return "أنت برا السالفة! حاول تعرف الكلمة بدون ما تنكشف."
        return f"الكلمة: {word}"

    view = base.Collector(ids, reply=secret)
    view.button("اعرف كلمتك", 0, base.BLUE)
    await base.ask(s, images.card("برا السالفة", [f"التصنيف: {category}",
                   "اضغط الزر خلال 20 ثانية"]), view, 20)

    order = random.sample(players, len(players))
    for i, asker in enumerate(order):
        answerer = order[(i + 1) % len(order)]
        view = base.Collector(ids | {s.host.id}, done=lambda picks: bool(picks))
        view.button("التالي", 0, base.GREEN)
        view.button("كلمتي", 1, base.GREY)
        # زر "كلمتي" يرجع نص كرفض عشان ما ينهي الدور
        view.check = lambda uid, v, a=asker: (
            (secret(uid, v) if uid in ids else "أنت مو مشارك.") if v == 1 else
            None if uid in (a.id, s.host.id) else "التالي لصاحب السؤال أو صاحب اللعبة.")
        buf = images.card("وقت الأسئلة", [
            f"{base.name_of(asker)} يسأل {base.name_of(answerer)}",
            "اكتبوا بالشات ثم اضغطوا التالي"])
        await base.ask(s, buf, view, 90, content=f"{asker.mention} ← {answerer.mention}")

    view = base.Collector(ids, check=lambda uid, v: "ما تقدر تصوت على نفسك." if uid == v else None)
    for p in players:
        view.button(base.name_of(p), p.id, base.BLUE)
    votes = await base.ask(s, images.card("مين برا السالفة؟", ["صوتوا خلال 45 ثانية"]), view, 45)
    ranked = Counter(votes.values()).most_common(2)
    caught = (bool(ranked) and ranked[0][0] == spy.id
              and (len(ranked) == 1 or ranked[0][1] > ranked[1][1]))

    if not caught:
        s.win(spy)
        await s.card("فاز اللي برا السالفة", [base.name_of(spy), f"الكلمة كانت: {word}"])
        return

    options = random.sample([w for w in WORDS[category] if w != word], 5) + [word]
    random.shuffle(options)
    view = base.Collector({spy.id})
    for option in options:
        view.button(option, option, base.BLUE)
    buf = images.card("انكشفت!", [base.name_of(spy), "خمن الكلمة خلال 20 ثانية"])
    guess = await base.ask(s, buf, view, 20, content=spy.mention)
    if guess.get(spy.id) == word:
        s.win(spy)
        await s.card("خمنها وفاز", [base.name_of(spy), f"الكلمة: {word}"])
    else:
        others = [p for p in players if p.id != spy.id]
        s.win(*others)
        await s.card("فازت المجموعة", [f"الكلمة: {word}", f"برا السالفة: {base.name_of(spy)}"])


class Spy(commands.Cog):
    @commands.command(name="برا_السالفة", aliases=["برا", "برا_السالفه", "السالفة", "السالفه"])
    @commands.guild_only()
    async def spy(self, ctx):
        await base.start_game(ctx, play)


async def setup(bot):
    await bot.add_cog(Spy())
