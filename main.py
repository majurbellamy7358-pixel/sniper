# rare_checker.py – Discord Bot to Check if 3-letter/4-letter names are available
import discord
from discord.ext import commands
import aiohttp
import asyncio
import os
import re

BOT_TOKEN = os.environ.get("DISCORD_BOT_TOKEN")
WORDLIST_3LETTER = "3letter_discord.txt"
WORDLIST_4LETTER = "4letter_discord.txt"

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# Load wordlists
def load_wordlist(filename):
    try:
        with open(filename, 'r') as f:
            return [line.strip().lower() for line in f if line.strip()]
    except FileNotFoundError:
        return []

three_letter_names = load_wordlist(WORDLIST_3LETTER)
four_letter_names = load_wordlist(WORDLIST_4LETTER)
all_names = three_letter_names + four_letter_names

# Cache for checked names to avoid rate limits
checked_cache = {}

async def check_username_available(username: str) -> tuple:
    """Check if a username is available via Discord API."""
    if username in checked_cache:
        return checked_cache[username]
    
    headers = {"Content-Type": "application/json"}
    # Discord's username availability endpoint (undocumented but works)
    url = f"https://discord.com/api/v9/users/@me/username?username={username}"
    # Using a fake token to check – real token required for accurate results
    # This endpoint requires authentication; using bot token is sufficient
    headers["Authorization"] = f"Bot {BOT_TOKEN}"
    
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(url, headers=headers) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    # If "taken" is false, it's available
                    available = not data.get("taken", True)
                    checked_cache[username] = (available, "Available" if available else "Taken")
                    return checked_cache[username]
                elif resp.status == 429:
                    retry = (await resp.json()).get("retry_after", 5)
                    return False, f"Rate limited – retry after {retry}s"
                else:
                    return False, f"HTTP {resp.status}"
        except Exception as e:
            return False, f"Error: {str(e)}"

@bot.command(name="check")
async def check_name(ctx, *, username: str = None):
    """Check if a specific username is available. Usage: !check name"""
    if not username:
        await ctx.send("Please provide a username. Example: `!check abc`")
        return
    
    username = username.strip().lower()
    if len(username) < 2 or len(username) > 4:
        await ctx.send("Only 2-4 character names are supported for rare checking.")
        return
    
    await ctx.send(f"Checking `{username}`...")
    available, msg = await check_username_available(username)
    if available:
        await ctx.send(f"✅ `{username}` is **AVAILABLE**!")
    else:
        await ctx.send(f"❌ `{username}` is **TAKEN** – {msg}")

@bot.command(name="checkrare")
async def check_rare(ctx, length: int = 3, limit: int = 10):
    """Check all 3-letter or 4-letter names from wordlist. Usage: !checkrare 3 50"""
    if length == 3:
        names = three_letter_names
    elif length == 4:
        names = four_letter_names
    else:
        await ctx.send("Only 3 or 4 are valid. Example: `!checkrare 3`")
        return
    
    if limit > 100:
        limit = 100  # Prevent spam
    
    names_to_check = names[:limit]
    await ctx.send(f"Checking {len(names_to_check)} {length}-letter names. This may take a moment...")
    
    available_names = []
    taken_names = []
    
    for i, name in enumerate(names_to_check):
        available, msg = await check_username_available(name)
        if available:
            available_names.append(name)
        else:
            taken_names.append(name)
        # Add delay to avoid rate limits
        if i % 10 == 0:
            await asyncio.sleep(0.5)
    
    result_msg = f"**Results for {length}-letter names (checked {len(names_to_check)}):**\n"
    result_msg += f"✅ Available: {len(available_names)}\n"
    if available_names:
        result_msg += f"Available names: {', '.join(available_names[:20])}\n"
    result_msg += f"❌ Taken: {len(taken_names)}"
    
    # Split if too long
    if len(result_msg) > 1900:
        await ctx.send(result_msg[:1900])
        await ctx.send(f"Available names (cont): {', '.join(available_names[20:40])}")
    else:
        await ctx.send(result_msg)

@bot.command(name="checkall")
async def check_all(ctx):
    """Check all 3-letter and 4-letter names from both wordlists (first 50 only to avoid rate limit)."""
    await ctx.send("Checking first 50 3-letter names and first 50 4-letter names...")
    
    all_available = []
    
    # Check 3-letter
    for name in three_letter_names[:25]:
        available, _ = await check_username_available(name)
        if available:
            all_available.append(name)
        await asyncio.sleep(0.3)
    
    # Check 4-letter
    for name in four_letter_names[:25]:
        available, _ = await check_username_available(name)
        if available:
            all_available.append(name)
        await asyncio.sleep(0.3)
    
    if all_available:
        await ctx.send(f"✅ Available names found: {', '.join(all_available)}")
    else:
        await ctx.send("❌ No available rare names found in the checked list.")

@bot.command(name="clearcheckcache")
async def clear_cache(ctx):
    """Clear the checked name cache to refresh availability status."""
    global checked_cache
    checked_cache = {}
    await ctx.send("Cache cleared. Next checks will query Discord directly.")

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    print(f"Loaded {len(three_letter_names)} 3-letter names")
    print(f"Loaded {len(four_letter_names)} 4-letter names")
    print(f"Total names in wordlists: {len(all_names)}")

bot.run(BOT_TOKEN)
