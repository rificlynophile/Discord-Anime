"""
Hybrid API Client - Uses both Jikan and AniList for better data accuracy
"""
import aiohttp
import asyncio
import logging
import re
from typing import Dict, Optional, List

logger = logging.getLogger(__name__)

class HybridAnimeAPIClient:
    """Uses both Jikan and AniList APIs for most accurate anime data"""
    
    def __init__(self):
        self.session = None
        self.jikan_base = "https://api.jikan.moe/v4"
        self.anilist_base = "https://graphql.anilist.co"
        self._rate_limit_delay = 1.0
        self._last_request_time = 0
    
    async def _ensure_session(self):
        if not self.session or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                headers={'User-Agent': 'Discord Anime Bot v2.0'}
            )
    
    async def _rate_limit(self):
        current_time = asyncio.get_event_loop().time()
        time_since_last = current_time - self._last_request_time
        
        if time_since_last < self._rate_limit_delay:
            await asyncio.sleep(self._rate_limit_delay - time_since_last)
        
        self._last_request_time = asyncio.get_event_loop().time()
    
    async def search_anime(self, query: str, limit: int = 20) -> List[Dict]:
        """Search using Jikan first, then enhance with AniList data"""
        await self._ensure_session()
        await self._rate_limit()
        
        # Search with Jikan first
        jikan_results = await self._search_jikan(query, limit)
        
        # Enhance results with AniList data for better episode info
        enhanced_results = []
        for anime in jikan_results:
            try:
                # Try to get better episode data from AniList
                anilist_data = await self._get_anilist_episode_data(anime['title'])
                if anilist_data:
                    # Merge the data - prefer AniList episode info
                    anime['episodes'] = anilist_data.get('episodes') or anime.get('episodes')
                    anime['anilist_status'] = anilist_data.get('status')
                    
                enhanced_results.append(anime)
            except Exception as e:
                logger.debug(f"AniList enhancement failed for {anime.get('title', 'Unknown')}: {e}")
                enhanced_results.append(anime)
        
        return enhanced_results
    
    async def _search_jikan(self, query: str, limit: int) -> List[Dict]:
        """Search using Jikan API"""
        try:
            url = f"{self.jikan_base}/anime"
            params = {'q': query, 'limit': limit}
            
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    if 'data' in data:
                        return self._format_jikan_results(data['data'])
        except Exception as e:
            logger.error(f"Jikan search failed: {e}")
        
        return []
    
    async def _get_anilist_episode_data(self, title: str) -> Optional[Dict]:
        """Get better episode data from AniList"""
        try:
            # Clean title for better matching
            clean_title = re.sub(r'[^\w\s]', '', title).strip()
            
            query = """
            query ($search: String) {
                Media (search: $search, type: ANIME) {
                    title { romaji english }
                    episodes
                    status
                    nextAiringEpisode { 
                        episode 
                        airingAt
                    }
                    format
                }
            }
            """
            
            payload = {
                'query': query,
                'variables': {'search': clean_title}
            }
            
            async with self.session.post(
                self.anilist_base,
                json=payload,
                headers={'Content-Type': 'application/json'}
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    media = data.get('data', {}).get('Media')
                    if media:
                        episodes = media.get('episodes')
                        status = media.get('status')
                        next_ep = media.get('nextAiringEpisode', {}).get('episode')
                        
                        # Better episode handling
                        if episodes:
                            final_episodes = episodes
                        elif status == 'RELEASING' and next_ep:
                            final_episodes = f"Episode {next_ep - 1}+ (Ongoing)"
                        elif status == 'RELEASING':
                            final_episodes = "Ongoing"
                        elif status == 'FINISHED':
                            final_episodes = "Complete"
                        else:
                            final_episodes = None
                        
                        return {
                            'episodes': final_episodes,
                            'status': status,
                            'next_episode': next_ep
                        }
                        
        except Exception as e:
            logger.debug(f"AniList data fetch failed for {title}: {e}")
        
        return None
    
    def _format_jikan_results(self, data: List[Dict]) -> List[Dict]:
        """Format Jikan results to standard format"""
        results = []
        for anime in data:
            result = {
                'mal_id': anime.get('mal_id'),
                'title': anime.get('title', 'Unknown'),
                'title_english': anime.get('title_english'),
                'images': anime.get('images', {}),
                'synopsis': anime.get('synopsis', ''),
                'episodes': anime.get('episodes'),
                'status': anime.get('status', 'Unknown'),
                'score': anime.get('score', 0),
                'genres': anime.get('genres', []),
                'url': anime.get('url', ''),
                'year': anime.get('year')
            }
            results.append(result)
        
        return results
    
    async def get_anime_by_id(self, anime_id: int) -> Optional[Dict]:
        """Get anime details, enhanced with AniList data"""
        await self._ensure_session()
        await self._rate_limit()
        
        try:
            # Get from Jikan first
            url = f"{self.jikan_base}/anime/{anime_id}"
            async with self.session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    if 'data' in data:
                        anime_data = data['data']
                        
                        # Enhance with AniList
                        anilist_data = await self._get_anilist_episode_data(anime_data['title'])
                        if anilist_data:
                            anime_data['episodes'] = anilist_data.get('episodes') or anime_data.get('episodes')
                        
                        return anime_data
        except Exception as e:
            logger.error(f"Failed to get anime {anime_id}: {e}")
        
        return None
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()