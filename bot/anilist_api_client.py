"""
Complete AniList API Client - Replace Jikan with more accurate data
"""
import aiohttp
import asyncio
import logging
import re
from typing import Dict, Optional, List, Any

logger = logging.getLogger(__name__)

class AniListAPIClient:
    """Primary API client using AniList GraphQL API for accurate anime data"""
    
    def __init__(self):
        self.base_url = "https://graphql.anilist.co"
        self.session = None
        # AniList has no strict rate limits like Jikan
        self._rate_limit_delay = 0.1  # Much faster than Jikan
        self._last_request_time = 0
    
    async def _ensure_session(self):
        if not self.session or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                headers={
                    'Content-Type': 'application/json',
                    'User-Agent': 'Discord Anime Bot v2.0 (AniList)'
                }
            )
    
    async def _rate_limit(self):
        current_time = asyncio.get_event_loop().time()
        time_since_last = current_time - self._last_request_time
        
        if time_since_last < self._rate_limit_delay:
            await asyncio.sleep(self._rate_limit_delay - time_since_last)
        
        self._last_request_time = asyncio.get_event_loop().time()
    
    async def _make_request(self, query: str, variables: Optional[Dict] = None) -> Optional[Dict]:
        """Make GraphQL request to AniList"""
        await self._ensure_session()
        await self._rate_limit()
        
        try:
            payload = {
                'query': query,
                'variables': variables or {}
            }
            
            logger.info(f"Making AniList request with variables: {variables}")
            
            if not self.session or self.session.closed:
                await self._ensure_session()
            
            if self.session:
                async with self.session.post(self.base_url, json=payload) as response:
                    if response.status == 200:
                        data = await response.json()
                        if 'errors' in data:
                            logger.error(f"AniList GraphQL errors: {data['errors']}")
                            return None
                        return data
                    else:
                        logger.error(f"AniList API error: {response.status}")
                        return None
                    
        except Exception as e:
            logger.error(f"AniList request failed: {e}")
            return None
    
    async def search_anime(self, query: str, limit: int = 20) -> List[Dict]:
        """Search anime using AniList with accurate episode data"""
        graphql_query = """
        query ($search: String, $perPage: Int) {
            Page(page: 1, perPage: $perPage) {
                media(search: $search, type: ANIME, sort: POPULARITY_DESC) {
                    id
                    idMal
                    title {
                        romaji
                        english
                        native
                    }
                    episodes
                    status
                    format
                    startDate {
                        year
                        month
                        day
                    }
                    endDate {
                        year
                        month  
                        day
                    }
                    coverImage {
                        large
                        medium
                    }
                    description
                    averageScore
                    genres
                    studios {
                        nodes {
                            name
                        }
                    }
                    siteUrl
                    nextAiringEpisode {
                        episode
                        airingAt
                        timeUntilAiring
                    }
                }
            }
        }
        """
        
        variables = {
            'search': query,
            'perPage': limit
        }
        
        response = await self._make_request(graphql_query, variables)
        if response and 'data' in response and response['data'] and response['data']['Page'] and response['data']['Page']['media']:
            return self._format_search_results(response['data']['Page']['media'])
        return []
    
    async def get_anime_by_id(self, anime_id: int, is_mal_id: bool = True) -> Optional[Dict]:
        """Get anime by ID - supports both MAL ID and AniList ID"""
        if is_mal_id:
            # Search by MAL ID
            graphql_query = """
            query ($malId: Int) {
                Media(idMal: $malId, type: ANIME) {
                    id
                    idMal
                    title {
                        romaji
                        english
                        native
                    }
                    episodes
                    status
                    format
                    startDate {
                        year
                        month
                        day
                    }
                    endDate {
                        year
                        month
                        day
                    }
                    coverImage {
                        large
                        medium
                    }
                    description
                    averageScore
                    genres
                    studios {
                        nodes {
                            name
                        }
                    }
                    siteUrl
                    nextAiringEpisode {
                        episode
                        airingAt
                        timeUntilAiring
                    }
                }
            }
            """
            variables = {'malId': anime_id}
        else:
            # Search by AniList ID
            graphql_query = """
            query ($id: Int) {
                Media(id: $id, type: ANIME) {
                    id
                    idMal
                    title {
                        romaji
                        english
                        native
                    }
                    episodes
                    status
                    format
                    startDate {
                        year
                        month
                        day
                    }
                    endDate {
                        year
                        month
                        day
                    }
                    coverImage {
                        large
                        medium
                    }
                    description
                    averageScore
                    genres
                    studios {
                        nodes {
                            name
                        }
                    }
                    siteUrl
                    nextAiringEpisode {
                        episode
                        airingAt
                        timeUntilAiring
                    }
                }
            }
            """
            variables = {'id': anime_id}
        
        response = await self._make_request(graphql_query, variables)
        if response and 'data' in response and response['data']['Media']:
            return self._format_anime_details(response['data']['Media'])
        return None
    
    async def get_seasonal_anime(self, year: Optional[int] = None, season: Optional[str] = None) -> List[Dict]:
        """Get seasonal anime from AniList"""
        if not year or not season:
            import datetime
            now = datetime.datetime.now()
            year = now.year
            month = now.month
            
            # Map month to AniList season
            if month in [1, 2, 3]:
                season = "WINTER"
            elif month in [4, 5, 6]:
                season = "SPRING"
            elif month in [7, 8, 9]:
                season = "SUMMER"
            else:
                season = "FALL"
        else:
            season = season.upper()
        
        graphql_query = """
        query ($year: Int, $season: MediaSeason) {
            Page(page: 1, perPage: 50) {
                media(season: $season, seasonYear: $year, type: ANIME, status: RELEASING, sort: POPULARITY_DESC) {
                    id
                    idMal
                    title {
                        romaji
                        english
                    }
                    episodes
                    status
                    averageScore
                    coverImage {
                        large
                        medium
                    }
                    nextAiringEpisode {
                        episode
                    }
                }
            }
        }
        """
        
        variables = {
            'year': year,
            'season': season
        }
        
        response = await self._make_request(graphql_query, variables)
        if response and 'data' in response and response['data'] and response['data']['Page'] and response['data']['Page']['media']:
            return self._format_search_results(response['data']['Page']['media'])
        return []
    
    def _format_search_results(self, media_list: List[Dict]) -> List[Dict]:
        """Format AniList results to our standard format"""
        results = []
        
        if not media_list or not isinstance(media_list, list):
            return results
        
        for media in media_list:
            if not media or not isinstance(media, dict):
                continue
                
            # Safely get title information
            title_data = media.get('title', {})
            if not title_data:
                continue
                
            title = title_data.get('romaji') or title_data.get('english') or 'Unknown'
            title_english = title_data.get('english')
            
            # Convert AniList status to readable format
            status_map = {
                'FINISHED': 'finished airing',
                'RELEASING': 'currently airing', 
                'NOT_YET_RELEASED': 'not yet aired',
                'CANCELLED': 'cancelled',
                'HIATUS': 'on hiatus'
            }
            
            status = status_map.get(media['status'], media['status'])
            
            # Handle episodes with AniList accuracy
            episodes = media.get('episodes')
            if episodes is None:
                if status == 'currently airing':
                    next_ep = media.get('nextAiringEpisode', {}).get('episode')
                    if next_ep:
                        episodes = f"Episode {next_ep - 1}+ (Ongoing)"
                    else:
                        episodes = "Ongoing"
                else:
                    episodes = "Unknown"
            
            # Get studio info safely
            studios = []
            studios_data = media.get('studios', {})
            if studios_data and studios_data.get('nodes'):
                studios = [studio.get('name', '') for studio in studios_data['nodes'][:2] if studio and studio.get('name')]
            
            # Get cover image safely
            cover_image = media.get('coverImage', {})
            image_url = ''
            if cover_image:
                image_url = cover_image.get('large') or cover_image.get('medium') or ''
            
            # Get start date safely
            start_date = media.get('startDate', {})
            year = start_date.get('year') if start_date else None
            
            # Get next episode safely
            next_airing = media.get('nextAiringEpisode', {})
            next_episode = next_airing.get('episode') if next_airing else None
            
            result = {
                'mal_id': media.get('idMal') or f"anilist_{media.get('id', 'unknown')}",
                'anilist_id': media.get('id'),
                'title': title,
                'title_english': title_english,
                'images': {
                    'jpg': {
                        'image_url': image_url
                    }
                },
                'synopsis': self._clean_description(media.get('description', '')),
                'episodes': episodes,
                'status': status,
                'score': (media.get('averageScore', 0) / 10) if media.get('averageScore') else 0,
                'genres': [{'name': genre} for genre in media.get('genres', []) if genre],
                'studios': studios,
                'url': media.get('siteUrl', ''),
                'year': year,
                'next_episode': next_episode
            }
            results.append(result)
            
        return results
    
    def _format_anime_details(self, media: Dict) -> Dict:
        """Format single anime details from AniList"""
        if not media:
            return {}
            
        title = media['title']['romaji'] or media['title']['english'] or 'Unknown'
        
        # Status conversion
        status_map = {
            'FINISHED': 'finished airing',
            'RELEASING': 'currently airing',
            'NOT_YET_RELEASED': 'not yet aired',
            'CANCELLED': 'cancelled',
            'HIATUS': 'on hiatus'
        }
        
        status = status_map.get(media['status'], media['status'])
        
        # Episode handling with AniList accuracy
        episodes = media.get('episodes')
        if episodes is None:
            if status == 'currently airing':
                next_ep = media.get('nextAiringEpisode', {}).get('episode')
                if next_ep:
                    episodes = f"Episode {next_ep - 1}+ (Ongoing)"
                else:
                    episodes = "Ongoing"
            else:
                episodes = "Unknown"
        
        return {
            'mal_id': media.get('idMal') or f"anilist_{media['id']}",
            'anilist_id': media['id'],
            'title': title,
            'title_english': media['title']['english'],
            'synopsis': self._clean_description(media.get('description', '')),
            'episodes': episodes,
            'status': status,
            'score': (media.get('averageScore', 0) / 10) if media.get('averageScore') else 0,
            'images': {
                'jpg': {
                    'image_url': media['coverImage']['large'] or media['coverImage']['medium']
                }
            },
            'genres': [{'name': genre} for genre in media.get('genres', [])],
            'studios': [studio['name'] for studio in media.get('studios', {}).get('nodes', [])],
            'url': media.get('siteUrl', ''),
            'year': media.get('startDate', {}).get('year'),
            'next_episode': media.get('nextAiringEpisode', {}).get('episode'),
            'format': media.get('format', 'TV')
        }
    
    def _clean_description(self, description: str) -> str:
        """Clean HTML tags from AniList descriptions"""
        if not description:
            return ''
        
        # Remove HTML tags
        import re
        clean_desc = re.sub(r'<[^>]+>', '', description)
        # Replace HTML entities
        clean_desc = clean_desc.replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')
        return clean_desc.strip()
    
    def format_anime_info(self, anime_data: Dict) -> Dict:
        """Format anime data for compatibility with existing code"""
        return {
            'title': anime_data.get('title', 'Unknown'),
            'title_english': anime_data.get('title_english'),
            'synopsis': anime_data.get('synopsis', ''),
            'episodes': anime_data.get('episodes'),
            'status': anime_data.get('status', 'Unknown'),
            'score': anime_data.get('score', 0),
            'image_url': anime_data.get('images', {}).get('jpg', {}).get('image_url'),
            'genres': [g.get('name', '') for g in anime_data.get('genres', [])],
            'url': anime_data.get('url', ''),
            'year': anime_data.get('year'),
            'mal_id': anime_data.get('mal_id'),
            'anilist_id': anime_data.get('anilist_id')
        }
    
    async def search_by_genre(self, genre: str, min_score: float = 7.0, limit: int = 20) -> List[Dict]:
        """Search anime by specific genre with score filtering"""
        # Normalize genre name for AniList
        genre_map = {
            'romance': 'Romance',
            'action': 'Action', 
            'comedy': 'Comedy',
            'drama': 'Drama',
            'fantasy': 'Fantasy',
            'slice of life': 'Slice of Life',
            'supernatural': 'Supernatural',
            'thriller': 'Thriller',
            'horror': 'Horror',
            'mystery': 'Mystery',
            'sci-fi': 'Sci-Fi',
            'adventure': 'Adventure',
            'sports': 'Sports',
            'music': 'Music',
            'school': 'School',
            'ecchi': 'Ecchi',
            'harem': 'Harem',
            'mecha': 'Mecha',
            'military': 'Military',
            'psychological': 'Psychological'
        }
        
        normalized_genre = genre_map.get(genre.lower(), genre.title())
        
        graphql_query = """
        query ($genre: String, $minScore: Int, $perPage: Int) {
            Page(page: 1, perPage: $perPage) {
                media(genre_in: [$genre], type: ANIME, sort: SCORE_DESC, averageScore_greater: $minScore, format_not_in: [MUSIC]) {
                    id
                    idMal
                    title {
                        romaji
                        english
                        native
                    }
                    episodes
                    status
                    format
                    averageScore
                    genres
                    startDate {
                        year
                        month
                        day
                    }
                    coverImage {
                        large
                        medium
                    }
                    description
                    siteUrl
                    nextAiringEpisode {
                        episode
                        airingAt
                        timeUntilAiring
                    }
                }
            }
        }
        """
        
        variables = {
            'genre': normalized_genre,
            'minScore': int(min_score * 10),  # AniList uses 1-100 scale
            'perPage': limit
        }
        
        response = await self._make_request(graphql_query, variables)
        if response and 'data' in response and response['data'] and response['data']['Page'] and response['data']['Page']['media']:
            return self._format_search_results(response['data']['Page']['media'])
        return []
    
    async def get_top_rated_anime(self, min_score: float = 8.0, limit: int = 20) -> List[Dict]:
        """Get top rated anime with minimum score"""
        graphql_query = """
        query ($minScore: Int, $perPage: Int) {
            Page(page: 1, perPage: $perPage) {
                media(type: ANIME, sort: SCORE_DESC, averageScore_greater: $minScore, format_not_in: [MUSIC]) {
                    id
                    idMal
                    title {
                        romaji
                        english
                        native
                    }
                    episodes
                    status
                    format
                    averageScore
                    genres
                    startDate {
                        year
                        month
                        day
                    }
                    coverImage {
                        large
                        medium
                    }
                    description
                    siteUrl
                }
            }
        }
        """
        
        variables = {
            'minScore': int(min_score * 10),  # AniList uses 1-100 scale
            'perPage': limit
        }
        
        response = await self._make_request(graphql_query, variables)
        if response and 'data' in response and response['data'] and response['data']['Page'] and response['data']['Page']['media']:
            return self._format_search_results(response['data']['Page']['media'])
        return []

    async def get_airing_schedule(self, anime_id: int, is_mal_id: bool = True) -> Optional[Dict]:
        """Get detailed airing schedule for anime including next episode info"""
        if is_mal_id:
            graphql_query = """
            query ($malId: Int) {
                Media(idMal: $malId, type: ANIME) {
                    id
                    idMal
                    title {
                        romaji
                        english
                    }
                    episodes
                    status
                    airingSchedule(notYetAired: false, sort: EPISODE_DESC, perPage: 1) {
                        nodes {
                            episode
                            airingAt
                        }
                    }
                    nextAiringEpisode {
                        episode
                        airingAt
                        timeUntilAiring
                    }
                }
            }
            """
            variables = {'malId': anime_id}
        else:
            graphql_query = """
            query ($id: Int) {
                Media(id: $id, type: ANIME) {
                    id
                    idMal
                    title {
                        romaji
                        english
                    }
                    episodes
                    status
                    airingSchedule(notYetAired: false, sort: EPISODE_DESC, perPage: 1) {
                        nodes {
                            episode
                            airingAt
                        }
                    }
                    nextAiringEpisode {
                        episode
                        airingAt
                        timeUntilAiring
                    }
                }
            }
            """
            variables = {'id': anime_id}

        response = await self._make_request(graphql_query, variables)
        if response and 'data' in response and response['data']['Media']:
            return self._format_airing_info(response['data']['Media'])
        return None

    def _format_airing_info(self, media_data: Dict) -> Dict:
        """Format airing schedule information with accurate episode tracking"""
        from datetime import datetime, timezone
        import time
        
        # Get current episode from latest aired episode that has already aired
        current_episode = 0
        current_time = int(time.time())
        
        # Method 1: Check airing schedule for episodes that have aired
        if media_data.get('airingSchedule', {}).get('nodes'):
            latest_aired = media_data['airingSchedule']['nodes'][0]
            if latest_aired['airingAt'] <= current_time:
                current_episode = latest_aired['episode']
        
        # Method 2: Use next episode info for more accurate count
        if media_data.get('nextAiringEpisode'):
            next_ep_num = media_data['nextAiringEpisode']['episode']
            if next_ep_num > 1:
                estimated_current = next_ep_num - 1
                current_episode = max(current_episode, estimated_current)
        
        # Method 3: For finished anime
        if media_data.get('status') == 'FINISHED' and media_data.get('episodes'):
            current_episode = media_data['episodes']
        
        # Get next episode info
        next_airing = media_data.get('nextAiringEpisode')
        next_episode_info = None
        
        if next_airing:
            # Convert Unix timestamp to datetime
            airing_at = datetime.fromtimestamp(next_airing['airingAt'], tz=timezone.utc)
            time_until = next_airing.get('timeUntilAiring', 0)
            
            # Calculate days, hours, minutes
            days = time_until // 86400
            hours = (time_until % 86400) // 3600
            minutes = (time_until % 3600) // 60
            
            next_episode_info = {
                'episode': next_airing['episode'],
                'airing_at': airing_at.isoformat(),
                'time_until_airing': time_until,
                'countdown': {
                    'days': days,
                    'hours': hours,
                    'minutes': minutes
                }
            }
        
        return {
            'id': media_data.get('id'),
            'mal_id': media_data.get('idMal'),
            'title': media_data.get('title', {}).get('romaji', 'Unknown'),
            'title_english': media_data.get('title', {}).get('english'),
            'episodes': media_data.get('episodes'),
            'status': media_data.get('status'),
            'current_episode': current_episode,
            'next_episode': next_episode_info
        }

    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()