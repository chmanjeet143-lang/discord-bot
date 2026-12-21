import functools
import json
import os
from pathlib import Path
import discord
from discord import app_commands
from discord.ext import commands

ACCENT_COLOR = 0xFFFFFF

# Yahan @douknowluci ki Discord User ID daal do (recommended).
ALLOWED_USER_IDS: set[int] = set()
ALLOWED_USERNAMES: set[str] = {"douknowluci"}

ACTIONS = {
    "ban_members": "Banning Members",
    "kick_members": "Kicking Members",
    "delete_roles": "Deleting Roles",
    "create_roles": "Creating Roles",
    "delete_channels": "Deleting Channels",
    "create_channels": "Creating Channels",
    "add_bots": "Adding Bots",
    "webhooks": "Creating Webhooks",
}

PUNISHMENTS = ("ban", "kick", "clearrole")

DEFAULT_PUNISHMENTS = {
    "ban_members": "clearrole",
    "kick_members": "clearrole",
    "delete_roles": "clearrole",
    "create_roles": "clearrole",
    "delete_channels": "clearrole",
    "create_channels": "clearrole",
    "add_bots": "clearrole",
    "webhooks": "clearrole",
}


class AntiNuke(commands.Cog):
    """Strict Anti-Nuke: blocks even self-bot bans/kicks for non-operators."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.config_file = Path(__file__).with_name("antinuke_config.json")
        self.config: dict = self._load_config()
        self._internal_bypass: set[tuple[int, int]] = set()
        self._orig_guild_ban = discord.Guild.ban
        self._orig_guild_kick = discord.Guild.kick
        self._install_guild_guards()

    def cog_unload(self):
        discord.Guild.ban = self._orig_guild_ban
        discord.Guild.kick = self._orig_guild_kick

    def _install_guild_guards(self):
        cog = self
        orig_ban = self._orig_guild_ban
        orig_kick = self._orig_guild_kick

        @functools.wraps(orig_ban)
        async def guarded_ban(guild: discord.Guild, user: discord.abc.Snowflake, *args, **kwargs):
            key = (guild.id, user.id)
            if key in cog._internal_bypass:
                return await orig_ban(guild, user, *args, **kwargs)

            cfg = cog._guild_cfg(guild.id)
            if cfg.get("enabled", False):
                # Self-bot se kisi bhi member ko ban karna strictly blocked
                return None
            return await orig_ban(guild, user, *args, **kwargs)

        @functools.wraps(orig_kick)
        async def guarded_kick(guild: discord.Guild, user: discord.abc.Snowflake, *args, **kwargs):
            key = (guild.id, user.id)
            if key in cog._internal_bypass:
                return await orig_kick(guild, user, *args, **kwargs)

            cfg = cog._guild_cfg(guild.id)
            if cfg.get("enabled", False):
                # Self-bot se kisi bhi member ko kick karna strictly blocked
                return None
            return await orig_kick(guild, user, *args, **kwargs)

        discord.Guild.ban = guarded_ban
        discord.Guild.kick = guarded_kick

    def _load_config(self) -> dict:
        if not self.config_file.exists():
            return {}
        try:
            with self.config_file.open("r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception as e:
            print(f"[AntiNuke] Config load error: {e}")
            return {}

    def _save_config(self):
        tmp = self.config_file.with_suffix(".tmp")
        try:
            with tmp.open("w", encoding="utf-8") as f:
                json.dump(self.config, f, indent=4)
            os.replace(tmp, self.config_file)
        except Exception as e:
            print(f"[AntiNuke] Config save error: {e}")

    def _guild_cfg(self, guild_id: int) -> dict:
        gid = str(guild_id)
        cfg = self.config.setdefault(gid, {})
        cfg.setdefault("enabled", False)
        cfg.setdefault("whitelist", [])
        pun = cfg.setdefault("punishments", {})
        for action, default_p in DEFAULT_PUNISHMENTS.items():
            if pun.get(action) not in PUNISHMENTS:
                pun[action] = default_p
        return cfg

    def _is_owner_or_self(self, guild: discord.Guild, user_id: int) -> bool:
        bot_id = self.bot.user.id if self.bot.user else 0
        return user_id == bot_id or user_id == guild.owner_id

    def _is_authorized_operator(self, guild: discord.Guild, user: discord.abc.User) -> bool:
        if user.id == guild.owner_id:
            return True
        if ALLOWED_USER_IDS and user.id in ALLOWED_USER_IDS:
            return True
        uname = (getattr(user, "name", "") or "").lower()
        gname = (getattr(user, "global_name", "") or "").lower()
        return uname in ALLOWED_USERNAMES or gname in ALLOWED_USERNAMES

    async def _strip_all_roles(self, guild: discord.Guild, user_id: int, reason: str):
        if self._is_owner_or_self(guild, user_id):
            return
        member = guild.get_member(user_id)
        if not member:
            try:
                member = await guild.fetch_member(user_id)
            except (discord.NotFound, discord.HTTPException):
                return
        bot_member = guild.me
        if not bot_member:
            return
        removable = [
            r for r in member.roles
            if r != guild.default_role and not r.managed and r < bot_member.top_role
        ]
        if removable:
            try:
                await member.remove_roles(*removable, reason=f"Anti-Nuke: {reason}")
            except (discord.Forbidden, discord.HTTPException):
                pass

    async def _find_bot_adder(self, guild: discord.Guild, bot_id: int) -> int | None:
        try:
            async for entry in guild.audit_logs(limit=25, action=discord.AuditLogAction.bot_add):
                if entry.target and entry.target.id == bot_id and entry.user:
                    return entry.user.id
        except (discord.Forbidden, discord.HTTPException):
            pass
        return None

    async def _apply_punishment(self, guild: discord.Guild, actor_id: int, action_key: str, reason: str):
        if self._is_owner_or_self(guild, actor_id):
            return
        cfg = self._guild_cfg(guild.id)
        if not cfg.get("enabled", False):
            return

        punishment = cfg["punishments"].get(action_key, "clearrole")
        target = discord.Object(id=actor_id)
        key = (guild.id, actor_id)

        try:
            if punishment == "ban":
                self._internal_bypass.add(key)
                try:
                    await self._orig_guild_ban(guild, target, reason=f"Anti-Nuke: {reason}")
                finally:
                    self._internal_bypass.discard(key)
            elif punishment == "kick":
                self._internal_bypass.add(key)
                try:
                    await self._orig_guild_kick(guild, target, reason=f"Anti-Nuke: {reason}")
                finally:
                    self._internal_bypass.discard(key)
            else:
                await self._strip_all_roles(guild, actor_id, reason)
        except (discord.Forbidden, discord.HTTPException):
            await self._strip_all_roles(guild, actor_id, f"{reason} (fallback)")

    async def _handle_rogue_actor(self, guild: discord.Guild, actor_id: int, action_key: str, reason: str):
        cfg = self._guild_cfg(guild.id)
        if not cfg.get("enabled", False):
            return
        if actor_id == guild.owner_id:
            return

        bot_id = self.bot.user.id if self.bot.user else 0

        # Agar audit log mein khud apna bot dikh raha hai (jaise ban/kick attempt ke baad),
        # to recent audit log se asli human/bot actor nikaalo
        if actor_id == bot_id:
            real_actor_id = await self._find_recent_actor(guild, action_key)
            if real_actor_id and real_actor_id != bot_id and real_actor_id != guild.owner_id:
                actor_id = real_actor_id
            else:
                return

        member = guild.get_member(actor_id)
        if not member:
            try:
                member = await guild.fetch_member(actor_id)
            except (discord.NotFound, discord.HTTPException):
                member = None

        if member and member.bot and member.id != bot_id:
            key = (guild.id, member.id)
            self._internal_bypass.add(key)
            try:
                await self._orig_guild_kick(guild, member, reason=f"Anti-Nuke: Rogue bot ({reason})")
            except (discord.Forbidden, discord.HTTPException):
                pass
            finally:
                self._internal_bypass.discard(key)

            adder_id = await self._find_bot_adder(guild, member.id)
            if adder_id and not self._is_owner_or_self(guild, adder_id):
                await self._strip_all_roles(guild, adder_id, f"Added rogue bot ({reason})")
            return

        await self._apply_punishment(guild, actor_id, action_key, reason)

    async def _find_recent_actor(self, guild: discord.Guild, action_key: str) -> int | None:
        action_map = {
            "ban_members": discord.AuditLogAction.ban,
            "kick_members": discord.AuditLogAction.kick,
            "create_roles": discord.AuditLogAction.role_create,
            "delete_roles": discord.AuditLogAction.role_delete,
            "create_channels": discord.AuditLogAction.channel_create,
            "delete_channels": discord.AuditLogAction.channel_delete,
            "add_bots": discord.AuditLogAction.bot_add,
            "webhooks": discord.AuditLogAction.webhook_create,
        }
        audit_action = action_map.get(action_key)
        if not audit_action:
            return None
        bot_id = self.bot.user.id if self.bot.user else 0
        try:
            async for entry in guild.audit_logs(limit=10, action=audit_action):
                if entry.user and entry.user.id not in (bot_id, guild.owner_id):
                    return entry.user.id
        except (discord.Forbidden, discord.HTTPException):
            pass
        return None

    # ---------------- Listeners ----------------

    @commands.Cog.listener()
    async def on_mod_ban(self, guild: discord.Guild, moderator: discord.Member, target: discord.abc.User):
        cfg = self._guild_cfg(guild.id)
        if not cfg.get("enabled", False):
            return
        if moderator.id == guild.owner_id:
            return
        await self._strip_all_roles(guild, moderator.id, f"Attempted ban via bot on {target.id}")
        await self._apply_punishment(guild, moderator.id, "ban_members", f"Attempted ban on {target.id}")

    @commands.Cog.listener()
    async def on_mod_kick(self, guild: discord.Guild, moderator: discord.Member, target: discord.abc.User):
        cfg = self._guild_cfg(guild.id)
        if not cfg.get("enabled", False):
            return
        if moderator.id == guild.owner_id:
            return
        await self._strip_all_roles(guild, moderator.id, f"Attempted kick via bot on {target.id}")
        await self._apply_punishment(guild, moderator.id, "kick_members", f"Attempted kick on {target.id}")

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if not member.bot:
            return
        guild = member.guild
        bot_id = self.bot.user.id if self.bot.user else 0
        if member.id == bot_id:
            return
        cfg = self._guild_cfg(guild.id)
        if not cfg.get("enabled", False):
            return

        adder_id = None
        try:
            async for entry in guild.audit_logs(limit=10, action=discord.AuditLogAction.bot_add):
                if entry.target and entry.target.id == member.id and entry.user:
                    adder_id = entry.user.id
                    break
        except (discord.Forbidden, discord.HTTPException):
            return

        if adder_id and adder_id != guild.owner_id:
            await self._handle_rogue_actor(guild, adder_id, "add_bots", "Unauthorized bot added")

    @commands.Cog.listener()
    async def on_member_ban(self, guild: discord.Guild, user: discord.User):
        cfg = self._guild_cfg(guild.id)
        if not cfg.get("enabled", False):
            return
        try:
            async for entry in guild.audit_logs(limit=10, action=discord.AuditLogAction.ban):
                if entry.user and entry.target and entry.target.id == user.id:
                    await self._handle_rogue_actor(guild, entry.user.id, "ban_members", "Member ban")
                    break
        except (discord.Forbidden, discord.HTTPException):
            pass

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        guild = member.guild
        cfg = self._guild_cfg(guild.id)
        if not cfg.get("enabled", False):
            return
        try:
            async for entry in guild.audit_logs(limit=10, action=discord.AuditLogAction.kick):
                if entry.user and entry.target and entry.target.id == member.id:
                    await self._handle_rogue_actor(guild, entry.user.id, "kick_members", "Member kick")
                    break
        except (discord.Forbidden, discord.HTTPException):
            pass

    @commands.Cog.listener()
    async def on_guild_role_create(self, role: discord.Role):
        guild = role.guild
        cfg = self._guild_cfg(guild.id)
        if not cfg.get("enabled", False):
            return
        try:
            async for entry in guild.audit_logs(limit=10, action=discord.AuditLogAction.role_create):
                if entry.user:
                    await self._handle_rogue_actor(guild, entry.user.id, "create_roles", "Role create")
                    break
        except (discord.Forbidden, discord.HTTPException):
            pass

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role: discord.Role):
        guild = role.guild
        cfg = self._guild_cfg(guild.id)
        if not cfg.get("enabled", False):
            return
        try:
            async for entry in guild.audit_logs(limit=10, action=discord.AuditLogAction.role_delete):
                if entry.user:
                    await self._handle_rogue_actor(guild, entry.user.id, "delete_roles", "Role delete")
                    break
        except (discord.Forbidden, discord.HTTPException):
            pass

    @commands.Cog.listener()
    async def on_guild_channel_create(self, channel: discord.abc.GuildChannel):
        guild = channel.guild
        cfg = self._guild_cfg(guild.id)
        if not cfg.get("enabled", False):
            return
        try:
            async for entry in guild.audit_logs(limit=10, action=discord.AuditLogAction.channel_create):
                if entry.user:
                    await self._handle_rogue_actor(guild, entry.user.id, "create_channels", "Channel create")
                    break
        except (discord.Forbidden, discord.HTTPException):
            pass

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel):
        guild = channel.guild
        cfg = self._guild_cfg(guild.id)
        if not cfg.get("enabled", False):
            return
        try:
            async for entry in guild.audit_logs(limit=10, action=discord.AuditLogAction.channel_delete):
                if entry.user:
                    await self._handle_rogue_actor(guild, entry.user.id, "delete_channels", "Channel delete")
                    break
        except (discord.Forbidden, discord.HTTPException):
            pass

    @commands.Cog.listener()
    async def on_webhooks_update(self, channel: discord.abc.GuildChannel):
        guild = channel.guild
        cfg = self._guild_cfg(guild.id)
        if not cfg.get("enabled", False):
            return
        try:
            async for entry in guild.audit_logs(limit=10, action=discord.AuditLogAction.webhook_create):
                if entry.user:
                    await self._handle_rogue_actor(guild, entry.user.id, "webhooks", "Webhook create")
                    break
        except (discord.Forbidden, discord.HTTPException):
            pass

    # ---------------- Operator Checks ----------------

    async def _check_slash_operator(self, interaction: discord.Interaction) -> bool:
        if not interaction.guild or not self._is_authorized_operator(interaction.guild, interaction.user):
            await interaction.response.send_message(
                "Only `@douknowluci` can use this command.",
                ephemeral=True,
            )
            return False
        return True

    async def _check_prefix_operator(self, ctx: commands.Context) -> bool:
        if not ctx.guild or not self._is_authorized_operator(ctx.guild, ctx.author):
            await ctx.send("Only `@douknowluci` can use this command.")
            return False
        return True

    # ---------------- Slash Commands (@douknowluci only) ----------------

    @app_commands.command(name="setpunishment", description="Set punishment for an anti-nuke action.")
    @app_commands.describe(action="An anti nuke action", punishment_type="ban, kick, or clearrole")
    @app_commands.choices(
        action=[app_commands.Choice(name=label, value=key) for key, label in ACTIONS.items()],
        punishment_type=[
            app_commands.Choice(name="ban", value="ban"),
            app_commands.Choice(name="kick", value="kick"),
            app_commands.Choice(name="clearrole", value="clearrole"),
        ],
    )
    async def setpunishment_slash(
        self,
        interaction: discord.Interaction,
        action: app_commands.Choice[str],
        punishment_type: app_commands.Choice[str],
    ):
        if not await self._check_slash_operator(interaction):
            return
        cfg = self._guild_cfg(interaction.guild.id)
        cfg["punishments"][action.value] = punishment_type.value
        self._save_config()

        embed = discord.Embed(
            title="Anti-Nuke Punishment Updated",
            description=f"**Action:** {action.name}\n**Punishment:** `{punishment_type.value}`",
            color=ACCENT_COLOR,
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="antinukestatus", description="View current anti-nuke punishments.")
    async def antinukestatus_slash(self, interaction: discord.Interaction):
        if not await self._check_slash_operator(interaction):
            return
        cfg = self._guild_cfg(interaction.guild.id)
        lines = [
            f"**{label}:** `{cfg['punishments'].get(key, 'clearrole')}`"
            for key, label in ACTIONS.items()
        ]
        embed = discord.Embed(
            title="Anti-Nuke Status",
            description=f"**Enabled:** `{cfg['enabled']}`\n\n" + "\n".join(lines),
            color=ACCENT_COLOR,
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="antinuketoggle", description="Enable or disable anti-nuke.")
    async def antinuketoggle_slash(self, interaction: discord.Interaction, enabled: bool):
        if not await self._check_slash_operator(interaction):
            return
        cfg = self._guild_cfg(interaction.guild.id)
        cfg["enabled"] = enabled
        self._save_config()
        await interaction.response.send_message(
            f"Anti-Nuke is now `{'enabled' if enabled else 'disabled'}`.",
            ephemeral=True,
        )

    @app_commands.command(name="antinukewhitelist", description="Add or remove a user from anti-nuke whitelist.")
    async def antinukewhitelist_slash(self, interaction: discord.Interaction, user: discord.Member, remove: bool = False):
        if not await self._check_slash_operator(interaction):
            return
        cfg = self._guild_cfg(interaction.guild.id)
        wl = set(cfg.get("whitelist", []))
        if remove:
            wl.discard(user.id)
            msg = f"Removed {user.mention} from whitelist."
        else:
            wl.add(user.id)
            msg = f"Added {user.mention} to whitelist."
        cfg["whitelist"] = sorted(wl)
        self._save_config()
        await interaction.response.send_message(msg, ephemeral=True)

    # ---------------- Prefix Commands ----------------

    @commands.command(name="setpunishment", help="Set punishment: ban, kick, or clearrole.")
    async def setpunishment_cmd(self, ctx: commands.Context, action: str, punishment_type: str):
        if not await self._check_prefix_operator(ctx):
            return
        action_key = action.lower().strip()
        pun = punishment_type.lower().strip()
        if action_key not in ACTIONS:
            return await ctx.send(f"Valid actions: {', '.join(f'`{k}`' for k in ACTIONS)}")
        if pun not in PUNISHMENTS:
            return await ctx.send("Valid punishments: `ban`, `kick`, `clearrole`")

        cfg = self._guild_cfg(ctx.guild.id)
        cfg["punishments"][action_key] = pun
        self._save_config()

        embed = discord.Embed(
            title="Anti-Nuke Punishment Updated",
            description=f"**Action:** {ACTIONS[action_key]}\n**Punishment:** `{pun}`",
            color=ACCENT_COLOR,
        )
        await ctx.send(embed=embed)

    @commands.command(name="antinukestatus", help="View current anti-nuke status and punishments.")
    async def antinukestatus_cmd(self, ctx: commands.Context):
        if not await self._check_prefix_operator(ctx):
            return
        cfg = self._guild_cfg(ctx.guild.id)
        lines = [
            f"**{label}:** `{cfg['punishments'].get(key, 'clearrole')}`"
            for key, label in ACTIONS.items()
        ]
        embed = discord.Embed(
            title="Anti-Nuke Status",
            description=f"**Enabled:** `{cfg['enabled']}`\n\n" + "\n".join(lines),
            color=ACCENT_COLOR,
        )
        await ctx.send(embed=embed)

    @commands.command(name="antinuketoggle", help="Turn anti-nuke on or off.")
    async def antinuketoggle_cmd(self, ctx: commands.Context, mode: str):
        if not await self._check_prefix_operator(ctx):
            return
        val = mode.lower().strip()
        if val in ("on", "true", "enable", "enabled"):
            enabled = True
        elif val in ("off", "false", "disable", "disabled"):
            enabled = False
        else:
            return await ctx.send("Use `on` or `off`.")

        cfg = self._guild_cfg(ctx.guild.id)
        cfg["enabled"] = enabled
        self._save_config()
        await ctx.send(f"Anti-Nuke is now `{'enabled' if enabled else 'disabled'}`.")

    @commands.command(name="antinukewhitelist", help="Add or remove a user from anti-nuke whitelist.")
    async def antinukewhitelist_cmd(self, ctx: commands.Context, user: discord.Member, action: str = "add"):
        if not await self._check_prefix_operator(ctx):
            return
        cfg = self._guild_cfg(ctx.guild.id)
        wl = set(cfg.get("whitelist", []))
        if action.lower().strip() in ("remove", "rm", "del", "delete"):
            wl.discard(user.id)
            msg = f"Removed {user.mention} from whitelist."
        else:
            wl.add(user.id)
            msg = f"Added {user.mention} to whitelist."
        cfg["whitelist"] = sorted(wl)
        self._save_config()
        await ctx.send(msg)


async def setup(bot: commands.Bot):
    await bot.add_cog(AntiNuke(bot))
