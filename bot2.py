import discord
from discord.ext import commands
from discord.ui import Button, View, Modal, TextInput, Select
from discord import app_commands
import os

# ============================================================
# CONFIG — change these after setting up your Discord server
# ============================================================

BOT_TOKEN = os.getenv("BOT_TOKEN")          # from Discord Developer Portal
GUILD_ID = 1414014778355089441              # your server ID (right click server → copy ID)
CLIENT_ROLE_IDS = [
    1488672382762618991,  # $10k-30k/mo
    1488673259648978996,  # $30k-50k/mo
    1488673617918300280,  # $50k-100k/mo
    1488673854279913542,  # $100k/mo+
]        # role ID for "Client" role
FOUNDER_USER_ID = 1411150099924385882       # your Discord user ID
SUPPORT_CHANNEL_ID = 1488406698833088593    # channel where support button lives
CATEGORY_ID = 1488753165120573490           # category where client channels get created

# ============================================================
# BOT SETUP
# ============================================================

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)
tree = bot.tree

# ============================================================
# BOT 1 — AUTO PRIVATE CHANNEL WHEN CLIENT ROLE IS ASSIGNED
# ============================================================

@bot.event
async def on_member_update(before, after):
    """Fires when a member's roles change. Creates private channel if client role assigned."""
    guild = after.guild

    before_roles = [r.id for r in before.roles]
    after_roles = [r.id for r in after.roles]

    # Check if client role was just added
    new_roles = set(after_roles) - set(before_roles)
if any(role_id in new_roles for role_id in CLIENT_ROLE_IDS):
        await create_client_channel(guild, after)


async def create_client_channel(guild, member):
    """Creates a private channel for the new client."""
    category = guild.get_channel(CATEGORY_ID)
    founder = guild.get_member(FOUNDER_USER_ID)

    # Channel name: client-firstname
    channel_name = f"client-{member.display_name.lower().replace(' ', '-')}"

    # Permissions — only founder and the client can see it
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(read_messages=False),
        member: discord.PermissionOverwrite(
            read_messages=True,
            send_messages=True,
            attach_files=True,
            embed_links=True
        ),
        founder: discord.PermissionOverwrite(
            read_messages=True,
            send_messages=True,
            manage_messages=True,
            attach_files=True
        )
    }

    channel = await guild.create_text_channel(
        name=channel_name,
        category=category,
        overwrites=overwrites,
        topic=f"private channel for {member.display_name}"
    )

    # Welcome message
    welcome = f"""welcome, {member.display_name.lower()}. this is your private channel.

**a few things to know:**
— your dashboard has everything you need. check it before every session.
— submit your session prep at least 2 hours before each call.
— for support between sessions, use the support channel and submit a request.
— book your next session directly from your dashboard using the calendly link.

if you haven't already, complete your onboarding form and book your war map call. that's your only job right now.

see you on the call."""

    await channel.send(welcome)

    # Notify founder in DM
    if founder:
        await founder.send(
            f"new client channel created for **{member.display_name}** → {channel.mention}"
        )


# ============================================================
# BOT 2 — SUPPORT REQUEST SYSTEM
# ============================================================

class SupportModal(Modal, title="support request"):
    """Modal form that pops up when client clicks the support button."""

    support_type = TextInput(
        label="what kind of support do you need?",
        placeholder="quick question / loom review / work review / stuck on something / feedback",
        style=discord.TextStyle.short,
        required=True,
        max_length=100
    )

    message = TextInput(
        label="describe what you need help with",
        placeholder="be as specific as possible so i can help you fast...",
        style=discord.TextStyle.long,
        required=True,
        max_length=1000
    )

    urgency = TextInput(
        label="urgency (low / medium / high)",
        placeholder="low, medium, or high",
        style=discord.TextStyle.short,
        required=True,
        max_length=20
    )

    async def on_submit(self, interaction: discord.Interaction):
        guild = interaction.guild
        founder = guild.get_member(FOUNDER_USER_ID)

        # Find the client's private channel
        client_channel = None
        for channel in guild.text_channels:
            name = channel.name.lower().replace(" ", "-")
            member_name = interaction.user.display_name.lower().replace(" ", "-")
            if f"client-{member_name}" in name:
                client_channel = channel
                break

        # Build the support card
        urgency_color = {
            "high": 0xE74C3C,
            "medium": 0xC9A84C,
            "low": 0x2ECC71
        }.get(self.urgency.value.lower().strip(), 0xC9A84C)

        embed = discord.Embed(
            title=f"support request — {interaction.user.display_name.lower()}",
            color=urgency_color
        )
        embed.add_field(name="type", value=self.support_type.value, inline=True)
        embed.add_field(name="urgency", value=self.urgency.value.lower(), inline=True)
        embed.add_field(name="message", value=self.message.value, inline=False)
        embed.set_footer(text=f"submitted by {interaction.user.display_name}")
        embed.timestamp = discord.utils.utcnow()

        # Post in client's private channel
        if client_channel:
            await client_channel.send(
                content=f"<@{FOUNDER_USER_ID}> new support request",
                embed=embed
            )

        # Also DM founder as backup
        if founder:
            await founder.send(
                content=f"support request from **{interaction.user.display_name}**",
                embed=embed
            )

        await interaction.response.send_message(
            "support request submitted. sunny will respond in your private channel.",
            ephemeral=True
        )


class SupportButton(View):
    """Persistent button that stays in the support channel."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="request support",
        style=discord.ButtonStyle.secondary,
        custom_id="support_request_btn",
        emoji="📋"
    )
    async def support_button(self, interaction: discord.Interaction, button: Button):
        await interaction.response.send_modal(SupportModal())


class SupportTypeSelect(View):
    """Alternative: dropdown to select support type before modal."""

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.select(
        placeholder="what do you need?",
        custom_id="support_type_select",
        options=[
            discord.SelectOption(
                label="quick question",
                value="quick_question",
                description="a fast answer to something specific",
                emoji="❓"
            ),
            discord.SelectOption(
                label="loom review",
                value="loom_review",
                description="review a loom i sent or need you to send one",
                emoji="🎥"
            ),
            discord.SelectOption(
                label="work review",
                value="work_review",
                description="review something i built or wrote",
                emoji="📄"
            ),
            discord.SelectOption(
                label="stuck on something",
                value="stuck",
                description="something is blocking my progress",
                emoji="🚧"
            ),
            discord.SelectOption(
                label="feedback needed",
                value="feedback",
                description="i need specific feedback before i move forward",
                emoji="💬"
            ),
            discord.SelectOption(
                label="urgent issue",
                value="urgent",
                description="something is wrong and needs attention now",
                emoji="🔴"
            ),
            discord.SelectOption(
                label="session prep",
                value="session_prep",
                description="preparing something specific for our next call",
                emoji="📝"
            ),
        ]
    )
    async def select_support_type(self, interaction: discord.Interaction, select: Select):
        # Store the selected type and open the modal
        modal = SupportModal()
        modal.support_type.default = select.values[0].replace("_", " ")
        await interaction.response.send_modal(modal)


# ============================================================
# COMMANDS
# ============================================================

@bot.command(name="setup_support")
@commands.has_permissions(administrator=True)
async def setup_support(ctx):
    """Run this once in your support channel to post the support button."""
    embed = discord.Embed(
        title="need support between sessions?",
        description="click the button below to submit a support request. sunny will respond in your private channel.\n\n**what you can request:**\n— quick question\n— loom review\n— work review\n— feedback on something\n— stuck on a problem\n— urgent issue\n— session prep help",
        color=0xC9A84C
    )
    embed.set_footer(text="sovereign catalyst · use your private channel to track responses")

    await ctx.send(embed=embed, view=SupportTypeSelect())
    await ctx.message.delete()


@bot.command(name="create_channel")
@commands.has_permissions(administrator=True)
async def create_channel_manual(ctx, member: discord.Member):
    """Manually create a client channel. Usage: !create_channel @username"""
    await create_client_channel(ctx.guild, member)
    await ctx.send(f"channel created for {member.mention}", delete_after=5)
    await ctx.message.delete()


@bot.command(name="close_channel")
@commands.has_permissions(administrator=True)
async def close_channel(ctx):
    """Archives (deletes) the current client channel when engagement ends."""
    channel = ctx.channel
    if channel.name.startswith("client-"):
        embed = discord.Embed(
            title="engagement complete",
            description="this channel will be archived. all the work done here lives in your dashboard and deliverables. congrats on completing the program.",
            color=0xC9A84C
        )
        await channel.send(embed=embed)
        import asyncio
        await asyncio.sleep(10)
        await channel.delete(reason="client engagement complete")
    else:
        await ctx.send("this command only works in client channels.", delete_after=5)


# ============================================================
# ON READY
# ============================================================

@bot.event
async def on_ready():
    print(f"sovereign catalyst bot online — logged in as {bot.user}")
    # Re-register persistent views so buttons work after restart
    bot.add_view(SupportButton())
    bot.add_view(SupportTypeSelect())
    try:
        synced = await tree.sync()
        print(f"synced {len(synced)} slash commands")
    except Exception as e:
        print(f"sync error: {e}")


# ============================================================
# RUN
# ============================================================

bot.run(BOT_TOKEN)
