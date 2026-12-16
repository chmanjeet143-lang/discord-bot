import os
import time
import json
import discord
from discord.ext import commands, tasks
from flask import Flask
from threading import Thread
from datetime import datetime, timedelta

# 1. Flask server to keep bot alive 24/7
app = Flask("")


@app.route("/")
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
        print("========== DEBUG LOADER START ==========")
        print("Current working dir:", os.getcwd())
        print("Root files:", sorted(os.listdir(".")))

        cogs_dir = "./cogs"
        if not os.path.exists(cogs_dir):
            print("❌ './cogs' folder DOES NOT EXIST!")
            return

        files = sorted(os.listdir(cogs_dir))
        print("Files inside ./cogs:", files)

        for filename in files:
            if filename.endswith(".py") and not filename.startswith("_"):
                ext_name = f"cogs.{filename[:-3]}"
                try:
                    await self.load_extension(ext_name)
                    print(f"✅ LOADED: {ext_name}")
                except Exception as e:
                    print(f"❌ FAILED TO LOAD {ext_name} -> {type(e).__name__}: {e}")

        print("Loaded cogs keys:", list(self.cogs.keys()))
        print("=========== DEBUG LOADER END ===========")


bot = MyBot(command_prefix="&", intents=intents, case_insensitive=True)

# Default help command ko remove karte hain
bot.remove_command("help")


@bot.command(name="cogs")
async def debug_cogs(ctx):
    files = os.listdir("./cogs") if os.path.exists("./cogs") else ["NO_COGS_FOLDER"]
    loaded = list(bot.cogs.keys())
    await ctx.send(
        f"**Files in ./cogs:** `{files}`\n"
        f"**Loaded Cogs:** `{loaded}`"
    )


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
