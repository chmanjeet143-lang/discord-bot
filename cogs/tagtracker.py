import datetime
import json
import os
from pathlib import Path
import unicodedata
import discord
from discord.ext import commands

SERVER_TAG = "ᥨℴꪜℯ"
AUTO_CHANNEL_ID = 1562820194236366868
WHITE_COLOR = 0xFFFFFF

TAG_ADDED_MESSAGE = (
    "»— ﹒ᥨℴꪜℯ﹒✧\n\n"
    "Aww, look who just wore our heart on their sleeve! ♡\n"
    "Thank you for repping ᥨℴꪜℯ—you officially made Love Heaven feel a little warmer today.\n\n"
    "{user} • Welcome closer to the fam, grab a vibe, and stay awhile. ✨"
)

TAG_REMOVED_MESSAGE = (
    "»— ﹒ᥨℴꪜℯ﹒✧\n\n"
    "Looks like ᥨℴꪜℯ slipped off for a bit… no hard feelings at all. ♡\n"
    "Whenever you feel like coming back to the tag, the doors of Love Heaven are always open for you.\n\n"
    "{user} • Take care, and keep shining. 🌙"
)


def _norm(text: str | None) -> str:
    if not text:
        return ""
    return unicodedata.normalize("NFKC", text).casefold()


def has_current_tag(member: discord.Member, guild: discord.Guild, tag: str) -> bool:
    """Strictly checks ONLY native Discord guild/clan tag metadata. No name fallback."""
    if member.bot:
        return False

    target = _norm(tag)

    for attr in ("primary_guild", "clan"):
        obj = getattr(member, attr, None)
        if obj is None:
            continue
        guild_id = getattr(obj, "id", None) or getattr(obj, "guild_id", None)
        native_tag = getattr(obj, "tag", None)
        if guild_id == guild.id:
            if native_tag is None:
                return True
            return _norm(native_tag) == target

    return False


def build_tag_embed(member: discord.Member, added: bool) -> discord.Embed:
    template = TAG_ADDED_MESSAGE if added else TAG_REMOVED_MESSAGE
    description = template.format(user=member.mention)

    embed = discord.Embed(description=description, color=WHITE_COLOR)
    avatar_url = member.display_avatar.url if member.display_avatar else None
    if avatar_url:
        embed.set_thumbnail(url=avatar_url)
    embed.set_footer(text="Moonlight Heaven • Developed By Zeus")
    return embed


class TagTracker(commands.Cog, hidden=True):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.tag = SERVER_TAG
        self.channel_id = AUTO_CHANNEL_ID
        self.store_file = Path(__file__).with_name("tagged_users.json")
        self.store = self._load_json(self.store_file)
        self._ready_synced = False

    def _load_json(self, path: Path) -> dict:
        if not path.exists():
            return {}
        try:
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception as e:
            print(f"[TagTracker] Load error ({path.name}): {e}")
            return {}

    def _save_json(self, path: Path, payload: dict):
        tmp = path.with_suffix(".tmp")
        try:
            with tmp.open("w", encoding="utf-8") as f:
                json.dump(payload, f, indent=4)
            os.replace(tmp, path)
        except Exception as e:
            print(f"[TagTracker] Save error ({path.name}): {e}")

    def _guild_map(self, guild_id: int) -> dict:
        return self.store.setdefault(str(guild_id), {})

    async def _get_auto_channel(self, guild: discord.Guild) -> discord.TextChannel | None:
        channel = guild.get_channel(self.channel_id)
        if isinstance(channel, discord.TextChannel):
            return channel
        try:
            fetched = await self.bot.fetch_channel(self.channel_id)
            if isinstance(fetched, discord.TextChannel) and fetched.guild.id == guild.id:
                return fetched
        except discord.HTTPException:
            pass
        return None

    async def _send_tag_alert(self, member: discord.Member, added: bool):
        channel = await self._get_auto_channel(member.guild)
        if channel is None:
            return
        embed = build_tag_embed(member, added=added)
        try:
            await channel.send(embed=embed)
        except discord.HTTPException as e:
            print(f"[TagTracker] Alert send error: {e}")

    async def _process_member(self, member: discord.Member, notify: bool = True) -> bool:
        guild = member.guild
        gmap = self._guild_map(guild.id)
        uid = str(member.id)
        active = has_current_tag(member, guild, self.tag)

        if active:
            if uid not in gmap:
                gmap[uid] = datetime.datetime.now(datetime.timezone.utc).strftime("%d %b %H:%M")
                if notify:
                    await self._send_tag_alert(member, added=True)
                return True
            return False

        if uid in gmap:
            del gmap[uid]
            if notify:
                await self._send_tag_alert(member, added=False)
            return True
        return False

    async def _sync_guild(self, guild: discord.Guild, notify: bool = False):
        current_ids = {str(m.id) for m in guild.members if not m.bot}
        gmap = self._guild_map(guild.id)
        changed = False

        for uid in list(gmap.keys()):
            if uid not in current_ids:
                del gmap[uid]
                changed = True

        for member in guild.members:
            if await self._process_member(member, notify=notify):
                changed = True

        if changed:
            self._save_json(self.store_file, self.store)

    @commands.Cog.listener()
    async def on_ready(self):
        if self._ready_synced:
            return
        self._ready_synced = True
        for guild in self.bot.guilds:
            await self._sync_guild(guild, notify=False)

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if await self._process_member(member, notify=True):
            self._save_json(self.store_file, self.store)

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        gmap = self._guild_map(member.guild.id)
        uid = str(member.id)
        if uid in gmap:
            del gmap[uid]
            self._save_json(self.store_file, self.store)
            await self._send_tag_alert(member, added=False)

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member):
        if await self._process_member(after, notify=True):
            self._save_json(self.store_file, self.store)

    @commands.Cog.listener()
    async def on_user_update(self, before: discord.User, after: discord.User):
        changed = False
        for guild in self.bot.guilds:
            member = guild.get_member(after.id)
            if member and await self._process_member(member, notify=True):
                changed = True
        if changed:
            self._save_json(self.store_file, self.store)

    @commands.command(name="tagcount", hidden=True)
    async def tagcount_command(self, ctx: commands.Context):
        await self._sync_guild(ctx.guild, notify=False)
        gmap = self._guild_map(ctx.guild.id)

        embed = discord.Embed(
            description=(
                f"**Tag:** {self.tag}\n"
                f"**Active Members with tag:** {len(gmap)}\n"
                f"**Total Members (cached):** {sum(1 for m in ctx.guild.members if not m.bot)}"
            ),
            color=WHITE_COLOR,
        )
        if ctx.guild.icon:
            embed.set_thumbnail(url=ctx.guild.icon.url)
        embed.set_footer(text="Moonlight Heaven • Developed By Zeus")
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(TagTracker(bot))
