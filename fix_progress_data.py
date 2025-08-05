#!/usr/bin/env python3
"""
Script to fix incorrect progress data in tracked_anime.json
This fixes the issue where current episodes = total episodes for airing anime
"""

import json
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def fix_progress_data():
    """Fix incorrect episode progress data"""
    try:
        # Load current data
        with open('tracked_anime.json', 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        tracked_anime = data.get('tracked_anime', {})
        last_episodes = data.get('last_episodes', {})
        
        fixes_made = 0
        
        for anime_id, anime_info in tracked_anime.items():
            anime_id_int = int(anime_id)
            current_ep = last_episodes.get(anime_id_int, 0)
            total_eps = anime_info.get('episodes', 0)
            status = anime_info.get('status', '').lower()
            
            # Fix: If current episodes equals total episodes for airing anime, reset to 0
            if (current_ep == total_eps and 
                status in ['currently airing', 'airing'] and 
                total_eps > 0):
                
                logger.info(f"Fixing {anime_info.get('title', 'Unknown')} ({anime_id}): {current_ep}/{total_eps} -> 0/{total_eps}")
                last_episodes[anime_id_int] = 0
                fixes_made += 1
            
            # Also fix any obviously wrong data (episodes > total_eps)
            elif total_eps and current_ep > total_eps:
                logger.info(f"Fixing oversized progress for {anime_info.get('title', 'Unknown')} ({anime_id}): {current_ep}/{total_eps} -> 0/{total_eps}")
                last_episodes[anime_id_int] = 0
                fixes_made += 1
        
        # Save fixed data
        data['last_episodes'] = last_episodes
        
        with open('tracked_anime.json', 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        logger.info(f"✅ Fixed {fixes_made} anime progress entries")
        return fixes_made
        
    except Exception as e:
        logger.error(f"Error fixing progress data: {e}")
        return 0

if __name__ == "__main__":
    fixes_made = fix_progress_data()
    print(f"Progress data fix complete. {fixes_made} entries fixed.")