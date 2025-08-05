"""
AniList API Client - Better alternative to Jikan with more accurate episode data
"""
import aiohttp
import asyncio
import logging

logger = logging.getLogger(__name__)

class AniListAPIClient:
    def __init__(self):
        self.base_url = "https://graphql.anilist.co"
        self.session = None
        
    async def _ensure_session(self):
        if not self.session or self.session.closed:
            self.session = aiohttp.ClientSession()
    
    async def close(self):
        if self.session:
            await self.session.close()
            
    async def _make_request(self, query, variables=None):
        """Make GraphQL request to AniList API"""
        await self._ensure_session()
        
        try:
            payload = {
                'query': query,
                'variables': variables or {}
            }
            
            async with self.session.post(
                self.base_url,
                json=payload,
                headers={'Content-Type': 'application/json'}
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    return data
                else:
                    logger.error(f"AniList API error: {response.status}")
                    return None
                    
        except Exception as e:
            logger.error(f"AniList request failed: {e}")
            return None
    
    async def search_anime(self, title, limit=20):
        """Search for anime using AniList API"""
        query = """
        query ($search: String, $perPage: Int) {
            Page(page: 1, perPage: $perPage) {
                media(search: $search, type: ANIME) {
                    id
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
                    coverImage {
                        large
                        medium
                    }
                    description
                    averageScore
                    genres
                    siteUrl
                }
            }
        }
        """
        
        variables = {
            'search': title,
            'perPage': limit
        }
        
        response = await self._make_request(query, variables)
        if response and 'data' in response:
            return self._format_search_results(response['data']['Page']['media'])
        return []
    
    async def get_anime_details(self, anime_id):
        """Get detailed anime information by AniList ID"""
        query = """
        query ($id: Int) {
            Media(id: $id, type: ANIME) {
                id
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
                }
            }
        }
        """
        
        variables = {'id': anime_id}
        response = await self._make_request(query, variables)
        
        if response and 'data' in response:
            return self._format_anime_details(response['data']['Media'])
        return None
    
    def _format_search_results(self, media_list):
        """Format AniList search results to match our expected format"""
        results = []
        
        for media in media_list:
            # Get the best title
            title = media['title']['romaji']
            title_english = media['title']['english']
            
            # Convert AniList status to our format
            status_map = {
                'FINISHED': 'Finished Airing',
                'RELEASING': 'Currently Airing', 
                'NOT_YET_RELEASED': 'Not yet aired',
                'CANCELLED': 'Cancelled',
                'HIATUS': 'On Hiatus'
            }
            
            status = status_map.get(media['status'], media['status'])
            
            # Handle episodes - AniList usually has accurate counts
            episodes = media.get('episodes')
            if episodes is None:
                if status == 'Currently Airing':
                    episodes = "Ongoing"
                else:
                    episodes = "Unknown"
            
            result = {
                'mal_id': f"anilist_{media['id']}",  # Use AniList ID with prefix
                'title': title,
                'title_english': title_english,
                'images': {
                    'jpg': {
                        'image_url': media['coverImage']['large'] or media['coverImage']['medium']
                    }
                },
                'synopsis': media.get('description', '').replace('<br>', '\n') if media.get('description') else '',
                'episodes': episodes,
                'status': status,
                'score': media.get('averageScore', 0) / 10 if media.get('averageScore') else 0,
                'genres': [{'name': genre} for genre in media.get('genres', [])],
                'url': media.get('siteUrl', ''),
                'year': media['startDate']['year'] if media.get('startDate', {}).get('year') else None
            }
            results.append(result)
            
        return results
    
    def format_anime_info(self, media):
        """Format anime info to standard format - alias for _format_search_results"""
        if isinstance(media, list):
            return self._format_search_results(media)
        else:
            return self._format_anime_details(media)
    
    def _format_anime_details(self, media):
        """Format detailed anime info from AniList"""
        if not media:
            return None
            
        # Convert status
        status_map = {
            'FINISHED': 'Finished Airing',
            'RELEASING': 'Currently Airing',
            'NOT_YET_RELEASED': 'Not yet aired',
            'CANCELLED': 'Cancelled',
            'HIATUS': 'On Hiatus'
        }
        
        status = status_map.get(media['status'], media['status'])
        
        # Handle episodes with better accuracy
        episodes = media.get('episodes')
        if episodes is None:
            if status == 'Currently Airing' and media.get('nextAiringEpisode'):
                # If it's airing and has next episode info, use that
                episodes = f"Episode {media['nextAiringEpisode']['episode'] - 1}+"
            elif status == 'Currently Airing':
                episodes = "Ongoing"
            else:
                episodes = "Unknown"
        
        return {
            'mal_id': f"anilist_{media['id']}",
            'title': media['title']['romaji'],
            'title_english': media['title']['english'],
            'synopsis': media.get('description', '').replace('<br>', '\n') if media.get('description') else '',
            'episodes': episodes,
            'status': status,
            'score': media.get('averageScore', 0) / 10 if media.get('averageScore') else 0,
            'images': {
                'jpg': {
                    'image_url': media['coverImage']['large'] or media['coverImage']['medium']
                }
            },
            'genres': [{'name': genre} for genre in media.get('genres', [])],
            'studios': [studio['name'] for studio in media.get('studios', {}).get('nodes', [])],
            'url': media.get('siteUrl', ''),
            'year': media['startDate']['year'] if media.get('startDate', {}).get('year') else None,
            'next_episode': media.get('nextAiringEpisode', {}).get('episode') if media.get('nextAiringEpisode') else None
        }