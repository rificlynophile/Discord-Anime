import asyncio
import aiohttp
import logging
from typing import Dict, List, Optional, Set
from datetime import datetime, timedelta
import json
import os
from .api_client import JikanAPIClient

logger = logging.getLogger(__name__)

class EpisodeTracker:
    """Tracks anime episodes and sends webhook notifications for new releases"""
    
    def __init__(self, webhook_url: Optional[str] = None, anilist_client=None):
        self.webhook_url = webhook_url or os.getenv('DISCORD_WEBHOOK_URL')
        self.jikan_client = JikanAPIClient()
        self.anilist_client = anilist_client  # Use AniList for episode tracking
        self.tracked_anime: Dict[int, Dict] = {}  # mal_id -> anime_info
        self.last_episodes: Dict[int, int] = {}  # mal_id -> last_episode_count
        self.session = None
        self.tracking_active = False
        
        # Load tracked anime from file if exists
        self.load_tracked_anime()
    
    async def _ensure_session(self):
        """Ensure aiohttp session exists"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
    
    def load_tracked_anime(self):
        """Load tracked anime from JSON file"""
        try:
            if os.path.exists('tracked_anime.json'):
                with open('tracked_anime.json', 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.tracked_anime = data.get('tracked_anime', {})
                    self.last_episodes = data.get('last_episodes', {})
                    # Convert string keys back to int
                    self.tracked_anime = {int(k): v for k, v in self.tracked_anime.items()}
                    self.last_episodes = {int(k): v for k, v in self.last_episodes.items()}
                logger.info(f"Loaded {len(self.tracked_anime)} tracked anime")
        except Exception as e:
            logger.error(f"Error loading tracked anime: {e}")
    
    def save_tracked_anime(self):
        """Save tracked anime to JSON file"""
        try:
            data = {
                'tracked_anime': self.tracked_anime,
                'last_episodes': self.last_episodes
            }
            with open('tracked_anime.json', 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            logger.info("Saved tracked anime data")
        except Exception as e:
            logger.error(f"Error saving tracked anime: {e}")
    
    async def add_anime_to_track(self, anime_id: int, force_add: bool = False) -> bool:
        """Add anime to tracking list"""
        try:
            # Get anime info from API
            anime_data = await self.jikan_client.get_anime_by_id(anime_id)
            if not anime_data:
                return False
            
            # Only track ongoing anime (unless forced from dashboard)
            status = anime_data.get('status', '').lower()
            if not force_add and status not in ['currently airing', 'not yet aired']:
                logger.warning(f"Anime {anime_id} is not currently airing, status: {status}")
                return False
            
            self.tracked_anime[anime_id] = {
                'title': anime_data.get('title', 'Unknown'),
                'title_english': anime_data.get('title_english'),
                'status': anime_data.get('status'),
                'episodes': anime_data.get('episodes'),
                'aired_from': anime_data.get('aired', {}).get('from'),
                'image_url': anime_data.get('images', {}).get('jpg', {}).get('large_image_url'),
                'url': anime_data.get('url'),
                'added_date': datetime.now().isoformat()
            }
            
            # Set realistic episode count based on aired episodes, not total
            # For currently airing anime, try to get actual released episodes
            if status in ['currently airing']:
                # Try to get actual released episodes from episodes API
                released_episodes = await self._get_current_episode_count(anime_id)
                if released_episodes > 0:
                    self.last_episodes[anime_id] = released_episodes
                else:
                    # Fallback: assume 1-3 episodes released for new anime
                    self.last_episodes[anime_id] = 1
            else:
                # For completed anime, use total episodes
                self.last_episodes[anime_id] = anime_data.get('episodes') or 0
            
            self.save_tracked_anime()
            logger.info(f"Added anime to tracking: {anime_data.get('title')} (ID: {anime_id})")
            return True
            
        except Exception as e:
            logger.error(f"Error adding anime {anime_id} to tracking: {e}")
            return False
    
    async def remove_anime_from_track(self, anime_id: int) -> bool:
        """Remove anime from tracking list"""
        if anime_id in self.tracked_anime:
            anime_title = self.tracked_anime[anime_id].get('title', 'Unknown')
            del self.tracked_anime[anime_id]
            if anime_id in self.last_episodes:
                del self.last_episodes[anime_id]
            self.save_tracked_anime()
            logger.info(f"Removed anime from tracking: {anime_title} (ID: {anime_id})")
            return True
        return False
    
    async def _get_current_episode_count(self, anime_id: int) -> int:
        """Try to get current episode count for ongoing anime"""
        try:
            # Get anime statistics or episodes list
            endpoint = f"/anime/{anime_id}/episodes"
            data = await self.jikan_client._make_request(endpoint)
            if data and 'data' in data:
                return len(data['data'])
            return 0
        except Exception as e:
            logger.error(f"Error getting episode count for {anime_id}: {e}")
            return 0
    
    async def check_for_new_episodes(self):
        """Check all tracked anime for new episodes"""
        if not self.tracked_anime:
            return
        
        logger.info(f"Checking {len(self.tracked_anime)} tracked anime for new episodes...")
        
        for anime_id, anime_info in self.tracked_anime.items():
            try:
                # Skip if not currently airing
                status = anime_info.get('status', '').lower()
                if 'airing' not in status:
                    continue
                
                # Use AniList for real-time episode tracking, Jikan as fallback
                current_released_episodes = 0
                if self.anilist_client:
                    try:
                        airing_info = await self.anilist_client.get_airing_schedule(anime_id, is_mal_id=True)
                        if airing_info and 'current_episode' in airing_info:
                            current_released_episodes = airing_info['current_episode']
                            logger.info(f"AniList: {anime_info['title']} has {current_released_episodes} episodes aired")
                        else:
                            logger.info(f"AniList: No airing info for {anime_info['title']}, using Jikan fallback")
                            current_released_episodes = await self._get_current_episode_count(anime_id)
                    except Exception as e:
                        logger.error(f"AniList error for {anime_id}: {e}, using Jikan fallback")
                        current_released_episodes = await self._get_current_episode_count(anime_id)
                else:
                    current_released_episodes = await self._get_current_episode_count(anime_id)
                
                logger.info(f"Checking {anime_info['title']}: Current episodes = {current_released_episodes}")
                
                last_episode_count = self.last_episodes.get(anime_id, 0)
                
                # Only fix data for seasonal anime, not long-running series
                # Long-running series like One Piece should keep their actual episode count
                is_long_running = anime_info.get('title', '').lower() in ['one piece', 'naruto', 'boruto', 'dragon ball', 'detective conan'] or current_released_episodes > 200
                
                if not is_long_running and last_episode_count > 50 and current_released_episodes < 20:
                    logger.info(f"Fixing seasonal anime {anime_info['title']}: {last_episode_count} -> {current_released_episodes} episodes")
                    last_episode_count = 0
                    self.last_episodes[anime_id] = 0
                
                # Check if there are new episodes
                if current_released_episodes > last_episode_count:
                    new_episodes = current_released_episodes - last_episode_count
                    logger.info(f"New episodes detected for {anime_info['title']}: Episode {current_released_episodes} (was {last_episode_count})")
                    
                    # Send webhook notification
                    await self._send_episode_notification(anime_id, anime_info, new_episodes, current_released_episodes)
                    
                    # Update last episode count
                    self.last_episodes[anime_id] = current_released_episodes
                    self.save_tracked_anime()
                else:
                    # Log current status for debugging
                    logger.info(f"{anime_info['title']}: {current_released_episodes} episodes (stored: {last_episode_count}, no change)")
                
                # Update anime info periodically
                if anime_id % 5 == 0:  # Update every 5th anime to avoid too many requests
                    anime_data = await self.jikan_client.get_anime_by_id(anime_id)
                    if anime_data:
                        self.tracked_anime[anime_id].update({
                            'status': anime_data.get('status'),
                            'episodes': anime_data.get('episodes')
                        })
                
                        # Remove completed anime from tracking
                        if anime_data.get('status', '').lower() == 'finished airing':
                            logger.info(f"Anime {anime_info['title']} has finished airing, removing from tracking")
                            self.remove_anime_from_track(anime_id)
                
            except Exception as e:
                logger.error(f"Error checking episodes for anime {anime_id}: {e}")
            
            # Rate limiting between requests
            await asyncio.sleep(2)
    
    async def _send_episode_notification(self, anime_id: int, anime_info: Dict, new_episodes: int, total_episodes: int):
        """Send webhook notification for new episode"""
        if not self.webhook_url:
            logger.warning("No webhook URL configured for episode notifications")
            return
        
        try:
            await self._ensure_session()
            
            title = anime_info.get('title', 'Unknown Anime')
            title_english = anime_info.get('title_english')
            
            # Create embed for Discord webhook
            embed = {
                "title": f"🆕 Episode Baru Tersedia!",
                "description": f"**{title}**",
                "color": 0x00ff00,  # Green color
                "fields": [
                    {
                        "name": "📺 Episode",
                        "value": f"Episode {total_episodes}" if new_episodes == 1 else f"{new_episodes} episode baru (Total: {total_episodes})",
                        "inline": True
                    },
                    {
                        "name": "🔗 MyAnimeList",
                        "value": f"[Lihat di MAL]({anime_info.get('url', '#')})",
                        "inline": True
                    }
                ],
                "timestamp": datetime.now().isoformat(),
                "footer": {
                    "text": "Anime Episode Tracker"
                }
            }
            
            # Add English title if available
            if title_english and title_english != title:
                embed["fields"].insert(0, {
                    "name": "🇺🇸 English Title",
                    "value": title_english,
                    "inline": False
                })
            
            # Add image if available
            if anime_info.get('image_url'):
                embed["thumbnail"] = {"url": anime_info['image_url']}
            
            payload = {
                "embeds": [embed],
                "username": "Anime Episode Tracker"
            }
            
            if self.session:
                async with self.session.post(self.webhook_url, json=payload) as response:
                    if response.status == 204:
                        logger.info(f"Successfully sent episode notification for {title}")
                    else:
                        logger.error(f"Failed to send webhook notification: {response.status}")
                        
        except Exception as e:
            logger.error(f"Error sending episode notification: {e}")
    
    def remove_anime_from_track(self, anime_id: int) -> bool:
        """Remove anime from tracking list"""
        try:
            if anime_id in self.tracked_anime:
                del self.tracked_anime[anime_id]
                if anime_id in self.last_episodes:
                    del self.last_episodes[anime_id]
                self.save_tracked_anime()
                logger.info(f"Removed anime {anime_id} from tracking")
                return True
            return False
        except Exception as e:
            logger.error(f"Error removing anime from track: {e}")
            return False
    
    async def auto_discover_seasonal_anime(self) -> int:
        """Auto-discover and add currently airing seasonal anime to tracking"""
        try:
            seasonal_anime = await self.jikan_client.get_seasonal_anime()
            added_count = 0
            
            for anime in seasonal_anime:
                anime_id = anime.get('mal_id')
                if not anime_id or anime_id in self.tracked_anime:
                    continue
                
                # Filter by minimum score/popularity to avoid adding every anime
                score = anime.get('score') or 0
                popularity = anime.get('popularity') or 999999
                
                # Only add popular/highly rated anime (customizable criteria)
                if score >= 6.5 or popularity <= 1000:
                    success = await self.add_anime_to_track(anime_id)
                    if success:
                        added_count += 1
                        logger.info(f"Auto-added to tracking: {anime.get('title', 'Unknown')}")
                        # Rate limit to avoid overwhelming the API
                        await asyncio.sleep(2)
            
            logger.info(f"Auto-discovery completed: {added_count} anime added to tracking")
            return added_count
            
        except Exception as e:
            logger.error(f"Error in auto-discovery: {e}")
            return 0

    async def start_tracking(self, check_interval_minutes: int = 30, auto_discover: bool = True):
        """Start the episode tracking loop"""
        if self.tracking_active:
            logger.warning("Episode tracking is already active")
            return
        
        self.tracking_active = True
        logger.info(f"Starting episode tracking with {check_interval_minutes} minute intervals")
        
        # Run auto-discovery on startup if enabled
        if auto_discover:
            logger.info("Running initial auto-discovery of seasonal anime...")
            await self.auto_discover_seasonal_anime()
        
        while self.tracking_active:
            try:
                await self.check_for_new_episodes()
                
                # Run auto-discovery every 24 hours (if interval allows)
                current_hour = datetime.now().hour
                if auto_discover and current_hour == 12 and check_interval_minutes <= 60:  # Run at noon
                    logger.info("Running daily auto-discovery...")
                    await self.auto_discover_seasonal_anime()
                
                await asyncio.sleep(check_interval_minutes * 60)  # Convert to seconds
            except Exception as e:
                logger.error(f"Error in tracking loop: {e}")
                await asyncio.sleep(60)  # Wait 1 minute before retrying
    
    def stop_tracking(self):
        """Stop the episode tracking loop"""
        self.tracking_active = False
        logger.info("Stopped episode tracking")
    
    async def close(self):
        """Clean up resources"""
        self.stop_tracking()
        if self.session and not self.session.closed:
            await self.session.close()
        await self.jikan_client.close()
    
    def get_tracked_anime(self) -> Dict[int, Dict]:
        """Get list of currently tracked anime"""
        return self.tracked_anime.copy()