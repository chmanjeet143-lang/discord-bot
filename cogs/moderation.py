import asyncio
import datetime
import json
import os
from pathlib import Path
import re
import discord
from discord.ext import commands

DEFAULT_AVATAR = "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=500&auto=format&fit=crop&q=60"
MAX_TIMEOUT = datetime.timedelta(days=28)


def create_embed(guild, title="", description="", color=0x2B2D31):
    thumbnail_url = guild.icon.url if guild and guild.icon else DEFAULT_AVATAR
    embed = discord.Embed(title=title, description=description, color=color)
    embed.set_thumbnail(url=thumbnail_url)
    embed.set_footer(text="Moonlight Heaven • Developed By Zeus")
    return embed


def parse_time(time_str: str):
    match = re.fullmatch(r"(\d+)([smhd])", time_str.strip().lower())
    if not match:
        return None
    amount, unit = int(match.group(1)), match.group(2)
    if amount <= 0:
        return None
    mapping = {
        "s": datetime.timedelta(seconds=amount),
        "m": datetime.timedelta(minutes=amount),
        "h": datetime.timedelta(hours=amount),
        "d": datetime.timedelta(days=amount),
    }
    return mapping[unit]


def is_admin_only(action_name: str = "action"):
    async def predicate(ctx: commands.Context):
        if ctx.guild is None:
            return False
        if ctx.author == ctx.guild.owner:
            return True
        if ctx.author.guild_permissions.administrator:
            return True
        raise commands.CheckFailure(f"ADMIN_ONLY:{action_name}")
    return commands.check(predicate)


class Moderation(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.warnings_file = Path(__file__).with_name("warnings.json")
        self.warnings_store = self._load_warnings()

    def _load_warnings(self):
        if not self.warnings_file.exists():
            return {}
        try:
            with self.warnings_file.open("r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception as e:
            print(f"Error loading warnings: {e}")
            return {}

    def _save_warnings(self):
        tmp_file = self.warnings_file.with_suffix(".json.tmp")
        try:
            with tmp_file.open("w", encoding="utf-8") as f:
                json.dump(self.warnings_store, f, indent=4)
            os.replace(tmp_file, self.warnings_file)
        except Exception as e:
            print(f"Error saving warnings: {e}")

    def _can_moderate(self, ctx, member: discord.Member):
        if member == ctx.author:
            return False, "You cannot moderate yourself."
        if member == ctx.guild.me:
            return False, "I cannot moderate myself."
        if ctx.author != ctx.guild.owner and member.top_role >= ctx.author.top_role:
            return False, "You cannot moderate a member with an equal or higher role than you."
        if member.top_role >= ctx.guild.me.top_role:
            return False, "I cannot moderate a member with an equal or higher role than me."
        return True, None

    @commands.command(
        name="ban",
        help="Bans a member from the server (Administrator only).\nExample: &ban @User Spamming in chat",
    )
    @is_admin_only("ban")
    @commands.bot_has_permissions(ban_members=True)
    async def ban_command(self, ctx, member: discord.Member, *, reason: str = "No reason provided"):
        allowed, err = self._can_moderate(ctx, member)
        if not allowed:
            return await ctx.send(
                embed=create_embed(ctx.guild, title="🛡️ Permission Denied", description=err, color=discord.Color.red())
            )

        await member.ban(reason=f"{reason} (by {ctx.author})")
        embed = create_embed(
            ctx.guild,
            title="🛡️ Member Banned",
            description=f"Successfully banned **{member}** from the server.\n\n📝 **Reason:** {reason}",
            color=discord.Color.red(),
        )
        await ctx.send(embed=embed)

    @commands.command(
        name="unban",
        help="Unbans a user using their User ID (Administrator only).\nExample: &unban 123456789012345678 Appealed",
    )
    @is_admin_only("unban")
    @commands.bot_has_permissions(ban_members=True)
    async def unban_command(self, ctx, user_id: int, *, reason: str = "No reason provided"):
        try:
            ban_entry = await ctx.guild.fetch_ban(discord.Object(id=user_id))
            await ctx.guild.unban(ban_entry.user, reason=f"{reason} (by {ctx.author})")
            embed = create_embed(
                ctx.guild,
                title="🛡️ Member Unbanned",
                description=f"Successfully unbanned **{ban_entry.user}**.\n\n📝 **Reason:** {reason}",
                color=discord.Color.green(),
            )
        except discord.NotFound:
            embed = create_embed(
                ctx.guild,
                title="🛡️ Not Found",
                description="No active ban was found for that User ID.",
                color=discord.Color.red(),
            )
        except discord.Forbidden:
            embed = create_embed(
                ctx.guild,
                title="🛡️ Error",
                description="Missing permissions to unban that user.",
                color=discord.Color.red(),
            )
        await ctx.send(embed=embed)

    @commands.command(
        name="kick",
        help="Kicks a member from the server (Administrator only).\nExample: &kick @User Breaking rules",
    )
    @is_admin_only("kick")
    @commands.bot_has_permissions(kick_members=True)
    async def kick_command(self, ctx, member: discord.Member, *, reason: str = "No reason provided"):
        allowed, err = self._can_moderate(ctx, member)
        if not allowed:
            return await ctx.send(
                embed=create_embed(ctx.guild, title="🛡️ Permission Denied", description=err, color=discord.Color.red())
            )

        await member.kick(reason=f"{reason} (by {ctx.author})")
        embed = create_embed(
            ctx.guild,
            title="🛡️ Member Kicked",
            description=f"Successfully kicked **{member}** from the server.\n\n📝 **Reason:** {reason}",
            color=discord.Color.orange(),
        )
        await ctx.send(embed=embed)

    @commands.command(
        name="mute",
        aliases=["timeout"],
        help="Timeouts a member for a specified duration.\nExample: &mute @User 10m Spamming",
    )
    @commands.has_permissions(moderate_members=True)
    @commands.bot_has_permissions(moderate_members=True)
    async def mute_command(self, ctx, member: discord.Member, duration: str, *, reason: str = "No reason provided"):
        allowed, err = self._can_moderate(ctx, member)
        if not allowed:
            return await ctx.send(
                embed=create_embed(ctx.guild, title="🛡️ Permission Denied", description=err, color=discord.Color.red())
            )

        delta = parse_time(duration)
        if not delta:
            return await ctx.send(
                embed=create_embed(
                    ctx.guild,
                    title="🛡️ Invalid Time Format",
                    description="Use a positive duration like `10s`, `5m`, `2h`, or `1d`.",
                    color=discord.Color.red(),
                )
            )
        if delta > MAX_TIMEOUT:
            return await ctx.send(
                embed=create_embed(
                    ctx.guild,
                    title="🛡️ Duration Too Long",
                    description="Discord timeouts cannot exceed **28 days**.",
                    color=discord.Color.red(),
                )
            )

        await member.timeout(delta, reason=f"{reason} (by {ctx.author})")
        embed = create_embed(
            ctx.guild,
            title="🛡️ Member Muted (Timeout)",
            description=f"Successfully timed out **{member.mention}** for **{duration}**.\n\n📝 **Reason:** {reason}",
            color=discord.Color.gold(),
        )
        await ctx.send(embed=embed)

    @commands.command(
        name="unmute",
        aliases=["untimeout"],
        help="Removes timeout from a member.\nExample: &unmute @User Appeal accepted",
    )
    @commands.has_permissions(moderate_members=True)
    @commands.bot_has_permissions(moderate_members=True)
    async def unmute_command(self, ctx, member: discord.Member, *, reason: str = "No reason provided"):
        allowed, err = self._can_moderate(ctx, member)
        if not allowed:
            return await ctx.send(
                embed=create_embed(ctx.guild, title="🛡️ Permission Denied", description=err, color=discord.Color.red())
            )

        await member.timeout(None, reason=f"{reason} (by {ctx.author})")
        embed = create_embed(
            ctx.guild,
            title="🛡️ Member Unmuted",
            description=f"Successfully removed timeout for **{member.mention}**.\n\n📝 **Reason:** {reason}",
            color=discord.Color.green(),
        )
        await ctx.send(embed=embed)

    @commands.command(
        name="warn",
        help="Issues a warning to a member.\nExample: &warn @User Bad behavior",
    )
    @commands.has_permissions(manage_messages=True)
    async def warn_command(self, ctx, member: discord.Member, *, reason: str = "No reason provided"):
        guild_id = str(ctx.guild.id)
        user_id = str(member.id)
        guild_warns = self.warnings_store.setdefault(guild_id, {})
        user_warns = guild_warns.setdefault(user_id, [])
        user_warns.append(
            {
                "reason": reason,
                "moderator_id": ctx.author.id,
                "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            }
        )
        self._save_warnings()

        embed = create_embed(
            ctx.guild,
            title="⚠️ Member Warned",
            description=f"Successfully warned **{member.mention}**.\n\n📝 **Reason:** {reason}\n📊 **Total Warnings:** {len(user_warns)}",
            color=discord.Color.orange(),
        )
        await ctx.send(embed=embed)

    @commands.command(
        name="warnings",
        help="Views warnings for a specific member or all members in the server.\nExample: &warnings @User",
    )
    @commands.has_permissions(manage_messages=True)
    async def warnings_command(self, ctx, member: discord.Member = None):
        guild_warns = self.warnings_store.get(str(ctx.guild.id), {})

        if member:
            warns = guild_warns.get(str(member.id), [])
            if not warns:
                return await ctx.send(
                    embed=create_embed(
                        ctx.guild,
                        title="⚠️ Warnings Record",
                        description=f"**{member}** has no active warnings.",
                        color=discord.Color.green(),
                    )
                )
            warn_list = "\n".join(
                f"`#{i}` {w['reason'] if isinstance(w, dict) else w}"
                for i, w in enumerate(warns, 1)
            )
            return await ctx.send(
                embed=create_embed(
                    ctx.guild,
                    title=f"⚠️ Warnings for {member}",
                    description=warn_list[:4000],
                    color=discord.Color.orange(),
                )
            )

        if not guild_warns:
            return await ctx.send(
                embed=create_embed(
                    ctx.guild,
                    title="⚠️ Server Warnings",
                    description="No users have been warned in this server yet.",
                    color=discord.Color.green(),
                )
            )

        lines = []
        for user_id, warns in guild_warns.items():
            if warns:
                reasons = ", ".join(f"`{w['reason'] if isinstance(w, dict) else w}`" for w in warns)
                lines.append(f"👤 <@{user_id}> — **{len(warns)} warning(s)**\n└ Reasons: {reasons}")

        description = "\n\n".join(lines) or "No active warnings."
        await ctx.send(
            embed=create_embed(
                ctx.guild,
                title="⚠️ Server Warning Records",
                description=description[:4000],
                color=discord.Color.orange(),
            )
        )

    @commands.command(
        name="unwarn",
        aliases=["clearwarns"],
        help="Clears all warnings for a specific member.\nExample: &unwarn @User",
    )
    @commands.has_permissions(manage_messages=True)
    async def unwarn_command(self, ctx, member: discord.Member):
        guild_warns = self.warnings_store.get(str(ctx.guild.id), {})
        if str(member.id) in guild_warns:
            del guild_warns[str(member.id)]
            self._save_warnings()
            embed = create_embed(
                ctx.guild,
                title="⚠️ Warnings Removed",
                description=f"Cleared all warnings for **{member.mention}**.",
                color=discord.Color.green(),
            )
        else:
            embed = create_embed(
                ctx.guild,
                title="⚠️ No Warnings",
                description=f"**{member.mention}** has no warnings to remove.",
                color=discord.Color.orange(),
            )
        await ctx.send(embed=embed)

    @commands.command(
        name="clear",
        aliases=["purge"],
        help="Deletes a specified number of messages from the channel.\nExample: &clear 20",
    )
    @commands.has_permissions(manage_messages=True)
    @commands.bot_has_permissions(manage_messages=True)
    async def clear_command(self, ctx, amount: int = 5):
        if amount < 1:
            return await ctx.send(
                embed=create_embed(
                    ctx.guild,
                    title="🧹 Invalid Amount",
                    description="Enter a number between `1` and `100`.",
                    color=discord.Color.red(),
                )
            )
        amount = min(amount, 100)
        deleted = await ctx.channel.purge(limit=amount + 1)
        msg = await ctx.send(
            embed=create_embed(
                ctx.guild,
                title="🧹 Messages Cleared",
                description=f"Cleaned up **{max(len(deleted) - 1, 0)}** messages from this channel.",
                color=discord.Color.blue(),
            )
        )
        await asyncio.sleep(3)
        try:
            await msg.delete()
        except discord.HTTPException:
            pass

    @commands.command(
        name="slowmode",
        help="Sets the slowmode delay for the current channel in seconds.\nExample: &slowmode 5",
    )
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_channels=True)
    async def slowmode_command(self, ctx, seconds: int = 0):
        if not 0 <= seconds <= 21600:
            return await ctx.send(
                embed=create_embed(
                    ctx.guild,
                    title="⏳ Invalid Delay",
                    description="Slowmode must be between `0` and `21600` seconds (6 hours).",
                    color=discord.Color.red(),
                )
            )
        await ctx.channel.edit(slowmode_delay=seconds)
        desc = "Slowmode has been disabled for this channel." if seconds == 0 else f"Channel slowmode set to **{seconds} seconds**."
        title = "⏳ Slowmode Disabled" if seconds == 0 else "⏳ Slowmode Updated"
        await ctx.send(
            embed=create_embed(
                ctx.guild,
                title=title,
                description=desc,
                color=discord.Color.green() if seconds == 0 else discord.Color.blue(),
            )
        )

    @commands.command(
        name="lock",
        aliases=["lockdown"],
        help="Locks a text channel to prevent members from sending messages.\nExample: &lock #general",
    )
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def lock_command(self, ctx, channel: discord.TextChannel = None):
        target = channel or ctx.channel
        overwrite = target.overwrites_for(ctx.guild.default_role)
        overwrite.send_messages = False
        await target.set_permissions(ctx.guild.default_role, overwrite=overwrite)
        await ctx.send(embed=create_embed(ctx.guild, title="🔒 Channel Locked", description=f"Locked {target.mention}.", color=discord.Color.red()))

    @commands.command(
        name="unlock",
        help="Unlocks a previously locked text channel.\nExample: &unlock #general",
    )
    @commands.has_permissions(manage_channels=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def unlock_command(self, ctx, channel: discord.TextChannel = None):
        target = channel or ctx.channel
        overwrite = target.overwrites_for(ctx.guild.default_role)
        overwrite.send_messages = None
        await target.set_permissions(ctx.guild.default_role, overwrite=overwrite)
        await ctx.send(embed=create_embed(ctx.guild, title="🔓 Channel Unlocked", description=f"Unlocked {target.mention}.", color=discord.Color.green()))

    async def cog_command_error(self, ctx, error):
        if isinstance(error, commands.CheckFailure) and str(error).startswith("ADMIN_ONLY:"):
            action = str(error).split(":", 1)[1]
            await ctx.send(
                embed=create_embed(
                    ctx.guild,
                    title="🛡️ Administrator Required",
                    description=f"Sirf **Administrator** (ya Server Owner) hi `{action}` kar sakta hai. Staff ya sirf `Ban`/`Kick` permission hone se kaam nahi chalega.",
                    color=discord.Color.red(),
                )
            )
        elif isinstance(error, commands.MissingPermissions):
            await ctx.send(
                embed=create_embed(
                    ctx.guild,
                    title="🛡️ Missing Permissions",
                    description="You don't have permission to use this command.",
                    color=discord.Color.red(),
                )
            )
        elif isinstance(error, commands.BotMissingPermissions):
            await ctx.send(
                embed=create_embed(
                    ctx.guild,
                    title="🛡️ Bot Missing Permissions",
                    description="I'm missing permissions required to run this command.",
                    color=discord.Color.red(),
                )
            )
        elif isinstance(error, (commands.MemberNotFound, commands.BadArgument)):
            await ctx.send(
                embed=create_embed(
                    ctx.guild,
                    title="🛡️ Invalid Arguments",
                    description=f"Check your command syntax. Run `{ctx.prefix}help {ctx.command}`.",
                    color=discord.Color.red(),
                )
            )
        else:
            raise error


async def setup(bot):
    await bot.add_cog(Moderation(bot))
