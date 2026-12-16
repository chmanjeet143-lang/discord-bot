import os
import time
import json
import discord
from discord.ext import commands, tasks
from flask import Flask
from threading import Thread
from datetime import datetime, timedelta

# 1. Flask server to keep bot alive 24/7
app = Flask('')

@app.route('/')
def home():
    return "🤖 Moonlight Heaven is Alive and Running!"

def run():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

def keep_alive():
    t = Thread(target=run, daemon=True)
    t.start()

# 2. Bot Intents & Configuration
intents = discord.Intents.default()
intents.message_content = True
intents.guilds = True
intents.members = True
intents.voice_states = True

class MyBot(commands.Bot):
    async def setup_hook(self):
        cogs_dir = "./cogs"
        if not os.path.exists(cogs_dir):
            print("❌ './cogs' folder not found!")
            return

        cog_files = os.listdir(cogs_dir)
        print("📁 Cogs directory files:", cog_files)

        for filename in sorted(cog_files):
            if filename.endswith(".py") and not filename.startswith("_"):
                cog_name = f"cogs.{filename[:-3]}"
                try:
                    await self.load_extension(cog_name)
                    print(f"✅ Automatically Loaded Cog: {cog_name}")
                except Exception as e:
                    print(f"❌ Failed to load Cog {cog_name}: {e}")

bot = MyBot(command_prefix="&", intents=intents, case_insensitive=True)

# Default help command ko remove karte hain
bot.remove_command('help')

@bot.event
async def on_ready():
    print("-----------------------------------")
    print(f"Logged in as: {bot.user.name} (ID: {bot.user.id})")
    print("Moonlight Heaven Bot is 100% Online!")
    print("-----------------------------------")

# 3. Main Execution
if __name__ == "__main__":
    keep_alive()

    TOKEN = os.getenv("TOKEN")
    if not TOKEN:
        raise ValueError("TOKEN environment variable is missing!")
    bot.run(TOKEN)
