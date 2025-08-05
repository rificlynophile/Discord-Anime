import json
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)

class BotStatistics:
    """Track and manage bot usage statistics"""
    
    def __init__(self, stats_file: str = "bot_stats.json"):
        self.stats_file = stats_file
        self.stats = self.load_stats()
    
    def load_stats(self) -> Dict:
        """Load statistics from file"""
        if os.path.exists(self.stats_file):
            try:
                with open(self.stats_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading stats: {e}")
        
        # Default stats structure
        return {
            'commands': {},
            'searches': [],
            'tracking_history': [],
            'users': {},
            'daily_usage': {},
            'start_date': datetime.now().isoformat()
        }
    
    def save_stats(self):
        """Save statistics to file"""
        try:
            with open(self.stats_file, 'w', encoding='utf-8') as f:
                json.dump(self.stats, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Error saving stats: {e}")
    
    def record_command_usage(self, command_name: str, user_id: int, guild_id: Optional[int] = None):
        """Record command usage"""
        today = datetime.now().strftime('%Y-%m-%d')
        
        # Update command counter
        if command_name not in self.stats['commands']:
            self.stats['commands'][command_name] = 0
        self.stats['commands'][command_name] += 1
        
        # Update user stats
        user_str = str(user_id)
        if user_str not in self.stats['users']:
            self.stats['users'][user_str] = {
                'total_commands': 0,
                'commands': {},
                'first_used': today,
                'last_used': today
            }
        
        self.stats['users'][user_str]['total_commands'] += 1
        self.stats['users'][user_str]['last_used'] = today
        if command_name not in self.stats['users'][user_str]['commands']:
            self.stats['users'][user_str]['commands'][command_name] = 0
        self.stats['users'][user_str]['commands'][command_name] += 1
        
        # Update daily usage
        if today not in self.stats['daily_usage']:
            self.stats['daily_usage'][today] = {}
        if command_name not in self.stats['daily_usage'][today]:
            self.stats['daily_usage'][today][command_name] = 0
        self.stats['daily_usage'][today][command_name] += 1
        
        self.save_stats()
    
    def record_search(self, query: str, user_id: int, results_count: int):
        """Record search query"""
        self.stats['searches'].append({
            'query': query,
            'user_id': user_id,
            'results_count': results_count,
            'timestamp': datetime.now().isoformat()
        })
        
        # Keep only last 1000 searches
        if len(self.stats['searches']) > 1000:
            self.stats['searches'] = self.stats['searches'][-1000:]
        
        self.save_stats()
    
    def record_tracking_action(self, action: str, anime_id: int, anime_title: str, user_id: int):
        """Record tracking actions (add/remove)"""
        self.stats['tracking_history'].append({
            'action': action,  # 'add' or 'remove'
            'anime_id': anime_id,
            'anime_title': anime_title,
            'user_id': user_id,
            'timestamp': datetime.now().isoformat()
        })
        
        # Keep only last 500 tracking actions
        if len(self.stats['tracking_history']) > 500:
            self.stats['tracking_history'] = self.stats['tracking_history'][-500:]
        
        self.save_stats()
    
    def get_summary_stats(self) -> Dict:
        """Get summary statistics"""
        total_commands = sum(self.stats['commands'].values())
        total_users = len(self.stats['users'])
        total_searches = len(self.stats['searches'])
        total_tracking_actions = len(self.stats['tracking_history'])
        
        # Most used commands
        most_used_commands = sorted(
            self.stats['commands'].items(), 
            key=lambda x: x[1], 
            reverse=True
        )[:5]
        
        # Recent searches (last 10)
        recent_searches = self.stats['searches'][-10:] if self.stats['searches'] else []
        
        # Daily usage for last 7 days
        today = datetime.now()
        daily_stats = {}
        for i in range(7):
            date = (today - timedelta(days=i)).strftime('%Y-%m-%d')
            daily_stats[date] = sum(self.stats['daily_usage'].get(date, {}).values())
        
        return {
            'total_commands': total_commands,
            'total_users': total_users,
            'total_searches': total_searches,
            'total_tracking_actions': total_tracking_actions,
            'most_used_commands': most_used_commands,
            'recent_searches': recent_searches,
            'daily_usage_7days': daily_stats,
            'start_date': self.stats.get('start_date')
        }
    
    def get_user_stats(self, user_id: int) -> Optional[Dict]:
        """Get statistics for specific user"""
        user_str = str(user_id)
        return self.stats['users'].get(user_str)
    
    def cleanup_old_data(self, days_to_keep: int = 30):
        """Clean up old statistical data"""
        cutoff_date = datetime.now() - timedelta(days=days_to_keep)
        cutoff_str = cutoff_date.isoformat()
        
        # Clean old searches
        self.stats['searches'] = [
            search for search in self.stats['searches']
            if search.get('timestamp', '') > cutoff_str
        ]
        
        # Clean old tracking history
        self.stats['tracking_history'] = [
            action for action in self.stats['tracking_history']
            if action.get('timestamp', '') > cutoff_str
        ]
        
        # Clean old daily usage
        cutoff_date_str = cutoff_date.strftime('%Y-%m-%d')
        self.stats['daily_usage'] = {
            date: data for date, data in self.stats['daily_usage'].items()
            if date >= cutoff_date_str
        }
        
        self.save_stats()
        logger.info(f"Cleaned up statistics older than {days_to_keep} days")