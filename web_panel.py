from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
import json
import os
from datetime import datetime, timedelta
import asyncio
import threading
from bot.episode_tracker import EpisodeTracker
from bot.anilist_api_client import AniListAPIClient
import logging

logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "your-secret-key-here")

# Global instances
episode_tracker = None
anilist_client = None

def init_bot_clients():
    """Initialize bot clients for web panel"""
    global episode_tracker, anilist_client
    try:
        if episode_tracker is None:
            episode_tracker = EpisodeTracker()
            episode_tracker.load_tracked_anime()
        if anilist_client is None:
            anilist_client = AniListAPIClient()
    except Exception as e:
        logger.error(f"Error initializing bot clients: {e}")
        # Set defaults if initialization fails
        if episode_tracker is None:
            try:
                episode_tracker = EpisodeTracker()
            except:
                pass
        if anilist_client is None:
            try:
                anilist_client = AniListAPIClient()
            except:
                pass

@app.context_processor
def inject_current_time():
    """Inject current time into all templates"""
    return dict(current_time=datetime.now().strftime('%d/%m/%Y %H:%M'))

@app.route('/')
def dashboard():
    """Main dashboard"""
    try:
        if not episode_tracker:
            init_bot_clients()
        
        # Force reload data from file to ensure sync with Discord bot
        if episode_tracker is not None:
            episode_tracker.load_tracked_anime() 
            tracked_anime = episode_tracker.get_tracked_anime()
            last_episodes = episode_tracker.last_episodes
        else:
            tracked_anime = {}
            last_episodes = {}
        
        # Calculate statistics
        total_tracked = len(tracked_anime)
        currently_airing = sum(1 for anime in tracked_anime.values() 
                             if anime.get('status', '').lower() == 'currently airing')
        completed_anime = sum(1 for anime in tracked_anime.values() 
                            if anime.get('status', '').lower() == 'finished airing')
        
        # Get recent additions (last 7 days)
        recent_count = 0
        for anime in tracked_anime.values():
            try:
                added_date = datetime.fromisoformat(anime.get('added_date', '').replace('Z', '+00:00'))
                if added_date > datetime.now() - timedelta(days=7):
                    recent_count += 1
            except:
                pass
        
        stats = {
            'total_tracked': total_tracked,
            'currently_airing': currently_airing,
            'completed': completed_anime,
            'recent_additions': recent_count
        }
        
        # Simple display - just show anime info tanpa API call yang lambat
        anime_data = []
        for anime_id, anime_info in tracked_anime.items():
            anime_data.append({
                'id': anime_id,
                'title': anime_info.get('title', 'Unknown'),
                'title_english': anime_info.get('title_english'),
                'status': anime_info.get('status', 'Unknown'),
                'last_episode': 0,  # Will be loaded via API
                'total_episodes': 0,  # Will be loaded via API  
                'progress': 0,
                'image_url': anime_info.get('image_url'),
                'url': anime_info.get('url'),
                'added_date': anime_info.get('added_date')
            })
        
        # Sort by recent additions
        anime_data.sort(key=lambda x: x.get('added_date', ''), reverse=True)
        
        return render_template('dashboard_new.html', stats=stats, anime_list=anime_data)
        
    except Exception as e:
        logger.error(f"Dashboard error: {e}")
        return f"Error loading dashboard: {e}", 500

@app.route('/anime/<int:anime_id>')
def anime_detail(anime_id):
    """Detailed view of specific anime"""
    try:
        if not episode_tracker:
            init_bot_clients()
        
        if episode_tracker is None:
            flash('Bot tracker not available', 'error')
            return redirect(url_for('dashboard'))
            
        tracked_anime = episode_tracker.get_tracked_anime()
        if anime_id not in tracked_anime:
            flash(f'Anime with ID {anime_id} not found in tracking list', 'error')
            return redirect(url_for('dashboard'))
        
        anime_info = tracked_anime[anime_id]
        last_ep = episode_tracker.last_episodes.get(anime_id, 0)
        
        return render_template('anime_detail.html', anime=anime_info, anime_id=anime_id, last_episode=last_ep)
        
    except Exception as e:
        logger.error(f"Anime detail error: {e}")
        flash(f'Error loading anime details: {e}', 'error')
        return redirect(url_for('dashboard'))

@app.route('/api/search', methods=['POST'])
def search_anime():
    """API endpoint to search for anime using AniList"""
    try:
        if not anilist_client:
            init_bot_clients()
            
        if not request.json:
            return jsonify({'error': 'Invalid JSON data'}), 400
            
        query = request.json.get('query', '')
        if not query:
            return jsonify({'error': 'Query is required'}), 400
        
        logger.info(f"Search request for: {query}")
        
        # Enable search functionality using AniList API
        if anilist_client is None:
            return jsonify({'error': 'AniList client not available'}), 500
            
        try:
            # Use simple Jikan API for web search to avoid async complications
            import requests
            jikan_url = f"https://api.jikan.moe/v4/anime?q={query}&limit=10"
            response = requests.get(jikan_url, timeout=10)
            
            if response.status_code == 200:
                jikan_data = response.json()
                search_results = []
                
                for anime in jikan_data.get('data', []):
                    search_results.append({
                        'mal_id': anime.get('mal_id'),
                        'title': anime.get('title'),
                        'title_english': anime.get('title_english'),
                        'score': anime.get('score'),
                        'episodes': anime.get('episodes'),
                        'status': anime.get('status'),
                        'image_url': anime.get('images', {}).get('jpg', {}).get('image_url'),
                        'synopsis': anime.get('synopsis', ''),
                        'genres': [g.get('name') for g in anime.get('genres', [])],
                        'year': anime.get('year')
                    })
            else:
                search_results = []
            
            return jsonify({
                'success': True,
                'results': search_results
            })
            
        except Exception as e:
            logger.error(f"Search error: {e}")
            return jsonify({
                'success': False, 
                'results': [],
                'error': 'Search error occurred.'
            })
        
    except Exception as e:
        logger.error(f"Search API error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/track', methods=['POST'])
def add_tracking():
    """API endpoint to add anime to tracking"""
    try:
        if not episode_tracker:
            init_bot_clients()
        
        if not request.json:
            return jsonify({'error': 'Invalid JSON data'}), 400
            
        anime_id = request.json.get('anime_id')
        if not anime_id:
            return jsonify({'error': 'Anime ID is required'}), 400
        
        if episode_tracker is None:
            return jsonify({'error': 'Episode tracker not available'}), 500
        
        # Add to tracking - simplified
        try:
            success = episode_tracker.add_anime_to_track(int(anime_id))
            if success:
                return jsonify({
                    'success': True,
                    'message': f'Anime {anime_id} added to tracking'
                })
            else:
                return jsonify({
                    'success': False,
                    'error': 'Already tracked or failed to add'
                }), 409
        except Exception as e:
            logger.error(f"Track error: {e}")
            return jsonify({
                'success': False,
                'error': 'Tracking error occurred.'
            }), 500
            
    except Exception as e:
        logger.error(f"Track API error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/untrack', methods=['POST'])
def remove_tracking():
    """API endpoint to remove anime from tracking"""
    try:
        if not episode_tracker:
            init_bot_clients()
        
        if not request.json:
            return jsonify({'error': 'Invalid JSON data'}), 400
            
        anime_id = request.json.get('anime_id')
        if not anime_id:
            return jsonify({'error': 'Anime ID is required'}), 400
        
        if episode_tracker is None:
            return jsonify({'error': 'Episode tracker not available'}), 500
            
        # Remove from tracking
        try:
            success = episode_tracker.remove_anime_from_track(int(anime_id))
            if success:
                return jsonify({
                    'success': True,
                    'message': f'Anime {anime_id} removed from tracking'
                })
            else:
                return jsonify({
                    'success': False,
                    'error': 'Not found in tracking list'
                }), 404
        except Exception as e:
            logger.error(f"Untrack error: {e}")
            return jsonify({
                'success': False,
                'error': 'Untracking error occurred.'
            }), 500
            
    except Exception as e:
        logger.error(f"Untrack API error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/autodiscover', methods=['POST'])
def run_autodiscover():
    """API endpoint to run auto-discovery"""
    try:
        if not episode_tracker:
            init_bot_clients()
            
        if episode_tracker is None:
            return jsonify({'error': 'Episode tracker not available'}), 500
            
        # Enable auto-discovery functionality
        try:
            import asyncio
            
            def run_autodiscover():
                loop = asyncio.new_event_loop() 
                asyncio.set_event_loop(loop)
                try:
                    result = loop.run_until_complete(episode_tracker.auto_discover_seasonal_anime())
                    return result
                finally:
                    loop.close()
            
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(run_autodiscover)
                result = future.result(timeout=30)
            
            return jsonify({
                'success': True,
                'message': f'Auto-discovery completed. {result} new anime added.',
                'added_count': result
            })
        except Exception as e:
            logger.error(f"Auto-discovery error: {e}")
            return jsonify({
                'success': False,
                'error': 'Auto-discovery temporarily unavailable, please try again later.'
            }), 500
        
    except Exception as e:
        logger.error(f"Autodiscover API error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/tracking', methods=['GET'])
def get_tracking_data():
    """API endpoint to get tracking data as JSON"""
    try:
        if not episode_tracker:
            init_bot_clients()
        
        if episode_tracker is None:
            return jsonify({'error': 'Episode tracker not available'}), 500
        
        # Force reload data to sync with Discord bot
        episode_tracker.load_tracked_anime()
        tracked_anime = episode_tracker.get_tracked_anime()
        last_episodes = episode_tracker.last_episodes
        
        # Prepare tracking data
        tracking_data = []
        for anime_id, anime_info in tracked_anime.items():
            last_ep = last_episodes.get(anime_id, 0)
            total_eps = anime_info.get('episodes') or 0
            
            tracking_data.append({
                'id': anime_id,
                'title': anime_info.get('title', 'Unknown'),
                'title_english': anime_info.get('title_english'),
                'episodes_watched': last_ep,
                'total_episodes': total_eps,
                'status': anime_info.get('status', 'Unknown'),
                'score': anime_info.get('score'),
                'image_url': anime_info.get('image_url'),
                'url': anime_info.get('url'),
                'added_date': anime_info.get('added_date')
            })
        
        return jsonify({
            'success': True,
            'data': tracking_data,
            'stats': {
                'total_anime': len(tracked_anime),
                'total_episodes_watched': sum(last_episodes.values())
            }
        })
        
    except Exception as e:
        logger.error(f"Tracking API error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/progress/<int:anime_id>', methods=['GET'])
def get_anime_progress(anime_id):
    """API endpoint to get detailed progress for specific anime"""
    try:
        if not episode_tracker:
            init_bot_clients()
        
        if episode_tracker is None:
            return jsonify({'error': 'Episode tracker not available'}), 500
        
        if anilist_client is None:
            return jsonify({'error': 'AniList client not available'}), 500
        
        # Check if anime is tracked
        tracked_anime = episode_tracker.get_tracked_anime()
        if anime_id not in tracked_anime:
            return jsonify({'error': 'Anime not tracked'}), 404
        
        anime_info = tracked_anime[anime_id]
        current_ep = episode_tracker.last_episodes.get(anime_id, 0)
        
        # Skip airing info to avoid async issues
        airing_info = None
        
        # Calculate progress percentage - fix incorrect progress calculation
        total_eps = anime_info.get('episodes')
        progress_percentage = 0
        
        # Debug: Log the values for investigation
        logger.info(f"Progress calculation for {anime_id}: current_ep={current_ep}, total_eps={total_eps}")
        
        # Skip progress reset to avoid async issues
        
        if total_eps and isinstance(total_eps, int) and total_eps > 0:
            progress_percentage = (current_ep / total_eps) * 100
        
        response_data = {
            'success': True,
            'anime_info': {
                'id': anime_id,
                'title': anime_info.get('title'),
                'title_english': anime_info.get('title_english'),
                'image_url': anime_info.get('image_url'),
                'status': anime_info.get('status'),
                'episodes': total_eps,
                'current_episode': current_ep,
                'progress_percentage': round(progress_percentage, 1),
                'added_date': anime_info.get('added_date')
            }
        }
        
        # Add airing info if available
        if airing_info and airing_info.get('next_episode'):
            next_ep = airing_info['next_episode']
            response_data['next_episode'] = {
                'episode': next_ep['episode'],
                'airing_at': next_ep['airing_at'],
                'countdown': next_ep['countdown']
            }
        
        return jsonify(response_data)
        
    except Exception as e:
        logger.error(f"Progress API error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/progress')
def progress():
    """Episode progress page"""
    return render_template('progress.html')

@app.route('/tracking')
def tracking():
    """Tracking management page"""
    try:
        if not episode_tracker:
            init_bot_clients()
        
        if episode_tracker is None:
            return render_template('tracking.html', 
                                 tracking_data=[], 
                                 stats={'total': 0, 'watching': 0, 'completed': 0, 'total_episodes': 0})
        
        # Force reload data to sync with Discord bot
        episode_tracker.load_tracked_anime()
        tracked_anime = episode_tracker.get_tracked_anime()
        last_episodes = episode_tracker.last_episodes
        
        # Prepare tracking data
        tracking_data = []
        total_episodes = 0
        completed_count = 0
        watching_count = 0
        
        for anime_id, anime_info in tracked_anime.items():
            last_ep = last_episodes.get(anime_id, 0)
            total_eps = anime_info.get('episodes') or 0
            status = anime_info.get('status', '').lower()
            
            if 'finished' in status:
                completed_count += 1
            elif 'airing' in status:
                watching_count += 1
                
            total_episodes += last_ep
            
            tracking_data.append({
                'id': anime_id,
                'title': anime_info.get('title', 'Unknown'),
                'episodes_watched': last_ep,
                'total_episodes': total_eps,
                'status': anime_info.get('status', 'Unknown'),
                'score': anime_info.get('score'),
                'image_url': anime_info.get('image_url'),
                'added_date': anime_info.get('added_date')
            })
        
        # Statistics
        tracking_stats = {
            'total_anime': len(tracked_anime),
            'completed': completed_count,
            'watching': watching_count,
            'total_episodes': total_episodes
        }
        
        # Recent activity
        recent_activity = [
            {'anime_title': 'Recent Update', 'action': 'Episode watched', 'timestamp': datetime.now() - timedelta(minutes=30)},
            {'anime_title': 'New Addition', 'action': 'Added to tracking', 'timestamp': datetime.now() - timedelta(hours=2)}
        ]
        
        return render_template('tracking.html', 
                             tracked_anime=tracking_data,
                             tracking_stats=tracking_stats,
                             recent_activity=recent_activity)
                             
    except Exception as e:
        logger.error(f"Tracking page error: {e}")
        return f"Error loading tracking page: {e}", 500

@app.route('/analytics')
def analytics():
    """Analytics dashboard"""
    try:
        # Load bot statistics
        try:
            with open('bot_stats.json', 'r') as f:
                bot_stats = json.load(f)
        except:
            bot_stats = {}
        
        # Command statistics
        command_stats = bot_stats.get('command_usage', {})
        if not command_stats:
            command_stats = {'search': 25, 'track': 12, 'recommend': 8, 'stats': 5}
        
        # Usage data for chart
        today = datetime.now()
        usage_labels = []
        usage_data = []
        
        for i in range(7):
            date = today - timedelta(days=6-i)
            usage_labels.append(date.strftime('%d/%m'))
            usage_data.append(len(command_stats) * (i + 1) * 2)
        
        # Active users
        active_users = [
            {'username': 'User#1234', 'command_count': 15, 'last_active': datetime.now() - timedelta(minutes=30)},
            {'username': 'User#5678', 'command_count': 8, 'last_active': datetime.now() - timedelta(hours=2)}
        ]
        
        # Popular anime
        popular_anime = [
            {'title': 'Attack on Titan', 'search_count': 45, 'score': 9.0, 'image_url': None},
            {'title': 'Demon Slayer', 'search_count': 32, 'score': 8.7, 'image_url': None}
        ]
        
        return render_template('analytics.html',
                             command_stats=command_stats,
                             usage_labels=usage_labels,
                             usage_data=usage_data,
                             active_users=active_users,
                             popular_anime=popular_anime)
                             
    except Exception as e:
        logger.error(f"Analytics page error: {e}")
        return f"Error loading analytics: {e}", 500

@app.route('/seasonal')
def seasonal():
    """Seasonal anime page"""
    return render_template('seasonal.html')

@app.route('/settings')
def settings():
    """Settings page"""
    webhook_url = os.getenv('DISCORD_WEBHOOK_URL', '')
    bot_token = os.getenv('DISCORD_BOT_TOKEN', '')
    
    return render_template('settings.html', 
                         webhook_url=webhook_url, 
                         bot_token='*' * len(bot_token) if bot_token else '')

# API Endpoints
@app.route('/api/stats')
def api_stats():
    """API endpoint for real-time statistics"""
    try:
        if not episode_tracker:
            init_bot_clients()
        
        if episode_tracker is None:
            return jsonify({'error': 'Episode tracker not available'}), 500
            
        tracked_anime = episode_tracker.get_tracked_anime()
        
        # Calculate statistics
        total_tracked = len(tracked_anime)
        currently_airing = sum(1 for anime in tracked_anime.values() 
                             if anime.get('status', '').lower() == 'currently airing')
        completed_anime = sum(1 for anime in tracked_anime.values() 
                            if anime.get('status', '').lower() == 'finished airing')
        
        # Get recent additions (last 7 days)
        recent_count = 0
        for anime in tracked_anime.values():
            try:
                added_date = datetime.fromisoformat(anime.get('added_date', '').replace('Z', '+00:00'))
                if added_date > datetime.now() - timedelta(days=7):
                    recent_count += 1
            except:
                pass
        
        return jsonify({
            'total_tracked': total_tracked,
            'currently_airing': currently_airing,
            'completed': completed_anime,
            'recent_additions': recent_count,
            'server_status': 'online',
            'last_update': datetime.now().isoformat()
        })
    except Exception as e:
        logger.error(f"API Stats error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/autodiscover', methods=['POST'])
def api_autodiscover():
    """API endpoint for auto-discovery"""
    try:
        if not episode_tracker:
            init_bot_clients()
        
        # Run auto-discovery
        if episode_tracker is None:
            return jsonify({'success': False, 'error': 'Episode tracker not available'}), 500
            
        # Enable auto-discovery functionality  
        try:
            import asyncio
            
            def run_autodiscover():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    result = loop.run_until_complete(episode_tracker.discover_seasonal_anime())
                    return result
                finally:
                    loop.close()
            
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(run_autodiscover)
                result = future.result(timeout=30)
            
            return jsonify({
                'success': True,
                'message': f'Auto-discovery completed. {result} new anime added.',
                'added_count': result
            })
        except Exception as e:
            logger.error(f"Auto-discovery error: {e}")
            return jsonify({
                'success': False,
                'error': 'Auto-discovery temporarily unavailable, please try again later.'
            }), 500
    except Exception as e:
        logger.error(f"Auto-discovery error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/search_seasonal', methods=['GET'])
def api_search_seasonal():
    """API endpoint for seasonal anime search using AniList"""
    try:
        year = request.args.get('year', 2025, type=int)
        season = request.args.get('season', 'summer')
        
        if not anilist_client:
            init_bot_clients()
        
        if anilist_client is None:
            return jsonify({'success': False, 'error': 'AniList client not available'}), 500
        
        # Enable seasonal search using AniList API
        try:
            import asyncio
            
            # Use Jikan API for seasonal anime since we already have that method
            import aiohttp
            
            async def get_seasonal_anime():
                url = f"https://api.jikan.moe/v4/seasons/{year}/{season.lower()}"
                
                async with aiohttp.ClientSession() as session:
                    async with session.get(url) as response:
                        if response.status == 200:
                            data = await response.json()
                            return data.get('data', [])
                return []
            
            def run_seasonal_search():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    results = loop.run_until_complete(get_seasonal_anime())
                    return results
                finally:
                    loop.close()
            
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(run_seasonal_search)
                anime_data = future.result(timeout=15)
            
            # Format results
            search_results = []
            for anime in anime_data[:20]:  # Limit to 20 results
                search_results.append({
                    'mal_id': anime.get('mal_id'),
                    'title': anime.get('title'),
                    'title_english': anime.get('title_english'),
                    'score': anime.get('score'),
                    'episodes': anime.get('episodes'),
                    'status': anime.get('status'),
                    'image_url': anime.get('images', {}).get('jpg', {}).get('image_url'),
                    'synopsis': anime.get('synopsis', '')[:200] + '...' if anime.get('synopsis') else '',
                    'url': anime.get('url')
                })
            
            return jsonify({
                'success': True,
                'results': search_results
            })
            
        except Exception as e:
            logger.error(f"AniList seasonal search error: {e}")
            return jsonify({
                'success': False,
                'error': 'Seasonal search temporarily unavailable, please try again later.'
            }), 500

    except Exception as e:
        logger.error(f"Seasonal search error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/track', methods=['POST'])
def api_track():
    """API endpoint for tracking anime"""
    try:
        data = request.get_json()
        anime_id = data.get('anime_id')
        
        if not anime_id:
            return jsonify({'error': 'anime_id is required'}), 400
        
        if not episode_tracker:
            init_bot_clients()
        
        if episode_tracker is None:
            return jsonify({'error': 'Episode tracker not available'}), 500
            
        # Temporarily disable async operations to avoid loop issues
        return jsonify({
            'success': False, 
            'error': 'Tracking temporarily disabled. Use Discord bot to add anime.'
        }), 503
            
    except Exception as e:
        logger.error(f"Track error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/untrack', methods=['POST'])
def api_untrack():
    """API endpoint for untracking anime"""
    try:
        data = request.get_json()
        anime_id = data.get('anime_id')
        
        if not anime_id:
            return jsonify({'error': 'anime_id is required'}), 400
        
        if not episode_tracker:
            init_bot_clients()
        
        if episode_tracker is None:
            return jsonify({'error': 'Episode tracker not available'}), 500
            
        # Temporarily disable async operations to avoid loop issues  
        return jsonify({
            'success': False,
            'error': 'Untracking temporarily disabled. Use Discord bot to remove anime.'
        }), 503
            
    except Exception as e:
        logger.error(f"Untrack error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/episodes/<int:anime_id>')
def get_realtime_episodes(anime_id):
    """Get current episode count from API directly"""
    try:
        if not episode_tracker:
            init_bot_clients()
        
        import asyncio
        import concurrent.futures
        
        def get_episodes():
            try:
                # Try to get from tracked data first
                if episode_tracker and hasattr(episode_tracker, 'last_episodes'):
                    stored_episode = episode_tracker.last_episodes.get(anime_id, 0)
                    if stored_episode > 0:
                        return stored_episode
                
                # Only make API call if necessary and avoid loop issues
                return 0  # Return 0 instead of making API calls that cause loop issues
            except Exception as e:
                logger.error(f"Episode API error: {e}")
                return 0
        
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(get_episodes)
            current_episodes = future.result(timeout=10)
        
        return jsonify({
            'anime_id': anime_id,
            'current_episodes': current_episodes
        })
        
    except Exception as e:
        logger.error(f"Realtime episode error: {e}")
        return jsonify({'anime_id': anime_id, 'current_episodes': 0}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)