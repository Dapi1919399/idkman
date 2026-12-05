"""الأدوات المشتركة: اللوبي، الأزرار، إدارة الجلسات."""
import asyncio
import io
import logging

import discord

from core import db, images

SESSIONS = {}  # channel_id -> Session
BLUE = discord.ButtonStyle.primary
GREEN = discord.ButtonStyle.success
RED = discord.ButtonStyle.danger
GREY = discord.ButtonStyle.secondary


def name_of(member):
    return images.clean(member.display_name)


class Session:
    def __init__(self, ctx):
        self.channel = ctx.channel
        self.guild = ctx.guild
        self.host = ctx.author
        self.task = None
        name = ctx.command.callback.__module__ if getattr(ctx, "command", None) else ""
        self.game = name.rsplit(".", 1)[-1] if name else "general"
        if self.game not in images.THEMES:
            self.game = "general"

    async def send(self, buf, view=None, content=None, filename="game.png"):
        kwargs = {"file": discord.File(buf, filename=filename)}
        if view is not None:
            kwargs["view"] = view
        if content:
            kwargs["content"] = content
        return await self.channel.send(**kwargs)

    async def card(self, title, lines=(), **kw):
        return await self.send(images.card(title, lines), **kw)

    def win(self, *members):
        for m in members:
            db.add_point(self.guild.id, m.id)

    async def champion(self, member):
        self.win(member)
        await self.card("الفائز", [name_of(member), "أخذ نقطة"], content=member.mention)

    def is_manager(self, member):
        return member.id == self.host.id or member.guild_permissions.manage_messages


async def start_game(ctx, runner):
    """يحجز الروم ويشغل اللعبة كمهمة تقدر توقفها."""
    if ctx.channel.id in SESSIONS:
        await ctx.send("فيه لعبة شغالة بهالروم. انتظر أو اكتب `-ايقاف`")
        return
    session = SESSIONS[ctx.channel.id] = Session(ctx)

    async def wrapper():
        images.GAME.set(session.game)
        try:
            await runner(session)
        except asyncio.CancelledError:
            pass
        except Exception:
            logging.exception("توقفت اللعبة بسبب خطأ")
            try:
                await session.channel.send("صار خطأ وتوقفت اللعبة.")
            except discord.HTTPException:
                pass
        finally:
            if SESSIONS.get(session.channel.id) is session:
                del SESSIONS[session.channel.id]

    session.task = asyncio.create_task(wrapper())


class Button(discord.ui.Button):
    def __init__(self, handler, value, **kw):
        super().__init__(**kw)
        self.handler = handler
        self.value = value

    async def callback(self, interaction):
        await self.handler(interaction, self.value)


class Collector(discord.ui.View):
    """يجمع ضغطة من كل لاعب مسموح له، لين يخلص الوقت أو يكتمل المطلوب.

    allowed: أرقام اللاعبين المسموحين.
    check(uid, value): يرجع نص رفض أو None.
    done(picks): متى ننهي (الافتراضي: لما الكل يختار).
    reply(uid, value): الرد المخفي على اللاعب.
    """

    def __init__(self, allowed, *, check=None, done=None, reply=None):
        super().__init__(timeout=None)  # نحسب الوقت بنفسنا عشان ما يتجدد مع كل ضغطة
        self.allowed = set(allowed)
        self.check = check
        self.done = done or (lambda picks: len(picks) >= len(self.allowed))
        self.reply = reply or (lambda uid, value: "تم تسجيل اختيارك.")
        self.picks = {}
        self.finished = asyncio.Event()

    def button(self, label, value, style=GREY, row=None, disabled=False):
        item = Button(self.press, value, label=str(label)[:80], style=style,
                      row=row, disabled=disabled)
        self.add_item(item)
        return item

    async def press(self, interaction, value):
        uid = interaction.user.id
        error = None
        if self.finished.is_set():
            error = "انتهى الوقت."
        elif uid not in self.allowed:
            error = "مو دورك أو أنت مو مشارك."
        elif uid in self.picks:
            error = "سبق واخترت."
        elif self.check:
            error = self.check(uid, value)
        if error:
            await interaction.response.send_message(error, ephemeral=True)
            return
        self.picks[uid] = value
        if self.done(self.picks):
            self.finished.set()
        await interaction.response.send_message(self.reply(uid, value), ephemeral=True)

    async def wait_picks(self, seconds):
        try:
            await asyncio.wait_for(self.finished.wait(), seconds)
        except asyncio.TimeoutError:
            pass
        self.finished.set()
        self.stop()
        return self.picks


async def close(message, view):
    """يعطل الأزرار، ويتجاهل لو الرسالة انحذفت."""
    for item in view.children:
        item.disabled = True
    try:
        await message.edit(view=view)
    except discord.HTTPException:
        pass


async def ask(session, buf, view, seconds, content=None):
    message = await session.send(buf, view=view, content=content)
    try:
        return await view.wait_picks(seconds)
    finally:
        await close(message, view)


async def lobby(session, title, minimum=3, maximum=20, seconds=60):
    """يرجع قائمة اللاعبين، أو None إذا انلغت اللعبة."""
    players = {session.host.id: session.host}
    view = discord.ui.View(timeout=None)
    finished = asyncio.Event()
    cancelled = False

    def render():
        images.GAME.set(session.game)  # ضغطات الأزرار تشتغل بمهمة ثانية
        names = [name_of(p) for p in players.values()]
        lines = ["أضغط زر الدخول للإنضمام إلى اللعبة"]
        lines += ["  ،  ".join(names[i:i + 4]) for i in range(0, len(names), 4)]
        return images.card(title, lines)

    async def press(interaction, action):
        nonlocal cancelled
        user = interaction.user
        error = None
        if finished.is_set():
            error = "انتهى التسجيل."
        elif action == "join":
            if user.bot or user.id in players:
                error = "أنت مسجل من قبل."
            elif len(players) >= maximum:
                error = "اكتمل العدد."
        elif action == "leave" and user.id not in players:
            error = "أنت مو مسجل."
        elif action in ("start", "cancel") and not session.is_manager(user):
            error = "هذا الزر لصاحب اللعبة أو المشرف."
        elif action == "start" and len(players) < minimum:
            error = f"لازم {minimum} لاعبين على الأقل."
        if error:
            await interaction.response.send_message(error, ephemeral=True)
            return
        if action in ("start", "cancel"):
            cancelled = action == "cancel"
            finished.set()
            await interaction.response.defer()
            return
        if action == "join":
            players[user.id] = user
        else:
            del players[user.id]
        await interaction.response.edit_message(
            attachments=[discord.File(render(), filename="game.png")], view=view)

    for label, action, style in [("دخول", "join", GREEN), ("خروج", "leave", GREY),
                                 ("بدء", "start", BLUE), ("إلغاء", "cancel", RED)]:
        view.add_item(Button(press, action, label=label, style=style))

    message = await session.send(render(), view=view)
    try:
        await asyncio.wait_for(finished.wait(), seconds)
    except asyncio.TimeoutError:
        pass
    finished.set()
    view.stop()
    await close(message, view)
    if cancelled or len(players) < minimum:
        await session.card("انلغت اللعبة", [] if cancelled else ["العدد ما يكفي"])
        return None
    return list(players.values())


async def duel(session, opponent, title):
    """تحدي لاعبين. يرجع True إذا قبل الخصم."""
    if opponent.bot or opponent.id == session.host.id:
        await session.channel.send("اختر خصم حقيقي غيرك.")
        return False
    view = Collector({opponent.id})
    view.button("قبول", True, GREEN)
    view.button("رفض", False, RED)
    buf = images.card(title, [f"{name_of(session.host)} يتحدى {name_of(opponent)}",
                              "عندك 30 ثانية"])
    picks = await ask(session, buf, view, 30, content=opponent.mention)
    if not picks.get(opponent.id):
        await session.card("ما انقبل التحدي")
        return False
    return True