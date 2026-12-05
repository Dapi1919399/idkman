import asyncio
import random
from collections import Counter

import discord
from discord.ext import commands

from core import base, images

MAFIA, DETECTIVE, DOCTOR, CITIZEN = "مافيا", "محقق", "طبيب", "مواطن"


def make_roles(count):
    mafia = 1 if count <= 8 else 2 if count <= 11 else 3
    roles = [MAFIA] * mafia + [DETECTIVE, DOCTOR]
    roles += [CITIZEN] * (count - len(roles))
    random.shuffle(roles)
    return roles


def top_vote(votes):
    """صاحب أكثر أصوات، أو None إذا تعادل أو ما فيه أصوات."""
    ranked = Counter(votes).most_common(2)
    if not ranked or (len(ranked) == 2 and ranked[0][1] == ranked[1][1]):
        return None
    return ranked[0][0]


def check_winner(alive, roles):
    mafia = sum(roles[uid] == MAFIA for uid in alive)
    if mafia == 0:
        return "المواطنين"
    if mafia >= len(alive) - mafia:
        return "المافيا"
    return None


class Night:
    def __init__(self, players, roles, alive, self_saved):
        self.players, self.roles, self.alive = players, roles, alive
        self.self_saved = self_saved
        self.mafia_votes, self.protect, self.checked = {}, None, False
        self.open = True

    def role_text(self, uid):
        role = self.roles[uid]
        text = f"دورك: {role}"
        if role == MAFIA:
            team = [base.name_of(self.players[u]) for u, r in self.roles.items()
                    if r == MAFIA and u != uid]
            if team:
                text += "\nمعك: " + "، ".join(team)
        return text

    async def show_role(self, interaction, _):
        uid = interaction.user.id
        text = self.role_text(uid) if uid in self.roles else "أنت مو مشارك."
        await interaction.response.send_message(text, ephemeral=True)

    async def act(self, interaction, _):
        uid = interaction.user.id
        role = self.roles.get(uid)
        if not self.open or uid not in self.alive:
            message = "ما تقدر تسوي شي الحين."
        elif role == CITIZEN:
            message = "أنت مواطن، نام وانتظر الصبح."
        else:
            view = discord.ui.View(timeout=40)
            for target in self.alive:
                if role == MAFIA and self.roles[target] == MAFIA:
                    continue
                if role == DETECTIVE and target == uid:
                    continue
                view.add_item(base.Button(self.choose, target, style=base.BLUE,
                                          label=base.name_of(self.players[target])))
            prompt = {MAFIA: "اختر الضحية", DOCTOR: "اختر من تحمي",
                      DETECTIVE: "اختر من تكشف"}[role]
            await interaction.response.send_message(prompt, view=view, ephemeral=True)
            return
        await interaction.response.send_message(message, ephemeral=True)

    async def choose(self, interaction, target):
        uid = interaction.user.id
        role = self.roles[uid]
        name = base.name_of(self.players[target])
        if not self.open:
            message = "انتهى الليل."
        elif role == MAFIA:
            self.mafia_votes[uid] = target
            message = f"صوتك على: {name}"
        elif role == DOCTOR:
            if self.protect is not None:
                message = "سبق واخترت."
            elif target == uid and uid in self.self_saved:
                message = "حميت نفسك من قبل، اختر غيرك."
            else:
                self.protect = target
                if target == uid:
                    self.self_saved.add(uid)
                message = f"حميت: {name}"
        elif self.checked:
            message = "سبق وكشفت."
        else:
            self.checked = True
            is_mafia = self.roles[target] == MAFIA
            message = f"{name} {'من المافيا' if is_mafia else 'مو من المافيا'}"
        await interaction.response.send_message(message, ephemeral=True)


async def play(s):
    joined = await base.lobby(s, "مافيا", minimum=6, maximum=15)
    if not joined:
        return
    players = {p.id: p for p in joined}
    roles = dict(zip(players, make_roles(len(players))))
    alive = list(players)
    self_saved = set()
    day = 1
    while True:
        night = Night(players, roles, alive, self_saved)
        view = discord.ui.View(timeout=None)
        view.add_item(base.Button(night.show_role, None, label="اعرف دوري", style=base.GREY))
        view.add_item(base.Button(night.act, None, label="نفذ دورك", style=base.RED))
        message = await s.send(images.card(f"الليلة {day}", [
            "اضغط اعرف دوري ثم نفذ دورك", "عندكم 30 ثانية"]), view=view)
        try:
            await asyncio.sleep(30)
        finally:
            night.open = False
            view.stop()
            await base.close(message, view)

        votes = Counter(night.mafia_votes.values()).most_common()
        victim = None
        if votes:  # لو تعادلت المافيا نختار عشوائي من المتعادلين
            victim = random.choice([t for t, n in votes if n == votes[0][1]])
        if victim is None or victim == night.protect:
            await s.card("طلع الصبح", ["محد مات الليلة"])
        else:
            alive.remove(victim)
            await s.card("طلع الصبح", [f"مات: {base.name_of(players[victim])}"])
        if check_winner(alive, roles):
            break

        names = [base.name_of(players[u]) for u in alive]
        await s.card("وقت النقاش", ["90 ثانية، تناقشوا بالشات", "الأحياء:"] +
                     ["  ،  ".join(names[i:i + 4]) for i in range(0, len(names), 4)])
        await asyncio.sleep(90)

        view = base.Collector(alive)
        for uid in alive:
            view.button(base.name_of(players[uid]), uid, base.BLUE)
        view.button("تخطي", 0, base.GREY)
        picks = await base.ask(s, images.card("التصويت", ["مين تطردون؟ 30 ثانية"]), view, 30)
        out = top_vote(picks.values())
        if not out:
            await s.card("نتيجة التصويت", ["محد انطرد"])
        else:
            alive.remove(out)
            await s.card("انطرد", [base.name_of(players[out]), f"دوره: {roles[out]}"])
        if check_winner(alive, roles):
            break
        day += 1

    result = check_winner(alive, roles)
    winners = [players[u] for u, r in roles.items()
               if (r == MAFIA) == (result == "المافيا")]
    s.win(*winners)
    lines = [f"{base.name_of(players[u])}  :  {r}" for u, r in roles.items()]
    await s.card(f"فاز {result}" if result == "المافيا" else "فاز المواطنين", lines)


class Mafia(commands.Cog):
    @commands.command(name="مافيا")
    @commands.guild_only()
    async def mafia(self, ctx):
        await base.start_game(ctx, play)


async def setup(bot):
    await bot.add_cog(Mafia())
