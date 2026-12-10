import os
import random
import asyncio
from datetime import datetime, timezone

import discord
from discord.ext import commands
from discord import app_commands
import aiosqlite
from dotenv import load_dotenv

# =========================================================
# GHOST BOT - Discord.py 2.x
# =========================================================

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
CONFESSION_CHANNEL_ID = int(os.getenv("GHOST_CONFESSION_CHANNEL_ID", "0"))
DATABASE = "ghost.db"

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

PURPLE = discord.Color.from_rgb(115, 35, 190)

HORROR_STORIES = [
    "سمعتي شي حد كينادي عليك من الغرفة الخاوية... ولكن الدار كاملة ناعسة.",
    "الكاميرا بيناتك واقف قدام الباب، مع أنك كنت ناعس فالفراش.",
    "وصلك مساج: 'ما تحلش الباب'. ومن بعد مباشرة تسمع الدق.",
    "المراية ورّاتك كتبتاسم... وانت ما كنتيش كتبتاسم.",
    "كل ليلة كتلقى الكرسي تبدل بلاصتو. الليلة لقيتي عليه شي حد جالس."
]

CHALLENGES = [
    ("🧩 لغز", "شنو الحاجة اللي كتزاد كلما نقصتي منها؟", "الحفرة"),
    ("👻 تحدي", "كتب جملة رعب من 5 كلمات فقط.", None),
    ("🔎 لغز", "عندو عين وما كيشوفش، شنو هو؟", "الإبرة"),
    ("🧠 تحدي", "قول 3 كلمات كتفكرك بالرعب.", None),
    ("🕯️ لغز", "شنو اللي كيمشي بلا رجلين؟", "الوقت")
]

SHOP_ITEMS = {
    "ghost_badge": {"name": "👻 Ghost Badge", "price": 100},
    "shadow_title": {"name": "🌑 Shadow Title", "price": 200},
    "red_soul": {"name": "❤️ Red Soul", "price": 300},
    "night_crown": {"name": "👑 Night Crown", "price": 500},
}


# ------------------------- DATABASE -------------------------

async def setup_database():
    async with aiosqlite.connect(DATABASE) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                points INTEGER NOT NULL DEFAULT 0,
                xp INTEGER NOT NULL DEFAULT 0
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS daily_claims (
                user_id INTEGER NOT NULL,
                claim_date TEXT NOT NULL,
                PRIMARY KEY (user_id, claim_date)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS challenge_claims (
                user_id INTEGER NOT NULL,
                claim_date TEXT NOT NULL,
                PRIMARY KEY (user_id, claim_date)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS confession_posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS inventory (
                user_id INTEGER NOT NULL,
                item_id TEXT NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (user_id, item_id)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS duel_claims (
                user_id INTEGER NOT NULL,
                duel_date TEXT NOT NULL,
                PRIMARY KEY (user_id, duel_date)
            )
        """)
        await db.commit()


async def ensure_user(user_id: int):
    async with aiosqlite.connect(DATABASE) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users (user_id) VALUES (?)",
            (user_id,)
        )
        await db.commit()


async def add_rewards(user_id: int, points: int = 0, xp: int = 0):
    await ensure_user(user_id)
    async with aiosqlite.connect(DATABASE) as db:
        await db.execute(
            "UPDATE users SET points = points + ?, xp = xp + ? WHERE user_id = ?",
            (points, xp, user_id)
        )
        await db.commit()


async def get_user_stats(user_id: int):
    await ensure_user(user_id)
    async with aiosqlite.connect(DATABASE) as db:
        async with db.execute(
            "SELECT points, xp FROM users WHERE user_id = ?",
            (user_id,)
        ) as cursor:
            return await cursor.fetchone()


def level_from_xp(xp: int) -> int:
    return xp // 100 + 1


# ------------------------- BOT EVENTS -------------------------

@bot.event
async def setup_hook():
    await setup_database()
    synced = await bot.tree.sync()
    print(f"Synced {len(synced)} slash commands.")


@bot.event
async def on_ready():
    print("=" * 42)
    print(f"👻 GHOST BOT ONLINE: {bot.user}")
    print(f"Bot ID: {bot.user.id}")
    print("=" * 42)
    await bot.change_presence(
        activity=discord.Activity(
            type=discord.ActivityType.watching,
            name="The Unknown 👻"
        )
    )


# ------------------------- MAIN MENU -------------------------

@bot.tree.command(name="ghost", description="Open the Ghost BOT main menu")
async def ghost(interaction: discord.Interaction):
    embed = discord.Embed(
        title="👻 GHOST BOT",
        description="**The Unknown Is Watching You...**\nChoose a command and enter the darkness.",
        color=PURPLE
    )
    embed.add_field(name="🕯️ Secret", value="`/secret`", inline=True)
    embed.add_field(name="👤 Confession", value="`/confess`", inline=True)
    embed.add_field(name="🔪 Horror", value="`/horror`", inline=True)
    embed.add_field(name="🎯 Challenge", value="`/challenge`", inline=True)
    embed.add_field(name="💎 Points", value="`/points` `/daily`", inline=True)
    embed.add_field(name="🛒 Shop", value="`/shop` `/buy`", inline=True)
    embed.add_field(name="🏆 Ranking", value="`/rank` `/leaderboard`", inline=True)
    embed.add_field(name="⚔️ Duel", value="`/duel`", inline=True)
    embed.set_footer(text="Ghost BOT • Stay in the shadows")
    await interaction.response.send_message(embed=embed, ephemeral=True)


# ------------------------- SECRET MESSAGE -------------------------

@bot.tree.command(name="secret", description="Send an anonymous message to a member")
@app_commands.describe(member="The recipient", message="Your secret message")
async def secret(interaction: discord.Interaction, member: discord.Member, message: str):
    if interaction.guild is None:
        await interaction.response.send_message("استعمل الأمر داخل سيرفر.", ephemeral=True)
        return
    if member.bot or member.id == interaction.user.id:
        await interaction.response.send_message("اختار عضو آخر، ماشي بوت ولا راسك.", ephemeral=True)
        return
    if len(message) > 1500:
        await interaction.response.send_message("الرسالة طويلة بزاف (الحد 1500 حرف).", ephemeral=True)
        return

    embed = discord.Embed(
        title="👻 Anonymous Secret Message",
        description=message,
        color=PURPLE
    )
    embed.set_footer(text="Sent anonymously through Ghost BOT")
    try:
        await member.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
        await interaction.response.send_message("✅ الرسالة السرية ترسلات.", ephemeral=True)
    except discord.Forbidden:
        await interaction.response.send_message(
            "❌ العضو مسدود عليه استقبال الرسائل الخاصة من البوت.",
            ephemeral=True
        )


# ------------------------- ANONYMOUS CONFESSION -------------------------

@bot.tree.command(name="confess", description="Publish an anonymous confession")
@app_commands.describe(message="Write your confession")
async def confess(interaction: discord.Interaction, message: str):
    if interaction.guild is None:
        await interaction.response.send_message("استعمل الأمر داخل السيرفر.", ephemeral=True)
        return
    if not CONFESSION_CHANNEL_ID:
        await interaction.response.send_message(
            "❌ خاصك تضبط GHOST_CONFESSION_CHANNEL_ID فملف .env.",
            ephemeral=True
        )
        return
    if not message.strip() or len(message) > 1000:
        await interaction.response.send_message("الاعتراف خاصو يكون بين 1 و1000 حرف.", ephemeral=True)
        return

    channel = interaction.guild.get_channel(CONFESSION_CHANNEL_ID)
    if channel is None:
        try:
            channel = await interaction.guild.fetch_channel(CONFESSION_CHANNEL_ID)
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            channel = None

    if not isinstance(channel, discord.TextChannel):
        await interaction.response.send_message(
            "❌ قناة الاعترافات ما تلقاتش أو ماشي Text Channel.",
            ephemeral=True
        )
        return

    embed = discord.Embed(
        title="👤 Anonymous Confession",
        description=message,
        color=PURPLE,
        timestamp=datetime.now(timezone.utc)
    )
    embed.set_footer(text="Ghost BOT • Anonymous Confession")

    try:
        await channel.send(
            embed=embed,
            allowed_mentions=discord.AllowedMentions.none()
        )
        # We intentionally do not store the author's Discord ID.
        async with aiosqlite.connect(DATABASE) as db:
            await db.execute(
                "INSERT INTO confession_posts (guild_id, content, created_at) VALUES (?, ?, ?)",
                (interaction.guild.id, message, datetime.now(timezone.utc).isoformat())
            )
            await db.commit()

        await interaction.response.send_message("👻 الاعتراف تنشر بشكل مجهول.", ephemeral=True)
    except discord.Forbidden:
        await interaction.response.send_message(
            "❌ البوت ما عندوش صلاحية Send Messages وEmbed Links فالقناة.",
            ephemeral=True
        )


# ------------------------- DAILY REWARD -------------------------

@bot.tree.command(name="daily", description="Claim 20 Ghost Points once per day")
async def daily(interaction: discord.Interaction):
    today = datetime.now(timezone.utc).date().isoformat()
    await ensure_user(interaction.user.id)

    async with aiosqlite.connect(DATABASE) as db:
        cursor = await db.execute(
            "INSERT OR IGNORE INTO daily_claims (user_id, claim_date) VALUES (?, ?)",
            (interaction.user.id, today)
        )
        if cursor.rowcount == 0:
            await interaction.response.send_message(
                "👻 خديتي الجائزة اليومية ديالك. رجع غدا!",
                ephemeral=True
            )
            return
        await db.execute(
            "UPDATE users SET points = points + 20, xp = xp + 10 WHERE user_id = ?",
            (interaction.user.id,)
        )
        await db.commit()

    await interaction.response.send_message(
        "🎁 ربحتي **20 Ghost Points** و **10 XP**!",
        ephemeral=True
    )


# ------------------------- POINTS / PROFILE / RANK -------------------------

@bot.tree.command(name="points", description="Check your Ghost Points")
async def points(interaction: discord.Interaction):
    points_value, xp = await get_user_stats(interaction.user.id)
    await interaction.response.send_message(
        f"💎 عندك **{points_value} Ghost Points**.",
        ephemeral=True
    )


@bot.tree.command(name="profile", description="Show your Ghost profile")
@app_commands.describe(member="Member profile (optional)")
async def profile(interaction: discord.Interaction, member: discord.Member = None):
    target = member or interaction.user
    points_value, xp = await get_user_stats(target.id)
    level = level_from_xp(xp)

    embed = discord.Embed(
        title=f"👻 Ghost Profile — {target.display_name}",
        color=PURPLE
    )
    embed.set_thumbnail(url=target.display_avatar.url)
    embed.add_field(name="💎 Points", value=str(points_value), inline=True)
    embed.add_field(name="⭐ XP", value=str(xp), inline=True)
    embed.add_field(name="🏆 Level", value=str(level), inline=True)
    embed.add_field(name="Next level", value=f"{100 - (xp % 100)} XP", inline=True)
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="rank", description="Show your Ghost level and rank")
async def rank(interaction: discord.Interaction):
    points_value, xp = await get_user_stats(interaction.user.id)
    level = level_from_xp(xp)

    async with aiosqlite.connect(DATABASE) as db:
        async with db.execute(
            "SELECT COUNT(*) + 1 FROM users WHERE xp > ?",
            (xp,)
        ) as cursor:
            position = (await cursor.fetchone())[0]

    await interaction.response.send_message(
        f"🏆 {interaction.user.mention}\n"
        f"Level: **{level}** | XP: **{xp}**\n"
        f"Server-wide bot rank: **#{position}**\n"
        f"💎 Points: **{points_value}**",
        ephemeral=True
    )


@bot.tree.command(name="leaderboard", description="Show the top 10 Ghost members")
async def leaderboard(interaction: discord.Interaction):
    async with aiosqlite.connect(DATABASE) as db:
        async with db.execute(
            "SELECT user_id, points, xp FROM users ORDER BY xp DESC, points DESC LIMIT 10"
        ) as cursor:
            rows = await cursor.fetchall()

    embed = discord.Embed(title="🏆 Ghost Leaderboard", color=PURPLE)
    if not rows:
        embed.description = "مازال ما كاين حتى ترتيب."
    else:
        lines = []
        for index, (user_id, points_value, xp) in enumerate(rows, start=1):
            lines.append(
                f"**{index}.** <@{user_id}> — Level {level_from_xp(xp)} "
                f"• {xp} XP • 💎 {points_value}"
            )
        embed.description = "\n".join(lines)
    await interaction.response.send_message(embed=embed)


# ------------------------- HORROR GAME -------------------------

@bot.tree.command(name="horror", description="Get a random horror scene")
async def horror(interaction: discord.Interaction):
    story = random.choice(HORROR_STORIES)
    embed = discord.Embed(
        title="🔪 The Haunted Moment",
        description=story,
        color=discord.Color.dark_red()
    )
    embed.set_footer(text="Ghost BOT • Are you alone?")
    await interaction.response.send_message(embed=embed)


# ------------------------- DAILY CHALLENGE -------------------------

@bot.tree.command(name="challenge", description="Get today's challenge and claim its reward")
async def challenge(interaction: discord.Interaction):
    today = datetime.now(timezone.utc).date().isoformat()
    # Same daily challenge for all users on the same UTC date.
    index = datetime.now(timezone.utc).timetuple().tm_yday % len(CHALLENGES)
    category, question, answer = CHALLENGES[index]

    embed = discord.Embed(
        title=f"🎯 Daily Ghost Challenge — {category}",
        description=question,
        color=PURPLE
    )
    if answer:
        embed.add_field(name="Answer", value="حل اللغز وجاوب فالشات؛ الجواب ما غاديش يبان هنا.", inline=False)
    embed.set_footer(text="Use /claimchallenge after completing it.")
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="claimchallenge", description="Claim today's challenge reward once per day")
async def claimchallenge(interaction: discord.Interaction):
    today = datetime.now(timezone.utc).date().isoformat()
    await ensure_user(interaction.user.id)

    async with aiosqlite.connect(DATABASE) as db:
        cursor = await db.execute(
            "INSERT OR IGNORE INTO challenge_claims (user_id, claim_date) VALUES (?, ?)",
            (interaction.user.id, today)
        )
        if cursor.rowcount == 0:
            await interaction.response.send_message(
                "🎯 سبق ليك خديتي جائزة التحدي اليوم.",
                ephemeral=True
            )
            return
        await db.execute(
            "UPDATE users SET points = points + 30, xp = xp + 25 WHERE user_id = ?",
            (interaction.user.id,)
        )
        await db.commit()

    await interaction.response.send_message(
        "🎉 تسجلات المشاركة! ربحتي **30 Ghost Points** و **25 XP**.",
        ephemeral=True
    )


# ------------------------- SHOP / BUY -------------------------

@bot.tree.command(name="shop", description="View the Ghost Shop")
async def shop(interaction: discord.Interaction):
    embed = discord.Embed(
        title="🛒 Ghost Shop",
        description="استعمل `/buy` مع اسم السلعة باش تشريها.",
        color=PURPLE
    )
    for item_id, item in SHOP_ITEMS.items():
        embed.add_field(
            name=f"{item['name']} — {item['price']} points",
            value=f"Item ID: `{item_id}`",
            inline=False
        )
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="buy", description="Buy an item from the Ghost Shop")
@app_commands.describe(item_id="Use an item ID shown by /shop")
@app_commands.choices(item_id=[
    app_commands.Choice(name="Ghost Badge", value="ghost_badge"),
    app_commands.Choice(name="Shadow Title", value="shadow_title"),
    app_commands.Choice(name="Red Soul", value="red_soul"),
    app_commands.Choice(name="Night Crown", value="night_crown"),
])
async def buy(interaction: discord.Interaction, item_id: app_commands.Choice[str]):
    item = SHOP_ITEMS[item_id.value]
    await ensure_user(interaction.user.id)

    async with aiosqlite.connect(DATABASE) as db:
        async with db.execute(
            "SELECT points FROM users WHERE user_id = ?",
            (interaction.user.id,)
        ) as cursor:
            row = await cursor.fetchone()

        if row[0] < item["price"]:
            await interaction.response.send_message(
                f"❌ ما عندكش نقاط كافية. الثمن هو {item['price']} نقطة.",
                ephemeral=True
            )
            return

        await db.execute(
            "UPDATE users SET points = points - ? WHERE user_id = ?",
            (item["price"], interaction.user.id)
        )
        await db.execute(
            """
            INSERT INTO inventory (user_id, item_id, quantity)
            VALUES (?, ?, 1)
            ON CONFLICT(user_id, item_id)
            DO UPDATE SET quantity = quantity + 1
            """,
            (interaction.user.id, item_id.value)
        )
        await db.commit()

    await interaction.response.send_message(
        f"✅ شريتي **{item['name']}** بنجاح!",
        ephemeral=True
    )


# ------------------------- INVENTORY -------------------------

@bot.tree.command(name="inventory", description="View your purchased Ghost Shop items")
async def inventory(interaction: discord.Interaction):
    async with aiosqlite.connect(DATABASE) as db:
        async with db.execute(
            "SELECT item_id, quantity FROM inventory WHERE user_id = ? AND quantity > 0",
            (interaction.user.id,)
        ) as cursor:
            rows = await cursor.fetchall()

    embed = discord.Embed(title="🎒 Your Ghost Inventory", color=PURPLE)
    if not rows:
        embed.description = "المخزون ديالك خاوي. زور `/shop`."
    else:
        for item_id, quantity in rows:
            item = SHOP_ITEMS.get(item_id)
            if item:
                embed.add_field(
                    name=item["name"],
                    value=f"Quantity: {quantity}",
                    inline=False
                )
    await interaction.response.send_message(embed=embed, ephemeral=True)


# ------------------------- DUEL -------------------------

@bot.tree.command(name="duel", description="Challenge a member to a Ghost duel")
@app_commands.describe(member="Choose an opponent")
async def duel(interaction: discord.Interaction, member: discord.Member):
    if interaction.guild is None:
        await interaction.response.send_message("استعمل الأمر داخل السيرفر.", ephemeral=True)
        return
    if member.bot or member.id == interaction.user.id:
        await interaction.response.send_message("اختار عضو آخر.", ephemeral=True)
        return

    today = datetime.now(timezone.utc).date().isoformat()
    await ensure_user(interaction.user.id)
    await ensure_user(member.id)

    async with aiosqlite.connect(DATABASE) as db:
        for user_id in (interaction.user.id, member.id):
            cursor = await db.execute(
                "SELECT 1 FROM duel_claims WHERE user_id = ? AND duel_date = ?",
                (user_id, today)
            )
            if await cursor.fetchone():
                await interaction.response.send_message(
                    "⚔️ كل عضو يقدر يلعب Duel واحد فقط فالنهار.",
                    ephemeral=True
                )
                return

        winner = random.choice([interaction.user, member])
        loser = member if winner.id == interaction.user.id else interaction.user

        await db.execute(
            "INSERT INTO duel_claims (user_id, duel_date) VALUES (?, ?)",
            (interaction.user.id, today)
        )
        await db.execute(
            "INSERT INTO duel_claims (user_id, duel_date) VALUES (?, ?)",
            (member.id, today)
        )
        await db.execute(
            "UPDATE users SET points = points + 30, xp = xp + 20 WHERE user_id = ?",
            (winner.id,)
        )
        await db.execute(
            "UPDATE users SET points = points + 5, xp = xp + 5 WHERE user_id = ?",
            (loser.id,)
        )
        await db.commit()

    embed = discord.Embed(
        title="⚔️ Ghost Duel",
        description=(
            f"{interaction.user.mention} VS {member.mention}\n\n"
            f"👑 Winner: {winner.mention}\n"
            f"💎 Winner reward: 30 points + 20 XP\n"
            f"🕯️ Participation reward: 5 points + 5 XP"
        ),
        color=PURPLE
    )
    await interaction.response.send_message(embed=embed)


# ------------------------- RUN -------------------------

if __name__ == "__main__":
    if not TOKEN:
        raise RuntimeError(
            "DISCORD_TOKEN ما تلقاش. تأكد من ملف .env ومن load_dotenv()."
        )

    bot.run(TOKEN)
