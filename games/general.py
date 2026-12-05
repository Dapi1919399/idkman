from discord.ext import commands

from core import base, db, images


class General(commands.Cog):
    @commands.command(name="العاب", aliases=["ألعاب", "مساعدة"])
    async def games(self, ctx):
        lines = ["-روليت    -مافيا    -كراسي", "-نرد    -لغم    -غميضة",
                 "-برا_السالفة    -خمن_الدولة", "-اكس_او @خصم    -وصل @خصم",
                 "-حجرة @خصم", "-نقاطي    -توب    -ايقاف"]
        await ctx.send("\n".join(f"`{line}`" for line in lines))

    @commands.command(name="نقاطي")
    @commands.guild_only()
    async def my_points(self, ctx):
        total = db.points(ctx.guild.id, ctx.author.id)
        buf = images.card("نقاطي", [base.name_of(ctx.author), f"النقاط: {total}"])
        await base.Session(ctx).send(buf)

    @commands.command(name="توب")
    @commands.guild_only()
    async def top(self, ctx):
        lines = []
        for rank, (uid, pts) in enumerate(db.top(ctx.guild.id), 1):
            member = ctx.guild.get_member(uid)
            if member is None:
                try:
                    member = await ctx.guild.fetch_member(uid)
                except Exception:
                    member = None
            name = base.name_of(member) if member else "عضو سابق"
            lines.append(f"{rank}. {name}  :  {pts}")
        await base.Session(ctx).card("المتصدرين", lines or ["ما فيه نقاط للحين"])

    @commands.command(name="ايقاف", aliases=["إيقاف"])
    @commands.guild_only()
    async def stop(self, ctx):
        session = base.SESSIONS.get(ctx.channel.id)
        if session is None:
            await ctx.send("ما فيه لعبة شغالة.")
        elif not session.is_manager(ctx.author):
            await ctx.send("الإيقاف لصاحب اللعبة أو المشرف.")
        else:
            session.task.cancel()
            await ctx.send("تم إيقاف اللعبة.")


async def setup(bot):
    await bot.add_cog(General())
