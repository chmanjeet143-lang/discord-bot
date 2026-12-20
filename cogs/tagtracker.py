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


def has_tag(member: discord.Member, tag: str) -> bool:
    """Checks display_name, global_name, and username for the server tag."""
    if member.bot:
        return False
    names = [
        member.display_name or "",
        member.global_name or "",
        member.name or "",
    ]
    return any(tag in n for n in names)


class TagListView(discord.ui.View):
    def __init__(self, guild: discord.Guild, members: list[discord.Member], author_id: int, per_page: int = ITEMS_PER_PAGE):
        super().__init__(timeout=120)
        self.guild = guild
        self.members = members
        self.author_id = author_id
        self.per_page = per_page
        self.page = 0
        self.total_pages = max(1, (len(members) - 1) // per_page + 1)
        self._update_buttons()

    def _update_buttons(self):
        self.prev_button.disabled = self.page == 0
        self.next_button.disabled = self.page >= self.total_pages - 1

    def build_embed(self) -> discord.Embed:
        start = self.page * self.per_page
        end = start + self.per_page
        chunk = self.members[start:end]

        lines = [
            f"`{idx}.` {m.mention} — **{m.display_name}** (`{m.id}`)"
            for idx, m in enumerate(chunk, start=start + 1)
        ]
        description = (
            f"Tag: **{SERVER_TAG}** | Total: **{len(self.members)}** member(s)\n\n"
            + "\n".join(lines)
        )
        embed = create_embed(
            self.guild,
            title=f"🏷️ Tag List (Page {self.page + 1}/{self.total_pages})",
            description=description,
            color=discord.Color.purple(),
        )
        return embed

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

    def _get_tag_members(self, guild: discord.Guild) -> list[discord.Member]:
        return [m for m in guild.members if has_tag(m, self.tag)]

    @commands.command(
        name="tagcount",
        help="Shows how many members have the server tag.\nExample: &tagcount",
    )
    async def tagcount_command(self, ctx: commands.Context):
        members = self._get_tag_members(ctx.guild)
        embed = create_embed(
            ctx.guild,
            title="🏷️ Server Tag Count",
            description=(
                f"**Tag:** {self.tag}\n"
                f"**Members with tag:** {len(members)}\n"
                f"**Total Members (cached):** {sum(1 for m in ctx.guild.members if not m.bot)}"
            ),
            color=discord.Color.purple(),
        )
        await ctx.send(embed=embed)

    @commands.command(
        name="taglist",
        help="Lists all members who have the server tag with Prev/Next buttons.\nExample: &taglist",
    )
    async def taglist_command(self, ctx: commands.Context):
        members = self._get_tag_members(ctx.guild)
        if not members:
            embed = create_embed(
                ctx.guild,
                title="🏷️ Tag List",
                description=f"Abhi kisi bhi member ke naam mein **{self.tag}** tag nahi mila.",
                color=discord.Color.orange(),
            )
            return await ctx.send(embed=embed)

        view = TagListView(ctx.guild, members, ctx.author.id)
        msg = await ctx.send(embed=view.build_embed(), view=view)
        view.message = msg


async def setup(bot):
    await bot.add_cog(TagTracker(bot))
