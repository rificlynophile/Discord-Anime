import aiohttp
import asyncio
import logging
from typing import Dict, Optional, List
import json
import re

logger = logging.getLogger(__name__)

class JikanAPIClient:
    """Client for interacting with the Jikan API (MyAnimeList unofficial API)"""
    
    BASE_URL = "https://api.jikan.moe/v4"
    
    def __init__(self):
        self.session = None
        self._rate_limit_delay = 1.0  # Jikan API rate limit: 1 request per second
        self._last_request_time = 0
    
    async def _ensure_session(self):
        """Ensure aiohttp session exists"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                headers={
                    'User-Agent': 'Discord Anime Bot v1.0'
                }
            )
    
    async def _rate_limit(self):
        """Implement rate limiting to respect Jikan API limits"""
        current_time = asyncio.get_event_loop().time()
        time_since_last = current_time - self._last_request_time
        
        if time_since_last < self._rate_limit_delay:
            sleep_time = self._rate_limit_delay - time_since_last
            await asyncio.sleep(sleep_time)
        
        self._last_request_time = asyncio.get_event_loop().time()
    
    async def _make_request(self, endpoint: str) -> Optional[Dict]:
        """Make a request to the Jikan API with rate limiting"""
        await self._ensure_session()
        await self._rate_limit()
        
        url = f"{self.BASE_URL}{endpoint}"
        
        try:
            logger.info(f"Making request to: {url}")
            if self.session is None:
                return None
            async with self.session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    return data
                elif response.status == 404:
                    logger.warning(f"Resource not found: {url}")
                    return None
                elif response.status == 429:
                    logger.warning("Rate limited by API, waiting...")
                    await asyncio.sleep(5)
                    return await self._make_request(endpoint)  # Retry once
                else:
                    logger.error(f"API request failed with status {response.status}")
                    return None
                    
        except asyncio.TimeoutError:
            logger.error(f"Request timeout for: {url}")
            return None
        except aiohttp.ClientError as e:
            logger.error(f"Client error for {url}: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error for {url}: {e}")
            return None
    
    async def search_anime(self, query: str, limit: int = 10) -> Optional[List[Dict]]:
        """Search for anime by title with improved accuracy"""
        if not query.strip():
            return None
        
        # URL encode the query
        import urllib.parse
        encoded_query = urllib.parse.quote(query)
        
        # First try: exact search without ordering for best relevance
        endpoint = f"/anime?q={encoded_query}&limit={limit * 2}"  # Get more results to rank
        
        data = await self._make_request(endpoint)
        if data and 'data' in data and data['data']:
            # Filter and sort results by title similarity
            results = self._rank_search_results(query.lower(), data['data'])
            if results:
                return results[:limit]
        
        # Fallback: try with different ordering if no good results
        fallback_strategies = [
            f"/anime?q={encoded_query}&limit={limit}&order_by=title&sort=asc",
            f"/anime?q={encoded_query}&limit={limit}&order_by=popularity&sort=asc"
        ]
        
        for endpoint in fallback_strategies:
            data = await self._make_request(endpoint)
            if data and 'data' in data and data['data']:
                results = self._rank_search_results(query.lower(), data['data'])
                if results:
                    return results[:limit]
                    
        return None
    
    async def search_anime_by_genre(self, genre: str, limit: int = 25) -> Optional[List[Dict]]:
        """Search for anime by genre using specific popular titles"""
        # Define popular anime by genre
        genre_anime_map = {
            'romance': [
                'Clannad', 'Toradora', 'Your Name', 'Kimi no Na wa', 'Ao Haru Ride', 
                'Kaichou wa Maid-sama', 'Kaguya-sama', 'Nisekoi', 'Golden Time',
                'Oregairu', 'Yahari Ore no Seishun', 'Lovely Complex', 'Bokura ga Ita',
                'Nana', 'Paradise Kiss', 'Fruits Basket', 'Ouran High School Host Club'
            ],
            'action': [
                'Attack on Titan', 'Demon Slayer', 'One Piece', 'Naruto', 'Dragon Ball',
                'My Hero Academia', 'Jujutsu Kaisen', 'Bleach', 'Hunter x Hunter',
                'Fullmetal Alchemist', 'One Punch Man', 'Mob Psycho'
            ],
            'comedy': [
                'Gintama', 'One Punch Man', 'Konosuba', 'Nichijou', 'Grand Blue',
                'Prison School', 'Daily Lives of High School Boys', 'Saiki K'
            ],
            'drama': [
                'Your Lie in April', 'A Silent Voice', 'Anohana', 'Clannad After Story',
                'March Comes in Like a Lion', 'Monster', 'Steins Gate'
            ],
            'fantasy': [
                'Spirited Away', 'Princess Mononoke', 'Howls Moving Castle', 'Re:Zero',
                'That Time I Got Reincarnated as a Slime', 'Overlord', 'Konosuba'
            ]
        }
        
        # Get anime titles for this genre
        anime_titles = genre_anime_map.get(genre.lower(), [])
        if not anime_titles:
            # Fallback to simple search
            return await self.search_anime(f"{genre} anime", limit)
        
        all_results = []
        
        # Search for each popular anime in this genre
        for title in anime_titles[:10]:  # Limit to first 10 to avoid too many requests
            results = await self.search_anime(title, limit=3)
            if results:
                # Only take the first result (most relevant)
                all_results.append(results[0])
        
        if all_results:
            # Remove duplicates by ID
            seen = set()
            unique_results = []
            for anime in all_results:
                anime_id = anime.get('mal_id')
                if anime_id and anime_id not in seen:
                    seen.add(anime_id)
                    unique_results.append(anime)
            
            return unique_results[:limit]
        
        return None
    
    def _rank_search_results(self, query: str, results: List[Dict]) -> List[Dict]:
        """Rank search results by title similarity to improve accuracy"""
        if not results:
            return []
        
        def similarity_score(anime):
            title = anime.get('title', '').lower()
            title_english = anime.get('title_english', '').lower() if anime.get('title_english') else ''
            title_japanese = anime.get('title_japanese', '').lower() if anime.get('title_japanese') else ''
            
            # Get all possible titles for this anime
            all_titles = [title]
            if title_english and title_english != title:
                all_titles.append(title_english)
            if title_japanese:
                all_titles.append(title_japanese)
            
            # Add alternative titles from the titles array if available
            if 'titles' in anime:
                for title_obj in anime['titles']:
                    alt_title = title_obj.get('title', '').lower()
                    if alt_title and alt_title not in all_titles:
                        all_titles.append(alt_title)
            
            # Calculate best similarity score
            best_score = 0
            for check_title in all_titles:
                if not check_title:
                    continue
                    
                # Clean up titles for comparison
                clean_title = check_title.strip()
                clean_query = query.strip()
                
                # Exact match gets highest score
                if clean_query == clean_title:
                    return 1000
                
                # Near exact match (ignoring case, punctuation differences)
                if clean_query.replace(' ', '').replace('-', '').replace(':', '') == clean_title.replace(' ', '').replace('-', '').replace(':', ''):
                    return 950
                
                # Check if all query words are in title
                query_words = clean_query.split()
                title_words = clean_title.split()
                
                if query_words and title_words:
                    # Count exact word matches
                    matching_words = 0
                    for q_word in query_words:
                        if any(q_word.lower() in t_word.lower() for t_word in title_words):
                            matching_words += 1
                    
                    # If all query words found in title, high score
                    if matching_words == len(query_words):
                        score = 800 + (len(clean_query) / len(clean_title)) * 100
                        best_score = max(best_score, score)
                        continue
                
                # Partial word matching
                if clean_query in clean_title:
                    score = 600 + (len(clean_query) / len(clean_title)) * 100
                elif clean_title in clean_query:
                    score = 500 + (len(clean_title) / len(clean_query)) * 100
                else:
                    # Word-by-word matching with lower scores
                    query_words = set(clean_query.split())
                    title_words = set(clean_title.split())
                    
                    if query_words and title_words:
                        common_words = query_words.intersection(title_words)
                        if common_words:
                            score = (len(common_words) / len(query_words)) * 300
                        else:
                            # Try partial word matching
                            partial_matches = 0
                            for q_word in query_words:
                                for t_word in title_words:
                                    if len(q_word) > 3 and q_word.lower() in t_word.lower():
                                        partial_matches += 1
                                        break
                            score = (partial_matches / len(query_words)) * 200
                    else:
                        score = 0
                
                best_score = max(best_score, score)
            
            return best_score
        
        # Sort by similarity score (highest first)
        ranked_results = sorted(results, key=similarity_score, reverse=True)
        return ranked_results
    
    async def get_anime_by_id(self, anime_id: int) -> Optional[Dict]:
        """Get detailed anime information by MAL ID"""
        endpoint = f"/anime/{anime_id}"
        
        data = await self._make_request(endpoint)
        if data and 'data' in data:
            return data['data']
        return None
    
    async def get_seasonal_anime(self, year: Optional[int] = None, season: Optional[str] = None) -> List[Dict]:
        """Get current seasonal anime that are currently airing"""
        try:
            # If no year/season specified, get current season
            if not year or not season:
                import datetime
                now = datetime.datetime.now()
                year = now.year
                month = now.month
                
                # Determine current season
                if month in [12, 1, 2]:
                    season = "winter"
                elif month in [3, 4, 5]:
                    season = "spring"
                elif month in [6, 7, 8]:
                    season = "summer"
                else:  # month in [9, 10, 11]
                    season = "fall"
            
            endpoint = f"/seasons/{year}/{season}"
            data = await self._make_request(endpoint)
            
            if not data or 'data' not in data:
                return []
            
            # Filter only currently airing anime
            airing_anime = []
            for anime in data['data']:
                status = anime.get('status', '').lower()
                if status == 'currently airing':
                    airing_anime.append(anime)
            
            logger.info(f"Found {len(airing_anime)} currently airing anime for {season} {year}")
            return airing_anime
            
        except Exception as e:
            logger.error(f"Error getting seasonal anime: {e}")
            return []

    async def close(self):
        """Close the aiohttp session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    def format_anime_info(self, anime_data: Dict) -> Dict:
        """Format anime data for Discord embed"""
        if not anime_data:
            return {}
        
        # Extract and format relevant information
        formatted = {
            'title': anime_data.get('title', 'Unknown Title'),
            'title_english': anime_data.get('title_english'),
            'title_japanese': anime_data.get('title_japanese'),
            'synopsis': anime_data.get('synopsis', 'No synopsis available.'),
            'score': anime_data.get('score'),
            'episodes': anime_data.get('episodes'),
            'duration': anime_data.get('duration'),
            'status': anime_data.get('status'),
            'rating': anime_data.get('rating'),
            'year': anime_data.get('year'),
            'season': anime_data.get('season'),
            'source': anime_data.get('source'),
            'mal_id': anime_data.get('mal_id'),
            'url': anime_data.get('url'),
            'image_url': anime_data.get('images', {}).get('jpg', {}).get('large_image_url'),
            'genres': [genre.get('name') for genre in anime_data.get('genres', [])],
            'studios': [studio.get('name') for studio in anime_data.get('studios', [])],
            'aired': anime_data.get('aired', {}).get('string'),
            'type': anime_data.get('type'),
            'rank': anime_data.get('rank'),
            'popularity': anime_data.get('popularity')
        }
        
        return formatted
