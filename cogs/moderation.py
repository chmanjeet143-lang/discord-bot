import asyncio
import datetime
import json
import os
from pathlib import Path
import re
import discord
from discord.ext import commands

WHITE_COLOR = 0xFFFFFF
MAX_TIMEOUT = datetime.timedelta(days=28)


def simple_embed(description: str) -> discord.Embed:
    embed = discord.Embed(description=description, color=WHITE_COLOR)
    embed.set_footer(text="Love Heaven • Developed By Zeus")
    return embed


def parse_time(time_str: str):
    match = re.fullmatch(r"(\d+)([smhd])", time_str.strip().lower())
    if not match:
        return None
    amount, unit = int(match.group(1)), match.group(2)
    if amount <= 0:
        return None
    return {
        "s": datetime.timedelta(seconds=amount),
        "m": datetime.timedelta(minutes=amount),
        "h": datetime.timedelta(hours=amount),
        "d": datetime.timedelta(days=amount),
    }[unit]


class Moderation(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.warnings_file = Path(__file__).with_name("warnings.json")
        self.warnings = self._load_warnings()

    def _is_antinuke_enabled(self, guild_id: int) -> bool:
        cog = self.bot.get_cog("AntiNuke")
        if not cog:
            return False
        cfg = getattr(cog, "config", {}).get(str(guild_id), {})
        return bool(cfg.get("enabled", False))

    def _load_warnings(self):
        if not self.warnings_file.exists():
            return {}
        try:
            with self.warnings_file.open("r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_warnings(self):
        tmp = self.warnings_file.with_suffix(".tmp")
        try:
            with tmp.open("w", encoding="utf-8") as f:
                json.dump(self.warnings, f, indent=4)
            os.replace(tmp, self.warnings_file)
        except Exception as e:
            print(f"Error saving warnings: {e}")

    def _can_moderate(self, ctx, member: discord.Member):
        if member == ctx.author:
            return False, "You cannot moderate yourself."
        if member == ctx.guild.me:
            return False, "I cannot moderate myself."
        if ctx.author != ctx.guild.owner and member.top_role >= ctx.author.top_role:
            return False, "Target has an equal or higher role than you."
        if member.top_role >= ctx.guild.me.top_role:
            return False, "Target has an equal or higher role than me."
        return True, None

    @commands.command(name="ban", help="Bans a member.")
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def ban(self, ctx, member: discord.Member, *, reason: str = "No reason provided"):
        ok, err = self._can_moderate(ctx, member)
        if not ok:
            return await ctx.send(embed=simple_embed(err))
        self.bot.dispatch("mod_ban", ctx.guild, ctx.author, member)
        result = await member.ban(reason=f"{reason} (by {ctx.author})")
        if result is None and self._is_antinuke_enabled(ctx.guild.id):
            return await ctx.send(embed=simple_embed("Ban blocked by Anti-Nuke."))
        await ctx.send(embed=simple_embed(f"**Banned:** {member}\n**Reason:** {reason}"))

    @commands.command(name="unban", help="Unbans a user by ID.")
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def unban(self, ctx, user_id: int, *, reason: str = "No reason provided"):
        try:
            entry = await ctx.guild.fetch_ban(discord.Object(id=user_id))
            await ctx.guild.unban(entry.user, reason=f"{reason} (by {ctx.author})")
            await ctx.send(embed=simple_embed(f"**Unbanned:** {entry.user}\n**Reason:** {reason}"))
        except discord.NotFound:
            await ctx.send(embed=simple_embed("No active ban found for that User ID."))
        except discord.Forbidden:
            await ctx.send(embed=simple_embed("Missing permissions to unban that user."))

    @commands.command(name="kick", help="Kicks a member.")
    @commands.has_permissions(kick_members=True)
    @commands.bot_has_permissions(kick_members=True)
    async def kick(self, ctx, member: discord.Member, *, reason: str = "No reason provided"):
        ok, err = self._can_moderate(ctx, member)
        if not ok:
            return await ctx.send(embed=simple_embed(err))
        self.bot.dispatch("mod_kick", ctx.guild, ctx.author, member)
        result = await member.kick(reason=f"{reason} (by {ctx.author})")
        if result is None and self._is_antinuke_enabled(ctx.guild.id):
            return await ctx.send(embed=simple_embed("Kick blocked by Anti-Nuke."))
        await ctx.send(embed=simple_embed(f"**Kicked:** {member}\n**Reason:** {reason}"))

    @commands.command(name="mute", aliases=["timeout"], help="Timeouts a member (e.g. &mute @user 10m).")
    @commands.has_permissions(moderate_members=True)
    @commands.bot_has_permissions(moderate_members=True)
    async def mute(self, ctx, member: discord.Member, duration: str, *, reason: str = "No reason provided"):
        ok, err = self._can_moderate(ctx, member)
        if not ok:
            return await ctx.send(embed=simple_embed(err))
        delta = parse_time(duration)
        if not delta or delta > MAX_TIMEOUT:
            return await ctx.send(embed=simple_embed("Use a valid duration like `10s`, `5m`, `2h`, or `1d` (max 28d)."))
        await member.timeout(delta, reason=f"{reason} (by {ctx.author})")
        await ctx.send(embed=simple_embed(f"**Muted:** {member.mention} for `{duration}`\n**Reason:** {reason}"))

    @commands.command(name="unmute", aliases=["untimeout"], help="Removes timeout from a member.")
    @commands.has_permissions(moderate_members=True)
    @commands.bot_has_permissions(moderate_members=True)
    async def unmute(self, ctx, member: discord.Member, *, reason: str = "No reason provided"):
        ok, err = self._can_moderate(ctx, member)
        if not ok:
            return await ctx.send(embed=simple_embed(err))
        await member.timeout(None, reason=f"{reason} (by {ctx.author})")
        await ctx.send(embed=simple_embed(f"**Unmuted:** {member.mention}\n**Reason:** {reason}"))

    @commands.command(name="warn", help="Warns a member.")
    @commands.has_permissions(manage_messages=True)
    async def warn(self, ctx, member: discord.Member, *, reason: str = "No reason provided"):
        warns = self.warnings.setdefault(str(ctx.guild.id), {}).setdefault(str(member.id), [])
        warns.append({
            "reason": reason,
            "moderator_id": ctx.author.id,
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        })
        self._save_warnings()
        await ctx.send(embed=simple_embed(f"**Warned:** {member.mention} (`{len(warns)}` total)\n**Reason:** {reason}"))

    @commands.command(name="warnings", help="Shows warnings for a member or the server.")
    @commands.has_permissions(manage_messages=True)
    async def warnings_cmd(self, ctx, member: discord.Member = None):
        guild_warns = self.warnings.get(str(ctx.guild.id), {})
        if member:
            warns = guild_warns.get(str(member.id), [])
            if not warns:
                return await ctx.send(embed=simple_embed(f"**{member}** has no warnings."))
            text = "\n".join(f"`#{i}` {w['reason'] if isinstance(w, dict) else w}" for i, w in enumerate(warns, 1))
            return await ctx.send(embed=simple_embed(f"**Warnings for {member}:**\n{text[:3900]}"))

        lines = [
            f"<@{uid}> — **{len(w)}** warning(s)"
            for uid, w in guild_warns.items() if w
        ]
        await ctx.send(embed=simple_embed("\n".join(lines)[:3900] if lines else "No active warnings."))

    @commands.command(name="unwarn", aliases=["clearwarns"], help="Clears all warnings for a member.")
    @commands.has_permissions(manage_messages=True)
    async def unwarn(self, ctx, member: discord.Member):
        guild_warns = self.warnings.get(str(ctx.guild.id), {})
        if guild_warns.pop(str(member.id), None) is None:
            return await ctx.send(embed=simple_embed(f"**{member.mention}** has no warnings."))
        self._save_warnings()
        await ctx.send(embed=simple_embed(f"Cleared all warnings for {member.mention}."))

    @commands.command(name="clear", aliases=["purge"], help="Deletes messages (1-100).")
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True)
    async def clear(self, ctx, amount: int = 5):
        if amount < 1:
            return await ctx.send(embed=simple_embed("Enter a number between `1` and `100`."))
        deleted = await ctx.channel.purge(limit=min(amount, 100) + 1)
        msg = await ctx.send(embed=simple_embed(f"Deleted **{max(len(deleted) - 1, 0)}** messages."))
        await asyncio.sleep(3)
        try:
            await msg.delete()
        except discord.HTTPException:
            pass

    @commands.command(name="slowmode", help="Sets channel slowmode in seconds (0-21600).")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def slowmode(self, ctx, seconds: int = 0):
        if not 0 <= seconds <= 21600:
            return await ctx.send(embed=simple_embed("Slowmode must be between `0` and `21600` seconds."))
        await ctx.channel.edit(slowmode_delay=seconds)
        text = "Slowmode disabled." if seconds == 0 else f"Slowmode set to **{seconds}s**."
        await ctx.send(embed=simple_embed(text))

    @commands.command(name="lock", aliases=["lockdown"], help="Locks a channel.")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def lock(self, ctx, channel: discord.TextChannel = None):
        target = channel or ctx.channel
        overwrite = target.overwrites_for(ctx.guild.default_role)
        overwrite.send_messages = False
        await target.set_permissions(ctx.guild.default_role, overwrite=overwrite)
        await ctx.send(embed=simple_embed(f"Locked {target.mention}."))

    @commands.command(name="unlock", help="Unlocks a channel.")
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def unlock(self, ctx, channel: discord.TextChannel = None):
        target = channel or ctx.channel
        overwrite = target.overwrites_for(ctx.guild.default_role)
        overwrite.send_messages = None
        await target.set_permissions(ctx.guild.default_role, overwrite=overwrite)
        await ctx.send(embed=simple_embed(f"Unlocked {target.mention}."))

    async def cog_command_error(self, ctx, error):
        if isinstance(error, commands.MissingPermissions):
            return await ctx.send(embed=simple_embed("You don't have permission to use this command."))
        if isinstance(error, commands.BotMissingPermissions):
            return await ctx.send(embed=simple_embed("I'm missing permissions for this command."))
        if isinstance(error, (commands.MemberNotFound, commands.BadArgument)):
            return await ctx.send(embed=simple_embed(f"Invalid arguments. Use `{ctx.prefix}help {ctx.command}`."))
        raise error


async def setup(bot):
    await bot.add_cog(Moderation(bot))
