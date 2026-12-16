import discord
from discord.ext import commands


class VibeRadar(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.tag = "ᥨℴꪜℯ"

    @commands.Cog.listener()
    async def on_member_update(self, before, after):
        if before.display_name == after.display_name:
            return

        old_has_tag = self.tag in before.display_name
        new_has_tag = self.tag in after.display_name

        if not old_has_tag and new_has_tag:
            try:
                await after.send(f"Thanks for using the {self.tag} tag!")
            except discord.Forbidden:
                pass
        elif old_has_tag and not new_has_tag:
            try:
                await after.send("We noticed you removed the tag.")
            except discord.Forbidden:
                pass

    @commands.command(name="vibecount")
    async def vibecount(self, ctx):
        count = sum(1 for member in ctx.guild.members if self.tag in member.display_name)
        await ctx.send(f"Total members using the {self.tag} tag: {count}")

    @commands.command(name="vibelookup")
    async def vibelookup(self, ctx):
        members_with_tag = [
            member.mention for member in ctx.guild.members if self.tag in member.display_name
        ]
        if members_with_tag:
            await ctx.send(
                f"Members using the {self.tag} tag:\n" + ", ".join(members_with_tag)
            )
        else:
            await ctx.send(f"No members are currently using the {self.tag} tag.")


async def setup(bot):
    await bot.add_cog(VibeRadar(bot))
