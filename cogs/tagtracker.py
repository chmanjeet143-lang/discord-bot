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


def _get_native_tag_info(user: discord.abc.User):
    """Returns (supported: bool, guild_id: int | None, tag: str | None)."""
    supported = False
    for attr in ("primary_guild", "clan"):
        if hasattr(user, attr):
            supported = True
            obj = getattr(user, attr, None)
            if obj is not None:
                guild_id = getattr(obj, "id", None) or getattr(obj, "guild_id", None)
                tag = getattr(obj, "tag", None)
                return True, guild_id, tag
    return supported, None, None


def has_current_tag(member: discord.Member, guild: discord.Guild, tag: str) -> bool:
    """Strictly checks whether the member CURRENTLY has this guild's server tag."""
    if member.bot:
        return False

    target = _norm(tag)
    supported, guild_id, native_tag = _get_native_tag_info(member)

    if supported:
        if guild_id == guild.id:
            if native_tag:
                return _norm(native_tag) == target
            return True
        return False

    # Fallback ONLY when the installed discord.py version does not expose native guild tags
    names = (member.display_name, member.global_name, member.name)
    return any(target in _norm(n) for n in names)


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
        self.store = self._load_store()

    def _load_store(self) -> dict:
        if not self.store_file.exists():
            return {}
        try:
            with self.store_file.open("r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception as e:
            print(f"[TagTracker] Load error: {e}")
            return {}

    def _save_store(self):
        tmp = self.store_file.with_suffix(".json.tmp")
        try:
            with tmp.open("w", encoding="utf-8") as f:
                json.dump(self.store, f, indent=4)
            os.replace(tmp, self.store_file)
        except Exception as e:
            print(f"[TagTracker] Save error: {e}")

    def _guild_map(self, guild_id: int) -> dict:
        return self.store.setdefault(str(guild_id), {})

    def _sync_member(self, member: discord.Member) -> bool:
        """Returns True if state changed."""
        guild = member.guild
        gmap = self._guild_map(guild.id)
        uid = str(member.id)
        active = has_current_tag(member, guild, self.tag)

        if active:
            if uid not in gmap:
                gmap[uid] = datetime.datetime.now(datetime.timezone.utc).strftime("%d %b %H:%M")
                return True
            return False
        else:
            if uid in gmap:
                del gmap[uid]
                return True
            return False

    def _sync_guild(self, guild: discord.Guild):
        current_ids = {str(m.id) for m in guild.members if not m.bot}
        gmap = self._guild_map(guild.id)
        changed = False

        # Remove users no longer in guild
        for uid in list(gmap.keys()):
            if uid not in current_ids:
                del gmap[uid]
                changed = True

        for member in guild.members:
            if _sync := self._sync_member(member):
                changed = True

        if changed:
            self._save_store()

    @commands.Cog.listener()
    async def on_ready(self):
        for guild in self.bot.guilds:
            self._sync_guild(guild)

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if self._sync_member(member):
            self._save_store()

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        gmap = self._guild_map(member.guild.id)
        uid = str(member.id)
        if uid in gmap:
            del gmap[uid]
            self._save_store()

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member):
        if self._sync_member(after):
            self._save_store()

    @commands.Cog.listener()
    async def on_user_update(self, before: discord.User, after: discord.User):
        changed = False
        for guild in self.bot.guilds:
            member = guild.get_member(after.id)
            if member and self._sync_member(member):
                changed = True
        if changed:
            self._save_store()

    @commands.command(
        name="tagsync",
        help="Re-syncs current active server tag holders and removes stale entries.",
    )
    @commands.has_permissions(manage_guild=True)
    async def tagsync_command(self, ctx: commands.Context):
        self._sync_guild(ctx.guild)
        count = len(self._guild_map(ctx.guild.id))
        await ctx.send(
            embed=create_embed(
                ctx.guild,
                title="🔄 Tag Sync Complete",
                description=f"Current active **{self.tag}** tag members synced: **{count}**.",
                color=discord.Color.green(),
            )
        )

    @commands.command(
        name="tagcount",
        help="Shows live count of members currently wearing the server tag.",
    )
    async def tagcount_command(self, ctx: commands.Context):
        self._sync_guild(ctx.guild)
        gmap = self._guild_map(ctx.guild.id)
        embed = create_embed(
            ctx.guild,
            title="🏷️ Server Tag Count (Live)",
            description=(
                f"**Tag:** {self.tag}\n"
                f"**Active Members with tag:** {len(gmap)}\n"
                f"**Total Members (cached):** {sum(1 for m in ctx.guild.members if not m.bot)}"
            ),
            color=discord.Color.purple(),
        )
        await ctx.send(embed=embed)

    @commands.command(
        name="taglist",
        help="Lists members currently wearing the server tag with Prev/Next buttons.",
    )
    async def taglist_command(self, ctx: commands.Context):
        self._sync_guild(ctx.guild)
        gmap = self._guild_map(ctx.guild.id)
        entries = [(int(uid), ts) for uid, ts in gmap.items()]

        if not entries:
            return await ctx.send(
                embed=create_embed(
                    ctx.guild,
                    title="🏷️ Live Tag List",
                    description=f"Abhi kisi member ke paas active **{self.tag}** tag nahi hai.",
                    color=discord.Color.orange(),
                )
            )

        view = TagListView(ctx.guild, entries, ctx.author.id)
        msg = await ctx.send(embed=view.build_embed(), view=view)
        view.message = msg


async def setup(bot):
    await bot.add_cog(TagTracker(bot))
