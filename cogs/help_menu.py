import inspect
import math
import discord
from discord.ext import commands

IMAGE_URL = (
    "https://cdn.discordapp.com/attachments/1532422031650455655/"
    "1573473889915502682/IMG_3099.png"
    "?ex=6b022341&is=6b00d1c1&hm=30f2f09afc213ed06927a0d470e0c00f59cddbe2158d58632a47cd1e3f59f422&"
)
DEFAULT_AVATAR = "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=500&auto=format&fit=crop&q=60"
VANITY_INVITE_URL = "https://discord.gg/loveheaven"
BOT_CREDIT = "Mr Zeus"
ACCENT_COLOR = 0x3498DB
COMMANDS_PER_PAGE = 18
MAX_TEXT_LEN = 3400

HOME_DESCRIPTION = (
    "Experience the ultimate Discord bot designed for seamless "
    "management and community engagement."
)

CATEGORY_DESCRIPTIONS = {
    "antinuke": "Protect your server from nukers, rogue bots and mass actions",
    "automod": "Automated protection rules to filter spam, links, and unwanted chat activity.",
    "boost": "Server boost alerts, milestones, and perk management tools.",
    "bump": "Reminder and bump utilities to keep your server visible and growing.",
    "clone": "Channel and structure cloning tools for fast server setup.",
    "giveaway": "Create, manage, and reroll giveaways for your community.",
    "information": "Server stats, user info, bot metrics, and lookup commands.",
    "jail": "Isolate rule-breakers safely and restore their access cleanly.",
    "leveling": "XP tracking, rank cards, and activity reward controls.",
    "moderation": "Ban, kick, mute, warn, and day-to-day staff moderation commands.",
    "supporttickets": "Ticket creation, panel setup, and support workflow commands.",
    "tickets": "Ticket creation, panel setup, and support workflow commands.",
    "utility": "Everyday helper tools, configuration options, and quick utilities.",
    "welcome1": "First welcome module for greeting new members when they join.",
    "welcome2": "Secondary welcome module with custom join messages and styling.",
    "welcome": "Greeting messages and onboarding commands for new members.",
}

COMMAND_DESCRIPTIONS = {
    "help": "Shows the interactive help menu or details for a specific command.",
}

EMOJI_MAP = {
    "antinuke": "🛡️",
    "automod": "🤖",
    "boost": "🚀",
    "bump": "📢",
    "clone": "📋",
    "giveaway": "🎉",
    "information": "📊",
    "jail": "⛓️",
    "leveling": "⭐",
    "moderation": "🛡️",
    "supporttickets": "🎫",
    "tickets": "🎫",
    "utility": "⚙️",
    "welcome1": "👋",
    "welcome2": "✨",
    "welcome": "💌",
}

HAS_COMPONENTS_V2 = (
    hasattr(discord.ui, "LayoutView")
    and hasattr(discord.ui, "Container")
    and hasattr(discord.ui, "Section")
    and hasattr(discord.ui, "MediaGallery")
)


def get_bot_dp(bot, guild=None) -> str:
    if getattr(bot, "user", None) and bot.user.display_avatar:
        return bot.user.display_avatar.url
    if guild and guild.icon:
        return guild.icon.url
    return DEFAULT_AVATAR


async def get_current_prefix(bot, guild=None) -> str:
    prefix = bot.command_prefix
    if callable(prefix):
        try:
            class _DummyMsg:
                def __init__(self, g, b):
                    self.guild = g
                    self._state = getattr(b, "_connection", None)
                    self.author = getattr(b, "user", None)
                    self.content = ""

            res = prefix(bot, _DummyMsg(guild, bot))
            if inspect.isawaitable(res):
                res = await res
            if isinstance(res, (list, tuple)) and res:
                return str(res[0])
            if isinstance(res, str) and res:
                return res
        except Exception:
            pass
        return ","
    if isinstance(prefix, (list, tuple)) and prefix:
        return str(prefix[0])
    if isinstance(prefix, str) and prefix:
        return prefix
    return ","


def count_bot_commands(bot) -> int:
    return sum(1 for cmd in bot.walk_commands() if not cmd.hidden)


def get_active_cogs(bot) -> list[str]:
    cogs = [
        cog_name
        for cog_name in bot.cogs
        if cog_name.lower() not in ["helpcog", "help"]
    ]
    sorted_cogs = sorted(cogs, key=lambda name: name.lower())
    active = []
    for cog_name in sorted_cogs:
        cog = bot.get_cog(cog_name)
        if cog and any(not cmd.hidden for cmd in cog.get_commands()):
            active.append(cog_name)
    return active


def get_category_description(cog_name: str, display_name: str) -> str:
    return CATEGORY_DESCRIPTIONS.get(
        cog_name.lower(),
        f"Dedicated commands and tools for the **{display_name}** module.",
    )


def get_command_description(cmd) -> str:
    if cmd.qualified_name.lower() in COMMAND_DESCRIPTIONS:
        return COMMAND_DESCRIPTIONS[cmd.qualified_name.lower()]
    if cmd.name.lower() in COMMAND_DESCRIPTIONS:
        return COMMAND_DESCRIPTIONS[cmd.name.lower()]
    return cmd.short_doc or cmd.help or "No description provided."


def build_select_options(bot, cog_page: int = 0) -> list[discord.SelectOption]:
    all_cogs = get_active_cogs(bot)
    per_page = 24  # 1 Home + 24 Cogs = 25 max
    start = cog_page * per_page
    chunk = all_cogs[start : start + per_page]

    options = [
        discord.SelectOption(
            label="Home",
            value="__home__",
            description="Return to the main Love heaven help overview.",
            emoji="🏠",
        )
    ]
    for cog_name in chunk:
        display_name = "Support Tickets" if cog_name.lower() == "supporttickets" else cog_name
        emoji = EMOJI_MAP.get(cog_name.lower(), "🔹")
        cat_desc = get_category_description(cog_name, display_name)
        options.append(
            discord.SelectOption(
                label=f"» {display_name}",
                value=cog_name,
                description=cat_desc[:100],
                emoji=emoji,
            )
        )
    return options


def get_home_body_text(bot, prefix: str) -> str:
    cogs = get_active_cogs(bot)
    cat_lines = []
    for cog_name in cogs[:25]:
        display_name = "Support Tickets" if cog_name.lower() == "supporttickets" else cog_name
        emoji = EMOJI_MAP.get(cog_name.lower(), "🔹")
        cat_lines.append(f"{emoji} `» {display_name}`")

    return (
        f"## Love heaven help\n"
        f"{HOME_DESCRIPTION}\n\n"
        f"**Prefix** `{prefix}` • **Commands** `{count_bot_commands(bot):,}` • **Modules** `{len(cogs)}`\n\n"
        + "\n".join(cat_lines)
    )


def build_category_pages(bot, cog_name: str) -> list[str]:
    cog = bot.get_cog(cog_name)
    display_name = "Support Tickets" if cog_name.lower() == "supporttickets" else cog_name
    emoji = EMOJI_MAP.get(cog_name.lower(), "🛡️")
    if not cog:
        return [f"### {emoji} {display_name}\n❌ Category not found."]

    desc = get_category_description(cog_name, display_name)
    header = f"### {emoji} {display_name}\n{desc}\n\n"

    sections: list[tuple[str, list[str]]] = []
    top_pills = []
    for cmd in cog.get_commands():
        if cmd.hidden:
            continue
        if isinstance(cmd, commands.Group):
            sub_pills = [f"`{sub.qualified_name}`" for sub in cmd.commands if not sub.hidden]
            if sub_pills:
                sections.append((cmd.name.capitalize(), sub_pills))
            else:
                top_pills.append(f"`{cmd.qualified_name}`")
        else:
            top_pills.append(f"`{cmd.qualified_name}`")

    if top_pills:
        sections.insert(0, (display_name, top_pills))

    pages: list[str] = []
    current = header
    for sec_title, pills in sections:
        idx = 0
        while idx < len(pills):
            batch = pills[idx : idx + COMMANDS_PER_PAGE]
            idx += COMMANDS_PER_PAGE
            block = f"**{sec_title}**\n" + " ".join(batch) + "\n\n"
            if len(current) + len(block) > MAX_TEXT_LEN and current != header:
                pages.append(current.strip())
                current = header + block
            else:
                current += block

    if current.strip():
        pages.append(current.strip())
    return pages or [f"{header}No commands available."]


def build_footer_text(requester_name: str, page: int, total_pages: int, prefix: str) -> str:
    return (
        f"Requested by **{requester_name}** | Page **{page + 1}/{total_pages}**\n"
        f"Use `{prefix}help (command)` for details about a specific command."
    )


if HAS_COMPONENTS_V2:
    class V2CategorySelect(discord.ui.Select):
        def __init__(self, parent_view, bot, cog_page: int):
            self.parent_view = parent_view
            super().__init__(
                placeholder="Select a category...",
                min_values=1,
                max_values=1,
                options=build_select_options(bot, cog_page=cog_page),
            )

        async def callback(self, interaction: discord.Interaction):
            self.parent_view.selected_value = self.values[0]
            self.parent_view.page = 0
            self.parent_view.rebuild(interaction.guild)
            await interaction.response.edit_message(view=self.parent_view)

    class LoveHeavenV2View(discord.ui.LayoutView):
        def __init__(self, bot, guild, author: discord.abc.User, prefix: str):
            super().__init__(timeout=180)
            self.bot = bot
            self.guild = guild
            self.author = author
            self.prefix = prefix
            self.selected_value = "__home__"
            self.page = 0
            self.cog_page = 0
            self.message = None
            self.rebuild(guild)

        async def interaction_check(self, interaction: discord.Interaction) -> bool:
            if interaction.user.id != self.author.id:
                await interaction.response.send_message(
                    "Sirf jisne help mangi hai wahi is menu ko chala sakta hai.",
                    ephemeral=True,
                )
                return False
            return True

        def _pages_for_current(self) -> list[str]:
            if self.selected_value == "__home__":
                return [get_home_body_text(self.bot, self.prefix)]
            return build_category_pages(self.bot, self.selected_value)

        def rebuild(self, guild):
            self.clear_items()
            pages = self._pages_for_current()
            total_pages = max(1, len(pages))
            self.page = max(0, min(self.page, total_pages - 1))

            children = []
            if self.selected_value == "__home__" and IMAGE_URL:
                children.append(discord.ui.MediaGallery(discord.MediaGalleryItem(media=IMAGE_URL)))

            children.append(
                discord.ui.Section(
                    discord.ui.TextDisplay(pages[self.page]),
                    accessory=discord.ui.Thumbnail(media=get_bot_dp(self.bot, guild)),
                )
            )
            children.append(discord.ui.Separator())

            if self.selected_value != "__home__":
                nav_row = discord.ui.ActionRow()
                first_btn = discord.ui.Button(label="«", style=discord.ButtonStyle.secondary, disabled=self.page == 0)
                prev_btn = discord.ui.Button(label="‹", style=discord.ButtonStyle.secondary, disabled=self.page == 0)
                del_btn = discord.ui.Button(label="🗑️", style=discord.ButtonStyle.danger)
                next_btn = discord.ui.Button(label="›", style=discord.ButtonStyle.secondary, disabled=self.page >= total_pages - 1)
                last_btn = discord.ui.Button(label="»", style=discord.ButtonStyle.secondary, disabled=self.page >= total_pages - 1)

                async def go_first(i: discord.Interaction):
                    self.page = 0
                    self.rebuild(i.guild)
                    await i.response.edit_message(view=self)

                async def go_prev(i: discord.Interaction):
                    self.page = max(0, self.page - 1)
                    self.rebuild(i.guild)
                    await i.response.edit_message(view=self)

                async def go_del(i: discord.Interaction):
                    await i.message.delete()

                async def go_next(i: discord.Interaction):
                    self.page = min(total_pages - 1, self.page + 1)
                    self.rebuild(i.guild)
                    await i.response.edit_message(view=self)

                async def go_last(i: discord.Interaction):
                    self.page = total_pages - 1
                    self.rebuild(i.guild)
                    await i.response.edit_message(view=self)

                first_btn.callback = go_first
                prev_btn.callback = go_prev
                del_btn.callback = go_del
                next_btn.callback = go_next
                last_btn.callback = go_last
                nav_row.add_item(first_btn)
                nav_row.add_item(prev_btn)
                nav_row.add_item(del_btn)
                nav_row.add_item(next_btn)
                nav_row.add_item(last_btn)
                children.append(nav_row)

            children.append(discord.ui.ActionRow(V2CategorySelect(self, self.bot, self.cog_page)))

            footer_row = discord.ui.ActionRow()
            footer_row.add_item(
                discord.ui.Button(label="Invite", style=discord.ButtonStyle.link, url=VANITY_INVITE_URL)
            )
            children.append(footer_row)

            footer_txt = build_footer_text(self.author.display_name, self.page, total_pages, self.prefix)
            children.append(discord.ui.TextDisplay(f"{footer_txt}\n-# Bot Made By : {BOT_CREDIT}"))

            self.add_item(discord.ui.Container(*children, accent_color=ACCENT_COLOR))


class HelpCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="help")
    async def help_command(self, ctx, *, query: str | None = None):
        prefix = (
            ctx.prefix
            if isinstance(ctx.prefix, str) and ctx.prefix
            else await get_current_prefix(self.bot, ctx.guild)
        )

        if query:
            cmd = self.bot.get_command(query.strip())
            if cmd and not cmd.hidden:
                embed = discord.Embed(
                    title=f"Command: {prefix}{cmd.qualified_name}",
                    description=get_command_description(cmd),
                    color=ACCENT_COLOR,
                )
                embed.add_field(name="Usage", value=f"`{prefix}{cmd.qualified_name} {cmd.signature}`", inline=False)
                embed.set_footer(text=f"Requested by {ctx.author.display_name} • {BOT_CREDIT}")
                return await ctx.send(embed=embed)

        if HAS_COMPONENTS_V2:
            view = LoveHeavenV2View(self.bot, ctx.guild, ctx.author, prefix)
            view.message = await ctx.send(view=view)
        else:
            embed = discord.Embed(description=get_home_body_text(self.bot, prefix), color=ACCENT_COLOR)
            await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(HelpCog(bot))
