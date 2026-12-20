import inspect
import discord
from discord import app_commands
from discord.ext import commands

DEFAULT_AVATAR = "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=500&auto=format&fit=crop&q=60"
VANITY_INVITE_URL = "https://discord.gg/loveheaven"
BOT_CREDIT = "Mr Zeus"
ACCENT_COLOR = 0xFFFFFF
COMMANDS_PER_PAGE = 18
MAX_TEXT_LEN = 3400

ADMIN_ONLY_MSG = "You need Administrator permission to view this command."
NOT_OWNER_MSG = "Only the user who requested this help menu can use it."

HIDDEN_COGS = {
    "helpcog",
    "help",
    "moonlightheavencontrolpanel",
}

ADMIN_CATEGORIES = {
    "antinuke",
    "automod",
    "clone",
    "jail",
    "logging",
    "moderation",
    "permit",
}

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
    "logging": "Server audit logs, message logs, and moderation trails.",
    "moderation": "Ban, kick, mute, warn, and day-to-day staff moderation commands.",
    "permit": "Permission overrides and access control tools.",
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
    "logging": "📜",
    "moderation": "🛡️",
    "permit": "👑",
    "supporttickets": "🎫",
    "tickets": "🎫",
    "utility": "⚙️",
    "welcome1": "👋",
    "welcome2": "✨",
    "welcome": "💌",
}

HAS_COMPONENTS_V2 = all(
    hasattr(discord.ui, attr)
    for attr in (
        "LayoutView",
        "Container",
        "Section",
        "TextDisplay",
        "Thumbnail",
        "Separator",
        "ActionRow",
    )
)


def is_admin_member(member: discord.abc.User | None) -> bool:
    if not isinstance(member, discord.Member):
        return False
    perms = member.guild_permissions
    return bool(perms.administrator or perms.manage_guild)


def is_admin_category(cog_name: str) -> bool:
    return cog_name.lower() in ADMIN_CATEGORIES


def is_admin_command(cmd: commands.Command) -> bool:
    if cmd.cog_name and is_admin_category(cmd.cog_name):
        return True
    for check in getattr(cmd, "checks", ()):
        name = getattr(check, "__qualname__", "").lower()
        if "admin" in name or "guild_permissions" in name:
            return True
    return False


def get_bot_dp(bot, guild=None) -> str:
    user = getattr(bot, "user", None)
    if user and getattr(user, "display_avatar", None):
        return user.display_avatar.url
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


def format_cog_name(cog_name: str) -> str:
    return "Support Tickets" if cog_name.lower() == "supporttickets" else cog_name.strip()


def get_active_cogs(bot, member: discord.abc.User | None = None) -> list[str]:
    can_view_admin = is_admin_member(member)
    active = []
    for cog_name, cog in bot.cogs.items():
        if not cog_name or not cog_name.strip():
            continue
        cleaned = cog_name.strip().lower()
        if cleaned in HIDDEN_COGS:
            continue
        if is_admin_category(cleaned) and not can_view_admin:
            continue
        if cog and any(not cmd.hidden for cmd in cog.get_commands()):
            display_name = format_cog_name(cog_name)
            if display_name:
                active.append(cog_name)
    return sorted(active, key=lambda name: format_cog_name(name).lower())


def count_visible_commands(bot, member: discord.abc.User | None = None) -> int:
    can_view_admin = is_admin_member(member)
    total = 0
    for cmd in bot.walk_commands():
        if cmd.hidden:
            continue
        if not can_view_admin and is_admin_command(cmd):
            continue
        total += 1
    return total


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


def build_select_options(bot, member: discord.abc.User | None, cog_page: int = 0) -> list[discord.SelectOption]:
    all_cogs = get_active_cogs(bot, member=member)
    per_page = 24
    start = cog_page * per_page
    chunk = all_cogs[start : start + per_page]

    options = [
        discord.SelectOption(
            label="Home",
            value="__home__",
            description="Return to the main Love Haven help overview.",
            emoji="🏠",
        )
    ]
    for cog_name in chunk:
        display_name = format_cog_name(cog_name)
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


def get_home_body_text(bot, prefix: str, member: discord.abc.User | None = None) -> str:
    cogs = get_active_cogs(bot, member=member)
    commands_count = count_visible_commands(bot, member=member)

    module_lines = []
    for cog_name in cogs[:25]:
        display_name = format_cog_name(cog_name)
        if not display_name:
            continue
        emoji = EMOJI_MAP.get(cog_name.lower(), "🔹")
        module_lines.append(f"> {emoji} » **{display_name}**")

    modules_block = "\n".join(module_lines) if module_lines else "> 🔹 » **No Modules**"

    return (
        f"## Hey, I'm Love Haven™\n"
        f"A powerful multipurpose bot with Fastest Antinuke\n\n"
        f"• My Prefix is `{prefix}`\n"
        f"• Total Commands: `{commands_count:,}`\n"
        f"• Quick Setup: `Security`\n"
        f"• Choose a Specific Module of your Desire\n\n"
        f"{modules_block}"
    )


def build_category_pages(bot, cog_name: str, member: discord.abc.User | None = None) -> list[str]:
    if is_admin_category(cog_name) and not is_admin_member(member):
        return [f"### 🔒 Locked\n{ADMIN_ONLY_MSG}"]

    cog = bot.get_cog(cog_name)
    display_name = format_cog_name(cog_name)
    emoji = EMOJI_MAP.get(cog_name.lower(), "🛡️")
    if not cog:
        return [f"### {emoji} {display_name}\n❌ Category not found."]

    desc = get_category_description(cog_name, display_name)
    header = f"### {emoji} {display_name}\n{desc}\n\n"

    visible_cmds = sorted(
        (cmd for cmd in cog.get_commands() if not cmd.hidden),
        key=lambda c: c.qualified_name.lower(),
    )

    sections: list[tuple[str, list[str]]] = []
    top_pills: list[str] = []

    for cmd in visible_cmds:
        if isinstance(cmd, commands.Group):
            sub_pills = sorted(
                (f"`{sub.qualified_name}`" for sub in cmd.commands if not sub.hidden),
                key=lambda s: s.lower(),
            )
            if sub_pills:
                sections.append((cmd.name.capitalize(), sub_pills))
            else:
                top_pills.append(f"`{cmd.qualified_name}`")
        else:
            top_pills.append(f"`{cmd.qualified_name}`")

    if top_pills:
        sections.insert(0, (display_name, sorted(top_pills, key=lambda s: s.lower())))

    sections.sort(key=lambda item: item[0].lower())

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
        f"Use `{prefix}help (command)` for details about a specific command.\n"
        f"Requested by **{requester_name}** • Page **{page + 1}/{total_pages}**"
    )


if HAS_COMPONENTS_V2:
    class V2CategorySelect(discord.ui.Select):
        def __init__(self, parent_view, bot, member: discord.abc.User | None, cog_page: int):
            self.parent_view = parent_view
            super().__init__(
                placeholder="Select a category...",
                min_values=1,
                max_values=1,
                options=build_select_options(bot, member=member, cog_page=cog_page),
            )

        async def callback(self, interaction: discord.Interaction):
            chosen = self.values[0]
            if chosen != "__home__" and is_admin_category(chosen) and not is_admin_member(interaction.user):
                return await interaction.response.send_message(ADMIN_ONLY_MSG, ephemeral=True)

            self.parent_view.selected_value = chosen
            self.parent_view.page = 0
            self.parent_view.rebuild(interaction.guild)
            await interaction.response.edit_message(view=self.parent_view)

    class LoveHavenV2View(discord.ui.LayoutView):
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
                await interaction.response.send_message(NOT_OWNER_MSG, ephemeral=True)
                return False
            return True

        def _pages_for_current(self) -> list[str]:
            if self.selected_value == "__home__":
                return [get_home_body_text(self.bot, self.prefix, member=self.author)]
            return build_category_pages(self.bot, self.selected_value, member=self.author)

        def rebuild(self, guild):
            self.clear_items()
            pages = self._pages_for_current()
            total_pages = max(1, len(pages))
            self.page = max(0, min(self.page, total_pages - 1))

            children = [
                discord.ui.Section(
                    discord.ui.TextDisplay(pages[self.page]),
                    accessory=discord.ui.Thumbnail(media=get_bot_dp(self.bot, guild)),
                ),
                discord.ui.Separator(),
            ]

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

            children.append(discord.ui.ActionRow(V2CategorySelect(self, self.bot, self.author, self.cog_page)))
            children.append(discord.ui.Separator())

            footer_txt = build_footer_text(self.author.display_name, self.page, total_pages, self.prefix)
            invite_btn = discord.ui.Button(label="Invite", style=discord.ButtonStyle.link, url=VANITY_INVITE_URL)
            try:
                children.append(
                    discord.ui.Section(
                        discord.ui.TextDisplay(f"{footer_txt}\n-# Bot Made By : {BOT_CREDIT}"),
                        accessory=invite_btn,
                    )
                )
            except TypeError:
                children.append(discord.ui.TextDisplay(f"{footer_txt}\n-# Bot Made By : {BOT_CREDIT}"))
                children.append(discord.ui.ActionRow(invite_btn))

            self.add_item(discord.ui.Container(*children, accent_color=ACCENT_COLOR))


class HelpCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def _handle_query(self, query: str, prefix: str, member: discord.abc.User | None) -> str | discord.Embed | None:
        cleaned = query.strip().lower()
        if cleaned in ADMIN_CATEGORIES and not is_admin_member(member):
            return ADMIN_ONLY_MSG

        cmd = self.bot.get_command(query.strip())
        if cmd and not cmd.hidden:
            if is_admin_command(cmd) and not is_admin_member(member):
                return ADMIN_ONLY_MSG
            embed = discord.Embed(
                title=f"Command: {prefix}{cmd.qualified_name}",
                description=get_command_description(cmd),
                color=ACCENT_COLOR,
            )
            embed.add_field(name="Usage", value=f"`{prefix}{cmd.qualified_name} {cmd.signature}`", inline=False)
            embed.set_footer(text=f"Requested by {getattr(member, 'display_name', 'User')} • {BOT_CREDIT}")
            return embed
        return None

    @commands.command(name="help")
    async def help_command(self, ctx, *, query: str | None = None):
        prefix = (
            ctx.prefix
            if isinstance(ctx.prefix, str) and ctx.prefix
            else await get_current_prefix(self.bot, ctx.guild)
        )

        if query:
            result = await self._handle_query(query, prefix, ctx.author)
            if isinstance(result, str):
                return await ctx.reply(result, mention_author=False)
            if isinstance(result, discord.Embed):
                return await ctx.send(embed=result)

        v2_view_cls = globals().get("LoveHeavenV2View") if HAS_COMPONENTS_V2 else None
        if v2_view_cls is not None:
            view = v2_view_cls(self.bot, ctx.guild, ctx.author, prefix)
            view.message = await ctx.send(view=view)
        else:
            embed = discord.Embed(
                description=get_home_body_text(self.bot, prefix, member=ctx.author),
                color=ACCENT_COLOR,
            )
            embed.set_thumbnail(url=get_bot_dp(self.bot, ctx.guild))
            await ctx.send(embed=embed)

    @app_commands.command(name="help", description="Open the Love Haven help menu")
    async def help_slash(self, interaction: discord.Interaction, query: str | None = None):
        prefix = await get_current_prefix(self.bot, interaction.guild)

        if query:
            result = await self._handle_query(query, prefix, interaction.user)
            if isinstance(result, str):
                return await interaction.response.send_message(result, ephemeral=True)
            if isinstance(result, discord.Embed):
                return await interaction.response.send_message(embed=result, ephemeral=True)

        v2_view_cls = globals().get("LoveHeavenV2View") if HAS_COMPONENTS_V2 else None
        if v2_view_cls is not None:
            view = v2_view_cls(self.bot, interaction.guild, interaction.user, prefix)
            await interaction.response.send_message(view=view, ephemeral=True)
            view.message = await interaction.original_response()
        else:
            embed = discord.Embed(
                description=get_home_body_text(self.bot, prefix, member=interaction.user),
                color=ACCENT_COLOR,
            )
            embed.set_thumbnail(url=get_bot_dp(self.bot, interaction.guild))
            await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot):
    await bot.add_cog(HelpCog(bot))
