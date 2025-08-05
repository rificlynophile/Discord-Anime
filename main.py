import discord
from discord.ext import commands
import logging
import os
import asyncio
from dotenv import load_dotenv
from bot.commands import setup_commands
import threading
import time

# Start web panel first
def start_web_panel():
    """Start the web panel in a separate thread"""
    time.sleep(2)  # Give bot time to start
    try:
        from web_panel import app
        app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)
    except Exception as e:
        logger.error(f"Failed to start web panel: {e}")

# Start web panel in background thread
web_thread = threading.Thread(target=start_web_panel, daemon=True)
web_thread.start()

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class AnimeBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        
        super().__init__(
            command_prefix='!',  # Not used for slash commands but required
            intents=intents,
            help_command=None
        )
    
    async def setup_hook(self):
        """Called when the bot is starting up"""
        logger.info("Setting up bot...")
        await setup_commands(self)
        
        # Sync commands globally (this may take up to 1 hour to propagate)
        try:
            synced = await self.tree.sync()
            logger.info(f"Synced {len(synced)} command(s)")
        except Exception as e:
            logger.error(f"Failed to sync commands: {e}")
        
        # Start episode tracking if webhook is configured
        webhook_url = os.getenv('DISCORD_WEBHOOK_URL')
        if webhook_url:
            logger.info("Starting episode tracking...")
            # Start tracking in background
            asyncio.create_task(self._start_episode_tracking())
        else:
            logger.warning("DISCORD_WEBHOOK_URL not set, episode tracking disabled")
    
    async def on_ready(self):
        """Called when the bot is ready"""
        logger.info(f'{self.user} has connected to Discord!')
        logger.info(f'Bot is in {len(self.guilds)} guilds')
        
        # Set bot status as online with activity
        activity = discord.Activity(
            type=discord.ActivityType.watching,
            name="anime with /search"
        )
        await self.change_presence(
            status=discord.Status.idle,
            activity=activity
        )
        logger.info("Bot status set to idle with activity")
    
    async def on_command_error(self, ctx, error):
        """Global error handler"""
        logger.error(f"Command error: {error}")
    
    async def _start_episode_tracking(self):
        """Start episode tracking in background"""
        try:
            # Wait a bit for cogs to be fully loaded
            await asyncio.sleep(2)
            
            # Get the episode tracker from the commands cog
            from bot.commands import AnimeCommands
            anime_commands = self.get_cog('AnimeCommands')
            if anime_commands and isinstance(anime_commands, AnimeCommands):
                # Start tracking with 30 minute intervals and auto-discovery enabled
                await anime_commands.episode_tracker.start_tracking(check_interval_minutes=30, auto_discover=True)
            else:
                logger.error("Could not find AnimeCommands cog or episode tracker")
        except Exception as e:
            logger.error(f"Error starting episode tracking: {e}")

def main():
    # Get bot token from environment
    token = os.getenv('DISCORD_BOT_TOKEN')
    if not token:
        logger.error("DISCORD_BOT_TOKEN not found in environment variables!")
        logger.error("Please set your Discord bot token in the environment or .env file")
        return
    
    # Create and run bot
    bot = AnimeBot()
    
    try:
        bot.run(token)
    except discord.LoginFailure:
        logger.error("Invalid bot token provided!")
    except Exception as e:
        logger.error(f"Failed to start bot: {e}")

if __name__ == "__main__":
    main()
