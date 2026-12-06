import copy

import discord
from discord.ext import commands


def make_ctx_for(view_ctx, bot, user):
    """نسخة من رسالة الأمر الأصلية بس باسم الشخص الي ضغط الزر"""
    msg = copy.copy(view_ctx.message)
    msg.author = user
    return bot.get_context(msg)


class CmdButton(discord.ui.Button):
    """زر يشغّل لعبة بدون خصم"""
    def __init__(self, label, emoji, cmd, row):
        super().__init__(label=label, emoji=emoji, row=row,
                         style=discord.ButtonStyle.secondary)
        self.cmd = cmd

    async def callback(self, interaction: discord.Interaction):
        view: GamesView = self.view
        await interaction.response.defer()
        command = view.bot.get_command(self.cmd)
        if command is None:
            return await interaction.followup.send("الأمر مو موجود.", ephemeral=True)
        ctx = await make_ctx_for(view.ctx, view.bot, interaction.user)
        await ctx.invoke(command)


class OpponentSelect(discord.ui.UserSelect):
    def __init__(self, bot, ctx, cmd):
        super().__init__(placeholder="اختر خصمك", min_values=1, max_values=1)
        self.bot, self.ctx, self.cmd = bot, ctx, cmd

    async def callback(self, interaction: discord.Interaction):
        opponent = self.values[0]
        if opponent.bot or opponent.id == interaction.user.id:
            return await interaction.response.send_message(
                "اختر لاعب ثاني غيرك وغير البوتات.", ephemeral=True)
        await interaction.response.edit_message(content="✅ تمام، تبدأ اللعبة...", view=None)
        command = self.bot.get_command(self.cmd)
        ctx = await make_ctx_for(self.ctx, self.bot, interaction.user)
        await ctx.invoke(command, opponent)


class VersusButton(discord.ui.Button):
    """زر لعبة ضد خصم: يطلع قائمة اختيار الخصم"""
    def __init__(self, label, emoji, cmd, row):
        super().__init__(label=label, emoji=emoji, row=row,
                         style=discord.ButtonStyle.primary)
        self.cmd = cmd

    async def callback(self, interaction: discord.Interaction):
        view: GamesView = self.view
        picker = discord.ui.View(timeout=60)
        picker.add_item(OpponentSelect(view.bot, view.ctx, self.cmd))
        await interaction.response.send_message(
            f"**{self.label}**: اختر الخصم 👇", view=picker, ephemeral=True)


class GamesView(discord.ui.View):
    def __init__(self, bot, ctx):
        super().__init__(timeout=180)
        self.bot, self.ctx = bot, ctx
        self.message = None

        # (الاسم الظاهر, الإيموجي, اسم الأمر)
        group = [
            ("روليت", "🎡", "روليت"), ("كراسي", "🪑", "كراسي"),
            ("مافيا", "🕵️", "مافيا"), ("نرد", "🎲", "نرد"),
            ("لغم", "💣", "لغم"), ("غميضة", "🙈", "غميضة"),
            ("برا السالفة", "🤫", "برا_السالفة"),
            ("خمن الدولة", "🌍", "خمن_الدولة"),
        ]
        for i, (label, emoji, cmd) in enumerate(group):
            self.add_item(CmdButton(label, emoji, cmd, row=i // 4))  # صفين

        versus = [
            ("اكس او", "❌", "اكس_او"), ("وصل", "🔴", "وصل"),
            ("حجرة", "✊", "حجرة"),
        ]
        for label, emoji, cmd in versus:
            self.add_item(VersusButton(label, emoji, cmd, row=2))

        other = [("نقاطي", "⭐", "نقاطي"), ("توب", "🏆", "توب"),
                 ("ايقاف", "⏹️", "ايقاف")]
        for label, emoji, cmd in other:
            self.add_item(CmdButton(label, emoji, cmd, row=3))

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


class General(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="العاب")
    @commands.guild_only()
    async def games_list(self, ctx):
        embed = discord.Embed(
            title="🎮 قائمة الألعاب",
            description=(
                "اضغط على اللعبة الي تبيها وتبدأ على طول\n\n"
                "👥 **الصفين الأولين:** ألعاب جماعية\n"
                "⚔️ **الأزرق:** ألعاب ضد خصم (تختار خصمك)\n"
                "📊 **الأخير:** نقاطك والمتصدرين وإيقاف اللعبة"
            ),
            color=0x5865F2,
        )
        view = GamesView(self.bot, ctx)
        view.message = await ctx.send(embed=embed, view=view)


async def setup(bot):
    await bot.add_cog(General(bot))