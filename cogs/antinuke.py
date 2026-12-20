import discord
from discord.ext import commands

ACCENT_COLOR = 0xFFFFFF


class AntiNuke(commands.Cog):
    """Auto-running Anti-Nuke cog for cogs/anti-nuke.py."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.whitelisted: dict[int, set[int]] = {}

    def _is_owner_or_self(self, guild: discord.Guild, user_id: int) -> bool:
        bot_id = self.bot.user.id if self.bot.user else 0
        return user_id == bot_id or user_id == guild.owner_id

    def _is_whitelisted(self, guild: discord.Guild, user_id: int) -> bool:
        if self._is_owner_or_self(guild, user_id):
            return True
        return user_id in self.whitelisted.get(guild.id, set())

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

        removable_roles = [
            role
            for role in member.roles
            if role != guild.default_role
            and not role.managed
            and role < bot_member.top_role
        ]
        if removable_roles:
            try:
                await member.remove_roles(*removable_roles, reason=f"Anti-Nuke: {reason}")
            except (discord.Forbidden, discord.HTTPException):
                pass

    async def _handle_rogue_actor(self, guild: discord.Guild, actor_id: int, reason: str):
        bot_id = self.bot.user.id if self.bot.user else 0
        if actor_id == bot_id or actor_id == guild.owner_id:
            return

        member = guild.get_member(actor_id)
        if not member:
            try:
                member = await guild.fetch_member(actor_id)
            except (discord.NotFound, discord.HTTPException):
                return

        # Agar koi dusra bot badtameezi kare to seedha kick
        if member.bot:
            try:
                await guild.kick(member, reason=f"Anti-Nuke: Rogue bot ({reason})")
            except (discord.Forbidden, discord.HTTPException):
                pass
            return

        if self._is_whitelisted(guild, actor_id):
            return

        await self._strip_all_roles(guild, actor_id, reason)

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if not member.bot:
            return

        guild = member.guild
        bot_id = self.bot.user.id if self.bot.user else 0
        if member.id == bot_id:
            return

        adder_id = None
        try:
            async for entry in guild.audit_logs(limit=5, action=discord.AuditLogAction.bot_add):
                if entry.target and entry.target.id == member.id and entry.user:
                    adder_id = entry.user.id
                    break
        except (discord.Forbidden, discord.HTTPException):
            return

        # Sirf server owner hi bot add kar sakta hai; baaki sab (admins bhi) ke roles hatenge
        if adder_id and adder_id != guild.owner_id and adder_id != bot_id:
            await self._strip_all_roles(guild, adder_id, "Unauthorized bot added")

    @commands.Cog.listener()
    async def on_guild_channel_create(self, channel: discord.abc.GuildChannel):
        guild = channel.guild
        try:
            async for entry in guild.audit_logs(limit=1, action=discord.AuditLogAction.channel_create):
                if entry.user:
                    await self._handle_rogue_actor(guild, entry.user.id, "Channel create")
        except (discord.Forbidden, discord.HTTPException):
            pass

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel):
        guild = channel.guild
        try:
            async for entry in guild.audit_logs(limit=1, action=discord.AuditLogAction.channel_delete):
                if entry.user:
                    await self._handle_rogue_actor(guild, entry.user.id, "Channel delete")
        except (discord.Forbidden, discord.HTTPException):
            pass

    @commands.Cog.listener()
    async def on_guild_role_create(self, role: discord.Role):
        guild = role.guild
        try:
            async for entry in guild.audit_logs(limit=1, action=discord.AuditLogAction.role_create):
                if entry.user:
                    await self._handle_rogue_actor(guild, entry.user.id, "Role create")
        except (discord.Forbidden, discord.HTTPException):
            pass

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role: discord.Role):
        guild = role.guild
        try:
            async for entry in guild.audit_logs(limit=1, action=discord.AuditLogAction.role_delete):
                if entry.user:
                    await self._handle_rogue_actor(guild, entry.user.id, "Role delete")
        except (discord.Forbidden, discord.HTTPException):
            pass

    @commands.Cog.listener()
    async def on_member_ban(self, guild: discord.Guild, user: discord.User):
        try:
            async for entry in guild.audit_logs(limit=1, action=discord.AuditLogAction.ban):
                if entry.user and entry.target and entry.target.id == user.id:
                    await self._handle_rogue_actor(guild, entry.user.id, "Member ban")
        except (discord.Forbidden, discord.HTTPException):
            pass

    @commands.Cog.listener()
    async def on_webhooks_update(self, channel: discord.abc.GuildChannel):
        guild = channel.guild
        try:
            async for entry in guild.audit_logs(limit=1, action=discord.AuditLogAction.webhook_create):
                if entry.user:
                    await self._handle_rogue_actor(guild, entry.user.id, "Webhook create")
        except (discord.Forbidden, discord.HTTPException):
            pass


async def setup(bot: commands.Bot):
    await bot.add_cog(AntiNuke(bot))
