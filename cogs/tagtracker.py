import datetime
import json
import os
from pathlib import Path
import unicodedata
import discord
from discord.ext import commands

DEFAULT_AVATAR = "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=500&auto=format&fit=crop&q=60"
SERVER_TAG = "ᥨℴꪜℯ"
ITEMS_PER_PAGE = 10

TAG_ADDED_MESSAGE = "Thank you for using our server tag."
TAG_REMOVED_MESSAGE = "Oh no! You removed our server tag."


def create_embed(guild, title="", description="", color=0x2B2D31):
    thumbnail_url = guild.icon.url if guild and guild.icon else DEFAULT_AVATAR
    embed = discord.Embed(title=title, description=description, color=color)
    embed.set_thumbnail(url=thumbnail_url)
    embed.set_footer(text="Moonlight Heaven • Developed By Zeus")
    return embed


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


class TagListView(discord.ui.View):
    def __init__(
        self,
        guild: discord.Guild,
        entries: list[tuple[int, str]],
        author_id: int,
        per_page: int = ITEMS_PER_PAGE,
    ):
        super().__init__(timeout=120)
        self.guild = guild
        self.entries = entries
        self.author_id = author_id
        self.per_page = per_page
        self.page = 0
        self.total_pages = max(1, (len(entries) - 1) // per_page + 1)
        self.message: discord.Message | None = None
        self._update_buttons()

    def _update_buttons(self):
        self.prev_button.disabled = self.page == 0
        self.next_button.disabled = self.page >= self.total_pages - 1

    def build_embed(self) -> discord.Embed:
        start = self.page * self.per_page
        end = start + self.per_page
        chunk = self.entries[start:end]

        lines = []
        for idx, (uid, updated_at) in enumerate(chunk, start=start + 1):
            member = self.guild.get_member(uid)
            label = member.mention if member else f"<@{uid}>"
            lines.append(f"`{idx}.` {label} (`{uid}`) • `{updated_at}`")

        description = (
            f"Tag: **{SERVER_TAG}** | Active: **{len(self.entries)}** member(s)\n\n"
            + "\n".join(lines)
        )
        return create_embed(
            self.guild,
            title=f"🏷️ Live Tag List (Page {self.page + 1}/{self.total_pages})",
            description=description[:4000],
            color=discord.Color.purple(),
        )

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                "Sirf wahi banda buttons use kar sakta hai jisne command chalayi thi.",
                ephemeral=True,
            )
            return False
        return True

    @discord.ui.button(label="◀ Prev", style=discord.ButtonStyle.secondary)
    async def prev_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.page > 0:
            self.page -= 1
        self._update_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="Next ▶", style=discord.ButtonStyle.secondary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.page < self.total_pages - 1:
            self.page += 1
        self._update_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


class TagTracker(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.tag = SERVER_TAG
        self.store_file = Path(__file__).with_name("tagged_users.json")
        self.config_file = Path(__file__).with_name("tagtracker_config.json")
        self.store = self._load_json(self.store_file)
        self.config = self._load_json(self.config_file)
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

    def _get_log_channel(self, guild: discord.Guild) -> discord.TextChannel | None:
        cfg = self.config.get(str(guild.id), {})
        channel_id = cfg.get("channel_id")
        if not channel_id:
            return None
        ch = guild.get_channel(int(channel_id))
        return ch if isinstance(ch, discord.TextChannel) else None

    async def _send_tag_alert(self, member: discord.Member, added: bool):
        channel = self._get_log_channel(member.guild)
        if channel is None:
            return

        message_text = TAG_ADDED_MESSAGE if added else TAG_REMOVED_MESSAGE
        title = "🏷️ Server Tag Added" if added else "🏷️ Server Tag Removed"
        color = discord.Color.green() if added else discord.Color.red()

        embed = create_embed(
            member.guild,
            title=title,
            description=(
                f"{member.mention} — **{message_text}**\n"
                f"**Channel:** {channel.mention}\n"
                f"**Tag:** `{self.tag}`"
            ),
            color=color,
        )
        try:
            await channel.send(content=f"{channel.mention} {member.mention}", embed=embed)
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

    @commands.command(
        name="settagchannel",
        help="Sets current channel for automatic tag add/remove alerts.\nExample: @NCSsettagchannel",
    )
    @commands.has_permissions(administrator=True)
    async def settagchannel_command(self, ctx: commands.Context):
        guild_cfg = self.config.setdefault(str(ctx.guild.id), {})
        guild_cfg["channel_id"] = ctx.channel.id
        self._save_json(self.config_file, self.config)

        await ctx.send(
            embed=create_embed(
                ctx.guild,
                title="✅ Tag Alert Channel Set",
                description=(
                    f"Automatic tag alerts ab {ctx.channel.mention} mein aayenge.\n"
                    f"**Add:** `{TAG_ADDED_MESSAGE}`\n"
                    f"**Remove:** `{TAG_REMOVED_MESSAGE}`"
                ),
                color=discord.Color.green(),
            )
        )

    @commands.command(name="tagreset", help="Clears saved tag records for this server.")
    @commands.has_permissions(administrator=True)
    async def tagreset_command(self, ctx: commands.Context):
        self.store[str(ctx.guild.id)] = {}
        self._save_json(self.store_file, self.store)
        await ctx.send(
            embed=create_embed(
                ctx.guild,
                title="🗑️ Tag Store Reset",
                description=f"Purane tag records clear kar diye gaye hain ({ctx.channel.mention}).",
                color=discord.Color.green(),
            )
        )

    @commands.command(name="tagsync", help="Re-syncs current active server tag holders.")
    @commands.has_permissions(manage_guild=True)
    async def tagsync_command(self, ctx: commands.Context):
        await self._sync_guild(ctx.guild, notify=False)
        count = len(self._guild_map(ctx.guild.id))
        await ctx.send(
            embed=create_embed(
                ctx.guild,
                title="🔄 Tag Sync Complete",
                description=f"Channel: {ctx.channel.mention}\nStrict active **{self.tag}** tag members: **{count}**.",
                color=discord.Color.green(),
            )
        )

    @commands.command(name="tagcount", help="Shows live count of members currently wearing the server tag.")
    async def tagcount_command(self, ctx: commands.Context):
        await self._sync_guild(ctx.guild, notify=False)
        gmap = self._guild_map(ctx.guild.id)
        embed = create_embed(
            ctx.guild,
            title="🏷️ Server Tag Count (Strict)",
            description=(
                f"**Channel:** {ctx.channel.mention}\n"
                f"**Tag:** {self.tag}\n"
                f"**Active Members with tag:** {len(gmap)}\n"
                f"**Total Members (cached):** {sum(1 for m in ctx.guild.members if not m.bot)}"
            ),
            color=discord.Color.purple(),
        )
        await ctx.send(embed=embed)

    @commands.command(name="taglist", help="Lists members currently wearing the server tag with Prev/Next buttons.")
    async def taglist_command(self, ctx: commands.Context):
        await self._sync_guild(ctx.guild, notify=False)
        gmap = self._guild_map(ctx.guild.id)
        entries = [(int(uid), ts) for uid, ts in gmap.items()]

        if not entries:
            return await ctx.send(
                embed=create_embed(
                    ctx.guild,
                    title="🏷️ Live Tag List",
                    description=f"Channel: {ctx.channel.mention}\nAbhi kisi member ke paas **{self.tag}** tag match nahi hua.",
                    color=discord.Color.orange(),
                )
            )

        view = TagListView(ctx.guild, entries, ctx.author.id)
        msg = await ctx.send(embed=view.build_embed(), view=view)
        view.message = msg


async def setup(bot):
    await bot.add_cog(TagTracker(bot))
