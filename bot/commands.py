import discord
from discord import app_commands
from discord.ext import commands
import logging
from typing import Optional, List, Dict
import math
from .anilist_api_client import AniListAPIClient
from .episode_tracker import EpisodeTracker
from .statistics import BotStatistics

logger = logging.getLogger(__name__)

class TrackedAnimeView(discord.ui.View):
    """Pagination view for tracked anime list"""
    
    def __init__(self, tracked_anime: Dict[int, Dict], last_episodes: Dict[int, int], items_per_page: int = 6):
        super().__init__(timeout=300)  # 5 minutes timeout
        self.tracked_anime = tracked_anime
        self.last_episodes = last_episodes
        self.items_per_page = items_per_page
        self.current_page = 0
        self.max_pages = max(1, math.ceil(len(tracked_anime) / items_per_page))
        
        # Update button states
        self.update_buttons()
    
    def update_buttons(self):
        """Update button states based on current page"""
        self.previous_button.disabled = self.current_page == 0
        self.next_button.disabled = self.current_page >= self.max_pages - 1
    
    def create_embed(self) -> discord.Embed:
        """Create embed for current page"""
        anime_items = list(self.tracked_anime.items())
        start_idx = self.current_page * self.items_per_page
        end_idx = min(start_idx + self.items_per_page, len(anime_items))
        page_anime = anime_items[start_idx:end_idx]
        
        # Create embed
        embed = discord.Embed(
            title="📋 Daftar Anime yang Sedang Di-Track",
            description=f"Total: **{len(self.tracked_anime)}** anime • Halaman {self.current_page + 1}/{self.max_pages}",
            color=discord.Color.green()
        )
        
        # Add anime information
        for anime_id, anime_info in page_anime:
            title = anime_info.get('title', 'Unknown')
            title_english = anime_info.get('title_english')
            status = anime_info.get('status', 'Unknown')
            total_episodes = anime_info.get('episodes') or '?'
            last_ep = self.last_episodes.get(anime_id, 0)
            added_date = anime_info.get('added_date', 'Unknown')
            
            # Format status with emoji
            status_emoji = {
                'currently airing': '📡',
                'not yet aired': '⏳',
                'finished airing': '✅'
            }.get(status.lower(), '❓')
            
            # Format episode info
            if isinstance(total_episodes, int) and total_episodes > 0:
                episode_info = f"{last_ep}/{total_episodes}"
                # Removed progress tracking - just show episode info
                progress_percent = 0
                progress_bar = self._create_progress_bar(progress_percent)
                episode_display = f"{episode_info} episodes"
            else:
                episode_display = "Ongoing series"
            
            # Create field value
            field_value = f"{status_emoji} **Status:** {status}\n📺 **Episode:** {episode_display}"
            
            # Add English title if different
            if title_english and title_english != title:
                field_value += f"\n🇺🇸 **English:** {title_english}"
            
            # Add date if available
            if added_date != 'Unknown':
                try:
                    from datetime import datetime
                    date_obj = datetime.fromisoformat(added_date.replace('Z', '+00:00'))
                    formatted_date = date_obj.strftime('%d/%m/%Y')
                    field_value += f"\n📅 **Added:** {formatted_date}"
                except:
                    pass
            
            embed.add_field(
                name=f"📺 {title}",
                value=field_value,
                inline=True
            )
        
        # Add footer with helpful info
        embed.set_footer(
            text="💡 Gunakan /untrack [nama anime] untuk menghentikan tracking • Episode otomatis di-check setiap hari"
        )
        
        return embed
    
    def _create_progress_bar(self, percent: int) -> str:
        """Create a simple progress bar"""
        filled = int(percent / 10)  # Each bar represents 10%
        empty = 10 - filled
        return "█" * filled + "░" * empty
    
    @discord.ui.button(label="◀️ Previous", style=discord.ButtonStyle.secondary)
    async def previous_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Previous page button"""
        if self.current_page > 0:
            self.current_page -= 1
            self.update_buttons()
            embed = self.create_embed()
            await interaction.response.edit_message(embed=embed, view=self)
        else:
            await interaction.response.defer()
    
    @discord.ui.button(label="▶️ Next", style=discord.ButtonStyle.secondary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Next page button"""
        if self.current_page < self.max_pages - 1:
            self.current_page += 1
            self.update_buttons()
            embed = self.create_embed()
            await interaction.response.edit_message(embed=embed, view=self)
        else:
            await interaction.response.defer()
    
    @discord.ui.button(label="ℹ️ Info", style=discord.ButtonStyle.primary)
    async def info_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Info button showing tracking details"""
        embed = discord.Embed(
            title="ℹ️ Informasi Episode Tracking",
            color=discord.Color.blue()
        )
        
        embed.add_field(
            name="📊 Status Tracking",
            value="📡 **Currently Airing** - Sedang ditayangkan\n⏳ **Not Yet Aired** - Belum tayang\n✅ **Finished Airing** - Sudah selesai",
            inline=False
        )
        
        embed.add_field(
            name="📺 Progress Bar",
            value="█ = Episode yang sudah tersedia\n░ = Episode yang belum ada\nPersentase menunjukkan kemajuan anime",
            inline=False
        )
        
        embed.add_field(
            name="🔔 Notifikasi",
            value="Bot akan mengirim notifikasi webhook Discord saat ada episode baru\nPengecekan dilakukan otomatis setiap hari",
            inline=False
        )
        
        embed.add_field(
            name="⚙️ Commands",
            value="/track [nama] - Mulai tracking anime\n/untrack [nama] - Stop tracking anime\n/autodiscover - Auto-track anime populer",
            inline=False
        )
        
        await interaction.response.send_message(embed=embed, ephemeral=True)

class SeasonalAnimeView(discord.ui.View):
    """Pagination view for seasonal anime info"""
    
    def __init__(self, seasonal_anime: List[Dict], tracked_ids: set, items_per_page: int = 8):
        super().__init__(timeout=300)  # 5 minutes timeout
        self.seasonal_anime = seasonal_anime
        self.tracked_ids = tracked_ids
        self.items_per_page = items_per_page
        self.current_page = 0
        self.max_pages = max(1, math.ceil(len(seasonal_anime) / items_per_page))
        
        # Update button states
        self.update_buttons()
    
    def update_buttons(self):
        """Update button states based on current page"""
        self.previous_button.disabled = self.current_page == 0
        self.next_button.disabled = self.current_page >= self.max_pages - 1
    
    def create_embed(self) -> discord.Embed:
        """Create embed for current page"""
        start_idx = self.current_page * self.items_per_page
        end_idx = min(start_idx + self.items_per_page, len(self.seasonal_anime))
        page_anime = self.seasonal_anime[start_idx:end_idx]
        
        # Separate tracked vs untracked
        tracked_seasonal = []
        untracked_seasonal = []
        
        for anime in page_anime:
            anime_id = anime.get('mal_id')
            if not anime_id:
                continue
                
            score = anime.get('score') or 0
            popularity = anime.get('popularity') or 999999
            meets_criteria = score >= 6.5 or popularity <= 1000
            
            anime_info = {
                'title': anime.get('title', 'Unknown'),
                'score': score,
                'popularity': popularity,
                'meets_criteria': meets_criteria,
                'mal_id': anime_id
            }
            
            if anime_id in self.tracked_ids:
                tracked_seasonal.append(anime_info)
            elif meets_criteria:
                untracked_seasonal.append(anime_info)
        
        # Create embed
        embed = discord.Embed(
            title="📊 Info Auto-Discovery Seasonal Anime",
            description=f"Season saat ini: **Summer 2025**\nHalaman {self.current_page + 1}/{self.max_pages}",
            color=discord.Color.blue()
        )
        
        # Add tracked anime section
        if tracked_seasonal:
            tracked_list = []
            for anime in tracked_seasonal:
                score_text = f"{anime['score']}/10" if anime['score'] else "N/A"
                pop_text = f"#{anime['popularity']}" if anime['popularity'] != 999999 else "N/A"
                tracked_list.append(f"✅ **{anime['title']}**\n   Score: {score_text} | Pop: {pop_text}")
            
            embed.add_field(
                name=f"🎯 Sudah Di-Track ({len(tracked_seasonal)} anime di halaman ini)",
                value="\n\n".join(tracked_list) if tracked_list else "Tidak ada",
                inline=False
            )
        
        # Add untracked but eligible anime
        if untracked_seasonal:
            untracked_list = []
            for anime in untracked_seasonal:
                score_text = f"{anime['score']}/10" if anime['score'] else "N/A"
                pop_text = f"#{anime['popularity']}" if anime['popularity'] != 999999 else "N/A"
                untracked_list.append(f"⚪ **{anime['title']}**\n   Score: {score_text} | Pop: {pop_text}")
            
            embed.add_field(
                name=f"📋 Belum Di-Track tapi Memenuhi Kriteria ({len(untracked_seasonal)} anime di halaman ini)",
                value="\n\n".join(untracked_list) if untracked_list else "Tidak ada",
                inline=False
            )
        
        # Add page info and navigation instructions  
        total_tracked = len([a for a in self.seasonal_anime if a.get('mal_id') in self.tracked_ids])
        embed.set_footer(text=f"Total: {len(self.seasonal_anime)} seasonal • {total_tracked} sudah di-track • Halaman {self.current_page + 1}/{self.max_pages}")
        
        return embed
    
    @discord.ui.button(label='⬅️ Previous', style=discord.ButtonStyle.secondary)
    async def previous_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.current_page > 0:
            self.current_page -= 1
            self.update_buttons()
            embed = self.create_embed()
            await interaction.response.edit_message(embed=embed, view=self)
        else:
            await interaction.response.defer()
    
    @discord.ui.button(label='➡️ Next', style=discord.ButtonStyle.secondary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.current_page < self.max_pages - 1:
            self.current_page += 1
            self.update_buttons()
            embed = self.create_embed()
            await interaction.response.edit_message(embed=embed, view=self)
        else:
            await interaction.response.defer()
    
    @discord.ui.button(label='📊 Info', style=discord.ButtonStyle.primary)
    async def info_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        """Show criteria and schedule info"""
        info_embed = discord.Embed(
            title="📏 Kriteria & Info Auto-Discovery",
            color=discord.Color.green()
        )
        
        info_embed.add_field(
            name="📏 Kriteria Auto-Discovery",
            value="• Score ≥ 6.5/10 **ATAU**\n• Popularity ≤ 1000\n• Status: Currently Airing",
            inline=False
        )
        
        info_embed.add_field(
            name="⏰ Jadwal Discovery",
            value="• Startup bot\n• Setiap hari jam 12 siang\n• Manual: `/autodiscover`",
            inline=False
        )
        
        info_embed.add_field(
            name="🎮 Commands",
            value="• `/autodiscover` - Jalankan discovery manual\n• `/tracklist` - Lihat semua tracking\n• `/track [anime]` - Track manual",
            inline=False
        )
        
        await interaction.response.send_message(embed=info_embed, ephemeral=True)

class AnimeCommands(commands.Cog):
    """Anime-related slash commands"""
    
    def __init__(self, bot):
        self.bot = bot
        self.anilist_client = AniListAPIClient()
        self.episode_tracker = EpisodeTracker(anilist_client=self.anilist_client)
        self.stats = BotStatistics()
        self.owner_id = 834308678521847828  # Owner user ID
    
    async def cog_unload(self):
        """Clean up when cog is unloaded"""
        await self.anilist_client.close()
        await self.episode_tracker.close()
    
    def _is_owner(self, user_id: int) -> bool:
        """Check if user is the bot owner"""
        return user_id == self.owner_id
    
    @app_commands.command(name="search", description="Search for anime information")
    @app_commands.describe(
        query="The name of the anime to search for",
        detailed="Show detailed information (default: False)"
    )
    async def search_anime(
        self, 
        interaction: discord.Interaction, 
        query: str,
        detailed: bool = False
    ):
        """Search for anime using the Jikan API"""
        
        # Defer the response since API calls might take time
        await interaction.response.defer()
        
        # Record command usage
        self.stats.record_command_usage('search', interaction.user.id, interaction.guild_id)
        
        try:
            # Search for anime using AniList API (more accurate)
            logger.info(f"Searching for anime: {query}")
            search_results = await self.anilist_client.search_anime(query, limit=5)
            
            # Record search
            self.stats.record_search(query, interaction.user.id, len(search_results) if search_results else 0)
            
            if not search_results:
                embed = discord.Embed(
                    title="❌ No Results Found",
                    description=f"No anime found matching '{query}'. Please try a different search term.",
                    color=discord.Color.red()
                )
                await interaction.followup.send(embed=embed)
                return
            
            # Get the first result (most relevant)
            top_result = search_results[0]
            formatted_anime = self.anilist_client.format_anime_info(top_result)
            
            # Create embed based on detail level
            if detailed:
                embed = self._create_detailed_embed(formatted_anime)
            else:
                embed = self._create_basic_embed(formatted_anime)
            
            # Add alternative results if multiple found
            if len(search_results) > 1:
                alternatives = []
                for anime in search_results[1:4]:  # Show up to 3 alternatives
                    title = anime.get('title', 'Unknown')
                    year = anime.get('year', 'Unknown')
                    alternatives.append(f"• {title} ({year})")
                
                if alternatives:
                    embed.add_field(
                        name="🔍 Other Results",
                        value="\n".join(alternatives),
                        inline=False
                    )
            
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Error in search command: {e}")
            embed = discord.Embed(
                title="❌ Error",
                description="An error occurred while searching for anime. Please try again later.",
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed)
    
    def _create_basic_embed(self, anime_data: dict) -> discord.Embed:
        """Create a basic anime information embed"""
        title = anime_data.get('title', 'Unknown Anime')
        
        # Create embed with anime title
        embed = discord.Embed(
            title=f"📺 {title}",
            color=discord.Color.blue()
        )
        
        # Add image if available
        image_url = anime_data.get('image_url')
        if image_url:
            embed.set_thumbnail(url=image_url)
        
        # Add basic information
        info_fields = []
        
        # Score and episodes
        score = anime_data.get('score')
        if score:
            info_fields.append(f"⭐ **Score:** {score}/10")
        
        episodes = anime_data.get('episodes')
        if episodes:
            info_fields.append(f"📺 **Episodes:** {episodes}")
        elif anime_data.get('type') == 'Movie':
            info_fields.append(f"🎬 **Type:** Movie")
        
        # Status
        status = anime_data.get('status')
        if status:
            info_fields.append(f"📡 **Status:** {status}")
        
        # Year and season
        year = anime_data.get('year')
        season = anime_data.get('season')
        if year and season:
            info_fields.append(f"📅 **Aired:** {season.title()} {year}")
        elif year:
            info_fields.append(f"📅 **Year:** {year}")
        
        if info_fields:
            embed.add_field(
                name="ℹ️ Information",
                value="\n".join(info_fields),
                inline=True
            )
        
        # Add synopsis (truncated)
        synopsis = anime_data.get('synopsis', '')
        if synopsis:
            if len(synopsis) > 300:
                synopsis = synopsis[:297] + "..."
            embed.add_field(
                name="📖 Synopsis",
                value=synopsis,
                inline=False
            )
        
        # Add genres
        genres = anime_data.get('genres', [])
        if genres:
            genre_text = ", ".join(genres[:5])  # Limit to 5 genres
            embed.add_field(
                name="🏷️ Genres",
                value=genre_text,
                inline=True
            )
        
        # Add MAL link
        mal_id = anime_data.get('mal_id')
        if mal_id:
            embed.add_field(
                name="🔗 Links",
                value=f"[MyAnimeList](https://myanimelist.net/anime/{mal_id})",
                inline=True
            )
        
        return embed
    
    def _create_detailed_embed(self, anime_data: dict) -> discord.Embed:
        """Create a detailed anime information embed"""
        embed = self._create_basic_embed(anime_data)
        
        # Add more detailed information
        details = []
        
        # English and Japanese titles
        title_english = anime_data.get('title_english')
        title_japanese = anime_data.get('title_japanese')
        
        if title_english and title_english != anime_data.get('title'):
            details.append(f"🇺🇸 **English:** {title_english}")
        
        if title_japanese:
            details.append(f"🇯🇵 **Japanese:** {title_japanese}")
        
        # Duration and type
        duration = anime_data.get('duration')
        anime_type = anime_data.get('type')
        if duration:
            details.append(f"⏱️ **Duration:** {duration}")
        if anime_type:
            details.append(f"📂 **Type:** {anime_type}")
        
        # Rating
        rating = anime_data.get('rating')
        if rating:
            details.append(f"🔞 **Rating:** {rating}")
        
        # Source
        source = anime_data.get('source')
        if source:
            details.append(f"📚 **Source:** {source}")
        
        if details:
            embed.add_field(
                name="📋 Additional Details",
                value="\n".join(details),
                inline=False
            )
        
        # Studios
        studios = anime_data.get('studios', [])
        if studios:
            studio_text = ", ".join(studios[:3])  # Limit to 3 studios
            embed.add_field(
                name="🏢 Studios",
                value=studio_text,
                inline=True
            )
        
        # Rankings
        rank = anime_data.get('rank')
        popularity = anime_data.get('popularity')
        rankings = []
        if rank:
            rankings.append(f"🏆 **Rank:** #{rank}")
        if popularity:
            rankings.append(f"👥 **Popularity:** #{popularity}")
        
        if rankings:
            embed.add_field(
                name="📊 Rankings",
                value="\n".join(rankings),
                inline=True
            )
        
        return embed
    
    @app_commands.command(name="track", description="Mulai tracking episode baru untuk anime")
    @app_commands.describe(
        query="Nama anime yang ingin di-track untuk episode baru"
    )
    async def track_anime(self, interaction: discord.Interaction, query: str):
        """Track anime for new episode notifications (Owner Only)"""
        # Check if user is owner
        if not self._is_owner(interaction.user.id):
            embed = discord.Embed(
                title="🔒 Access Denied",
                description="Hanya owner bot yang bisa menggunakan command tracking.",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
            
        await interaction.response.defer()
        
        # Record command usage
        self.stats.record_command_usage('track', interaction.user.id, interaction.guild_id)
        
        try:
            # Search for anime first using AniList API
            search_results = await self.anilist_client.search_anime(query, limit=5)
            
            if not search_results:
                embed = discord.Embed(
                    title="❌ Anime Tidak Ditemukan",
                    description=f"Tidak ada anime yang ditemukan untuk '{query}'",
                    color=discord.Color.red()
                )
                await interaction.followup.send(embed=embed)
                return
            
            # Get the first result
            anime = search_results[0]
            anime_id = anime.get('mal_id')
            anime_title = anime.get('title', 'Unknown')
            status = anime.get('status', '').lower()
            
            # Check if anime_id is valid
            if not anime_id or not isinstance(anime_id, int):
                embed = discord.Embed(
                    title="❌ Error",
                    description="Tidak dapat menemukan ID anime yang valid.",
                    color=discord.Color.red()
                )
                await interaction.followup.send(embed=embed)
                return
            
            # Check if anime is trackable (ongoing or upcoming)
            if status not in ['currently airing', 'not yet aired']:
                embed = discord.Embed(
                    title="⚠️ Anime Tidak Bisa Di-Track",
                    description=f"**{anime_title}** sudah selesai tayang.\nHanya anime yang sedang tayang atau akan tayang yang bisa di-track.",
                    color=discord.Color.orange()
                )
                await interaction.followup.send(embed=embed)
                return
            
            # Add to tracking
            success = await self.episode_tracker.add_anime_to_track(anime_id)
            
            # Record tracking action
            self.stats.record_tracking_action('add', anime_id, anime_title, interaction.user.id)
            
            if success:
                embed = discord.Embed(
                    title="✅ Anime Berhasil Di-Track",
                    description=f"**{anime_title}** sekarang akan dipantau untuk episode baru!",
                    color=discord.Color.green()
                )
                embed.add_field(
                    name="📊 Status",
                    value=anime.get('status', 'Unknown'),
                    inline=True
                )
                embed.add_field(
                    name="📺 Episode",
                    value=f"{anime.get('episodes') or 'Ongoing'}",
                    inline=True
                )
                embed.add_field(
                    name="💡 Info",
                    value="Notifikasi akan dikirim ketika ada episode baru via webhook",
                    inline=False
                )
                
                image_url = anime.get('images', {}).get('jpg', {}).get('large_image_url')
                if image_url:
                    embed.set_thumbnail(url=image_url)
            else:
                embed = discord.Embed(
                    title="❌ Gagal Menambah Tracking",
                    description=f"Terjadi error saat menambahkan **{anime_title}** ke tracking.",
                    color=discord.Color.red()
                )
            
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Error in track command: {e}")
            embed = discord.Embed(
                title="❌ Error",
                description="Terjadi error saat mencoba menambah anime ke tracking.",
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed)
    
    @app_commands.command(name="untrack", description="Berhenti tracking episode untuk anime")
    @app_commands.describe(
        query="Nama anime yang ingin dihentikan tracking-nya"
    )
    async def untrack_anime(self, interaction: discord.Interaction, query: str):
        """Stop tracking anime for episode notifications (Owner Only)"""
        # Check if user is owner
        if not self._is_owner(interaction.user.id):
            embed = discord.Embed(
                title="🔒 Access Denied",
                description="Hanya owner bot yang bisa menggunakan command tracking.",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
            
        await interaction.response.defer()
        
        # Record command usage
        self.stats.record_command_usage('untrack', interaction.user.id, interaction.guild_id)
        
        try:
            # Search in tracked anime first
            tracked = self.episode_tracker.get_tracked_anime()
            found_anime = None
            
            for anime_id, anime_info in tracked.items():
                title = anime_info.get('title', '').lower()
                title_english = anime_info.get('title_english', '').lower() if anime_info.get('title_english') else ''
                
                if (query.lower() in title or 
                    (title_english and query.lower() in title_english) or
                    title in query.lower() or
                    (title_english and title_english in query.lower())):
                    found_anime = (anime_id, anime_info)
                    break
            
            if not found_anime:
                embed = discord.Embed(
                    title="❌ Anime Tidak Ditemukan",
                    description=f"Anime '{query}' tidak ditemukan dalam daftar tracking.\nGunakan `/tracklist` untuk melihat anime yang sedang di-track.",
                    color=discord.Color.red()
                )
                await interaction.followup.send(embed=embed)
                return
            
            anime_id, anime_info = found_anime
            anime_title = anime_info.get('title', 'Unknown')
            
            # Remove from tracking
            success = await self.episode_tracker.remove_anime_from_track(anime_id)
            
            # Record tracking action
            self.stats.record_tracking_action('remove', anime_id, anime_title, interaction.user.id)
            
            if success:
                embed = discord.Embed(
                    title="✅ Tracking Dihentikan",
                    description=f"**{anime_title}** berhasil dihapus dari tracking.",
                    color=discord.Color.green()
                )
            else:
                embed = discord.Embed(
                    title="❌ Gagal Menghentikan Tracking",
                    description=f"Terjadi error saat menghapus **{anime_title}** dari tracking.",
                    color=discord.Color.red()
                )
            
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Error in untrack command: {e}")
            embed = discord.Embed(
                title="❌ Error",
                description="Terjadi error saat mencoba menghentikan tracking anime.",
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed)
    
    @app_commands.command(name="tracklist", description="Lihat daftar anime yang sedang di-track")
    async def track_list(self, interaction: discord.Interaction):
        """Show list of tracked anime with detailed info and pagination (Owner Only)"""
        # Check if user is owner
        if not self._is_owner(interaction.user.id):
            embed = discord.Embed(
                title="🔒 Access Denied",
                description="Hanya owner bot yang bisa menggunakan command tracking.",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
            
        await interaction.response.defer()
        
        # Record command usage
        self.stats.record_command_usage('tracklist', interaction.user.id, interaction.guild_id)
        
        try:
            # Force reload data to get latest count
            self.episode_tracker.load_tracked_anime()
            tracked_anime = self.episode_tracker.get_tracked_anime()
            last_episodes = self.episode_tracker.last_episodes
            
            if not tracked_anime:
                embed = discord.Embed(
                    title="📋 Daftar Tracking Kosong",
                    description="Belum ada anime yang di-track untuk notifikasi episode.\n\n💡 **Cara memulai tracking:**\n• `/track [nama anime]` - Track anime secara manual\n• `/autodiscover` - Auto-track anime seasonal populer",
                    color=discord.Color.blue()
                )
                embed.add_field(
                    name="🔍 Tips",
                    value="Gunakan `/infodiscover` untuk melihat anime seasonal yang tersedia",
                    inline=False
                )
                await interaction.followup.send(embed=embed)
                return
            
            # Create pagination view
            view = TrackedAnimeView(tracked_anime, last_episodes, items_per_page=6)
            initial_embed = view.create_embed()
            
            await interaction.followup.send(embed=initial_embed, view=view)
            
        except Exception as e:
            logger.error(f"Error in tracklist command: {e}")
            embed = discord.Embed(
                title="❌ Error",
                description="Terjadi error saat mengambil daftar tracking anime. Silakan coba lagi dalam beberapa saat.",
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed)
    
    @app_commands.command(name="autodiscover", description="Auto-discover dan track anime seasonal yang sedang tayang")
    async def auto_discover(self, interaction: discord.Interaction):
        """Auto-discover seasonal anime and add to tracking (Owner Only)"""
        # Check if user is owner
        if not self._is_owner(interaction.user.id):
            embed = discord.Embed(
                title="🔒 Access Denied",
                description="Hanya owner bot yang bisa menggunakan command tracking.",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
            
        await interaction.response.defer()
        
        # Record command usage
        self.stats.record_command_usage('autodiscover', interaction.user.id, interaction.guild_id)
        
        try:
            # Run auto-discovery
            added_count = await self.episode_tracker.auto_discover_seasonal_anime()
            
            if added_count > 0:
                embed = discord.Embed(
                    title="✅ Auto-Discovery Selesai",
                    description=f"Berhasil menambahkan **{added_count}** anime seasonal ke tracking list!",
                    color=discord.Color.green()
                )
                embed.add_field(
                    name="📊 Kriteria",
                    value="• Score ≥ 6.5/10\n• Popularity ≤ 1000\n• Status: Currently Airing",
                    inline=False
                )
                embed.add_field(
                    name="💡 Info",
                    value="Auto-discovery juga berjalan otomatis setiap hari pada jam 12 siang",
                    inline=False
                )
            else:
                embed = discord.Embed(
                    title="ℹ️ Auto-Discovery Selesai",
                    description="Tidak ada anime baru yang ditambahkan. Semua anime seasonal populer sudah ada di tracking list.",
                    color=discord.Color.blue()
                )
            
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Error in autodiscover command: {e}")
            embed = discord.Embed(
                title="❌ Error",
                description="Terjadi error saat menjalankan auto-discovery.",
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed)
    
    @app_commands.command(name="infodiscover", description="Lihat info anime seasonal yang ditemukan auto-discovery")
    async def info_discover(self, interaction: discord.Interaction):
        """Show info about seasonal anime discovered by auto-discovery (Owner Only)"""
        # Check if user is owner
        if not self._is_owner(interaction.user.id):
            embed = discord.Embed(
                title="🔒 Access Denied",
                description="Hanya owner bot yang bisa menggunakan command tracking.",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
            
        await interaction.response.defer()
        
        # Record command usage
        self.stats.record_command_usage('infodiscover', interaction.user.id, interaction.guild_id)
        
        try:
            # Get current seasonal anime
            seasonal_anime = await self.anilist_client.get_seasonal_anime()
            
            if not seasonal_anime:
                embed = discord.Embed(
                    title="❌ Tidak Ada Data",
                    description="Tidak dapat mengambil data anime seasonal saat ini.",
                    color=discord.Color.red()
                )
                await interaction.followup.send(embed=embed)
                return
            
            # Get tracked anime IDs
            tracked_ids = set(self.episode_tracker.tracked_anime.keys())
            
            # Create pagination view
            view = SeasonalAnimeView(seasonal_anime, tracked_ids, items_per_page=6)
            initial_embed = view.create_embed()
            
            await interaction.followup.send(embed=initial_embed, view=view)
            
        except Exception as e:
            logger.error(f"Error in infodiscover command: {e}")
            embed = discord.Embed(
                title="❌ Error",
                description="Terjadi error saat mengambil info discovery.",
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed)
    
    @app_commands.command(name="progress", description="📺 Lihat progress episode anime yang sedang kamu track")
    @app_commands.describe(
        anime="Nama anime untuk melihat progress spesifik (opsional)"
    )
    async def progress_command(self, interaction: discord.Interaction, anime: Optional[str] = None):
        """Show episode progress and airing schedule for tracked anime"""
        await interaction.response.defer()
        
        # Record command usage
        self.stats.record_command_usage('progress', interaction.user.id, interaction.guild_id)
        
        try:
            if not self.episode_tracker:
                embed = discord.Embed(
                    title="❌ Error",
                    description="Episode tracker tidak tersedia",
                    color=discord.Color.red()
                )
                await interaction.followup.send(embed=embed)
                return
            
            tracked_anime = self.episode_tracker.get_tracked_anime()
            if not tracked_anime:
                embed = discord.Embed(
                    title="📺 Tidak Ada Anime",
                    description="Belum ada anime yang di-track.\nGunakan `/track` untuk menambahkan anime.",
                    color=discord.Color.orange()
                )
                await interaction.followup.send(embed=embed)
                return
            
            # If specific anime requested, show detailed progress
            if anime:
                matching_anime = []
                for anime_id, anime_info in tracked_anime.items():
                    title = anime_info.get('title', '').lower()
                    if anime.lower() in title:
                        matching_anime.append((anime_id, anime_info))
                
                if not matching_anime:
                    embed = discord.Embed(
                        title="❌ Anime Tidak Ditemukan",
                        description=f"Tidak ada anime yang di-track dengan nama '{anime}'",
                        color=discord.Color.red()
                    )
                    await interaction.followup.send(embed=embed)
                    return
                
                # Show detailed progress for first match
                anime_id, anime_info = matching_anime[0]
                await self._show_detailed_progress(interaction, anime_id, anime_info)
                return
            
            # Show progress overview for all tracked anime
            embed = discord.Embed(
                title="📺 Progress Anime Tracking",
                description=f"Menampilkan progress {len(tracked_anime)} anime yang di-track",
                color=discord.Color.blue()
            )
            
            # Sort by status: airing first
            sorted_anime = sorted(tracked_anime.items(), 
                                key=lambda x: (0 if 'airing' in x[1].get('status', '').lower() else 1, x[1].get('title', '')))
            
            currently_airing = []
            completed = []
            
            for anime_id, anime_info in sorted_anime[:10]:  # Limit to 10 for display
                title = anime_info.get('title', 'Unknown')[:30]  # Truncate long titles
                current_ep = self.episode_tracker.last_episodes.get(anime_id, 0)
                total_eps = anime_info.get('episodes') or '?'
                status = anime_info.get('status', 'Unknown')
                
                # Fix: If current_ep equals total_eps and anime is still airing, reset current_ep to 0
                # This fixes the bug where bot was storing total episodes as "watched episodes"
                if (current_ep == total_eps and 
                    status.lower() in ['currently airing', 'airing']):
                    current_ep = 0
                    # Update the tracker data
                    self.episode_tracker.last_episodes[anime_id] = 0
                    self.episode_tracker.save_tracked_anime()
                
                progress_text = f"**{title}**\n📺 {current_ep}/{total_eps} episodes"
                
                if 'airing' in status.lower():
                    currently_airing.append(progress_text)
                else:
                    completed.append(progress_text)
            
            if currently_airing:
                embed.add_field(
                    name="🔴 Sedang Tayang",
                    value="\n\n".join(currently_airing[:5]),
                    inline=False
                )
            
            if completed:
                embed.add_field(
                    name="✅ Selesai",
                    value="\n\n".join(completed[:5]),
                    inline=False
                )
            
            embed.set_footer(text="💡 Gunakan /progress <nama anime> untuk detail lengkap")
            
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Progress command error: {e}")
            embed = discord.Embed(
                title="❌ Error",
                description="Terjadi kesalahan saat mengambil progress",
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed)

    async def _show_detailed_progress(self, interaction: discord.Interaction, anime_id: int, anime_info: dict):
        """Show detailed progress for specific anime"""
        try:
            # Get airing schedule from AniList
            airing_info = await self.anilist_client.get_airing_schedule(anime_id, is_mal_id=True)
            
            title = anime_info.get('title', 'Unknown')
            current_ep = self.episode_tracker.last_episodes.get(anime_id, 0)
            total_eps = anime_info.get('episodes') or '?'
            status = anime_info.get('status', 'Unknown')
            
            # Fix: If current_ep equals total_eps and anime is still airing, reset current_ep to 0
            # This fixes the bug where bot was storing total episodes as "watched episodes"
            if (current_ep == total_eps and 
                status.lower() in ['currently airing', 'airing']):
                current_ep = 0
                # Update the tracker data
                self.episode_tracker.last_episodes[anime_id] = 0
                self.episode_tracker.save_tracked_anime()
            
            embed = discord.Embed(
                title=f"📺 {title}",
                color=discord.Color.green() if 'airing' in status.lower() else discord.Color.blue()
            )
            
            # Progress bar
            if isinstance(total_eps, int) and total_eps > 0:
                progress = (current_ep / total_eps) * 100
                bar_length = 10
                filled = int((progress / 100) * bar_length)
                bar = "█" * filled + "░" * (bar_length - filled)
                embed.add_field(
                    name="Progress",
                    value=f"`{bar}` {progress:.1f}%\n📺 {current_ep}/{total_eps} episodes",
                    inline=False
                )
            else:
                embed.add_field(
                    name="Progress", 
                    value=f"📺 {current_ep} episodes watched",
                    inline=False
                )
            
            # Airing info
            if airing_info and airing_info.get('next_episode'):
                next_ep = airing_info['next_episode']
                countdown = next_ep['countdown']
                
                if countdown['days'] > 0:
                    countdown_text = f"{countdown['days']} hari {countdown['hours']} jam"
                elif countdown['hours'] > 0:
                    countdown_text = f"{countdown['hours']} jam {countdown['minutes']} menit"
                else:
                    countdown_text = f"{countdown['minutes']} menit"
                
                embed.add_field(
                    name="🔴 Episode Berikutnya",
                    value=f"**Episode {next_ep['episode']}**\n⏰ {countdown_text} lagi",
                    inline=True
                )
            elif 'finished' in status.lower():
                embed.add_field(
                    name="✅ Status",
                    value="Anime sudah selesai tayang",
                    inline=True
                )
            else:
                embed.add_field(
                    name="📡 Status",
                    value=status,
                    inline=True
                )
            
            # Additional info
            if anime_info.get('image_url'):
                embed.set_thumbnail(url=anime_info['image_url'])
            
            embed.set_footer(text=f"ID: {anime_id} • Ditambahkan: {anime_info.get('added_date', 'Unknown')[:10]}")
            
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Detailed progress error: {e}")
            embed = discord.Embed(
                title="❌ Error",
                description="Gagal mengambil detail progress anime",
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed)

    @app_commands.command(name="checkepisodes", description="🔄 Manual check untuk episode baru yang sudah keluar")
    async def check_episodes_command(self, interaction: discord.Interaction):
        """Manually trigger episode checking for new releases"""
        # Check if user is owner
        if interaction.user.id != 834308678521847828:
            embed = discord.Embed(
                title="❌ Access Denied",
                description="Command ini hanya untuk owner bot.",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        await interaction.response.defer()
        
        try:
            if not self.episode_tracker:
                embed = discord.Embed(
                    title="❌ Error",
                    description="Episode tracker tidak tersedia",
                    color=discord.Color.red()
                )
                await interaction.followup.send(embed=embed)
                return

            embed = discord.Embed(
                title="🔄 Checking for New Episodes",
                description="Sedang mengecek episode baru untuk semua anime yang di-track...",
                color=discord.Color.blue()
            )
            await interaction.followup.send(embed=embed)
            
            # Run episode check
            await self.episode_tracker.check_for_new_episodes()
            
            # Send result message
            embed = discord.Embed(
                title="✅ Episode Check Complete",
                description="Episode check selesai! Notifikasi sudah dikirim jika ada episode baru.",
                color=discord.Color.green()
            )
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Check episodes command error: {e}")
            embed = discord.Embed(
                title="❌ Error",
                description=f"Terjadi kesalahan: {str(e)}",
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed)

    @app_commands.command(name="resetepisodes", description="🔧 Reset episode count untuk anime yang sedang tayang")
    async def reset_episodes_command(self, interaction: discord.Interaction):
        """Reset episode counts for currently airing anime"""
        # Check if user is owner
        if interaction.user.id != 834308678521847828:
            embed = discord.Embed(
                title="❌ Access Denied", 
                description="Command ini hanya untuk owner bot.",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        await interaction.response.defer()
        
        try:
            if not self.episode_tracker:
                embed = discord.Embed(
                    title="❌ Error",
                    description="Episode tracker tidak tersedia",
                    color=discord.Color.red()
                )
                await interaction.followup.send(embed=embed)
                return

            tracked_anime = self.episode_tracker.get_tracked_anime()
            reset_count = 0
            
            for anime_id, anime_info in tracked_anime.items():
                status = anime_info.get('status', '').lower()
                if 'airing' in status:
                    # Get actual current episode count
                    current_eps = await self.episode_tracker._get_current_episode_count(anime_id)
                    old_count = self.episode_tracker.last_episodes.get(anime_id, 0)
                    
                    # Force reset for currently airing anime to proper episode count
                    if current_eps > 0:
                        self.episode_tracker.last_episodes[anime_id] = current_eps
                        reset_count += 1
                        logger.info(f"Reset {anime_info['title']}: {old_count} -> {current_eps} episodes")
                    else:
                        # If episodes API fails, reset to 0 to allow fresh detection
                        self.episode_tracker.last_episodes[anime_id] = 0
                        reset_count += 1
                        logger.info(f"Reset {anime_info['title']}: {old_count} -> 0 episodes (will detect from scratch)")
            
            if reset_count > 0:
                self.episode_tracker.save_tracked_anime()
            
            embed = discord.Embed(
                title="🔧 Episode Reset Complete",
                description=f"Reset episode count untuk {reset_count} anime yang sedang tayang ke episode count yang akurat.",
                color=discord.Color.green()
            )
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Reset episodes command error: {e}")
            embed = discord.Embed(
                title="❌ Error",
                description=f"Terjadi kesalahan: {str(e)}",
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed)

    @app_commands.command(name="stats", description="Lihat statistik penggunaan bot")
    async def show_stats(self, interaction: discord.Interaction):
        """Show bot usage statistics"""
        await interaction.response.defer()
        
        # Record command usage
        self.stats.record_command_usage('stats', interaction.user.id, interaction.guild_id)
        
        try:
            summary_stats = self.stats.get_summary_stats()
            user_stats = self.stats.get_user_stats(interaction.user.id)
            
            embed = discord.Embed(
                title="📊 Statistik Bot Anime",
                description="Ringkasan penggunaan bot dan aktivitas",
                color=discord.Color.blue()
            )
            
            # General statistics
            embed.add_field(
                name="📈 Statistik Umum",
                value=f"🤖 **Total Commands:** {summary_stats['total_commands']:,}\n"
                      f"👥 **Total Users:** {summary_stats['total_users']:,}\n"
                      f"🔍 **Total Searches:** {summary_stats['total_searches']:,}\n"
                      f"📺 **Tracking Actions:** {summary_stats['total_tracking_actions']:,}",
                inline=True
            )
            
            # Most used commands
            if summary_stats['most_used_commands']:
                most_used = "\n".join([
                    f"/{cmd}: {count:,}x" 
                    for cmd, count in summary_stats['most_used_commands']
                ])
                embed.add_field(
                    name="🏆 Command Populer",
                    value=f"```{most_used}```",
                    inline=True
                )
            
            # User personal stats
            if user_stats:
                embed.add_field(
                    name="👤 Statistik Anda",
                    value=f"📝 **Commands:** {user_stats['total_commands']:,}\n"
                          f"🗓️ **Pertama:** {user_stats['first_used']}\n"
                          f"🕐 **Terakhir:** {user_stats['last_used']}",
                    inline=True
                )
            
            # Daily usage chart (last 7 days)
            daily_usage = summary_stats['daily_usage_7days']
            if daily_usage:
                usage_chart = "\n".join([
                    f"{date}: {'█' * min(count // 5, 20)} {count}" 
                    for date, count in list(daily_usage.items())[:7]
                ])
                embed.add_field(
                    name="📅 Penggunaan Harian (7 hari terakhir)",
                    value=f"```{usage_chart}```",
                    inline=False
                )
            
            # Recent popular searches
            if summary_stats['recent_searches']:
                recent_searches = summary_stats['recent_searches'][-5:]  # Last 5
                searches_text = "\n".join([
                    f"• {search['query'][:30]}{'...' if len(search['query']) > 30 else ''}"
                    for search in recent_searches
                ])
                embed.add_field(
                    name="🔍 Pencarian Terbaru",
                    value=searches_text,
                    inline=False
                )
            
            # Bot info
            if summary_stats['start_date']:
                from datetime import datetime
                start_date = datetime.fromisoformat(summary_stats['start_date'].replace('Z', '+00:00'))
                days_running = (datetime.now() - start_date).days
                embed.set_footer(
                    text=f"Bot berjalan selama {days_running} hari • Data tracking dimulai: {start_date.strftime('%d/%m/%Y')}"
                )
            
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Error in stats command: {e}")
            embed = discord.Embed(
                title="❌ Error",
                description="Terjadi error saat mengambil statistik bot.",
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed)
    
    @app_commands.command(name="recommend", description="Dapatkan rekomendasi anime berdasarkan genre atau rating tinggi")
    @app_commands.describe(
        genre="Genre anime yang diinginkan (opsional)",
        min_score="Score minimum (1-10, default: 8.0)"
    )
    async def recommend_anime(
        self, 
        interaction: discord.Interaction, 
        genre: Optional[str] = None,
        min_score: float = 8.0
    ):
        """Get anime recommendations based on genre or high ratings"""
        try:
            await interaction.response.defer()
        except discord.errors.DiscordServerError:
            # Handle Discord server errors gracefully
            import asyncio
            await asyncio.sleep(1)
            try:
                await interaction.followup.send("🔄 Mencoba ulang...", ephemeral=True)
            except:
                return
        except Exception as e:
            logger.error(f"Error deferring interaction: {e}")
            return
        
        # Record command usage
        self.stats.record_command_usage('recommend', interaction.user.id, interaction.guild_id)
        
        try:
            # Search for anime with proper filtering
            if genre:
                # Use dedicated genre search with score filtering
                search_results = await self.anilist_client.search_by_genre(genre, min_score, limit=20)
                title_suffix = f" - Genre: {genre.title()}"
                logger.info(f"Genre search for '{genre}' with min_score {min_score} returned {len(search_results) if search_results else 0} results")
                
                # If no results with genre filter, try broader search
                if not search_results:
                    search_results = await self.anilist_client.search_anime(f"{genre} anime", limit=15)
                    if search_results:
                        # Filter manually if API search doesn't support filtering
                        search_results = [
                            anime for anime in search_results 
                            if anime.get('score') is not None and float(anime.get('score', 0)) >= (min_score or 8.0)
                        ]
                        logger.info(f"Fallback search for '{genre}' returned {len(search_results)} results after filtering")
            else:
                # Get top rated anime directly with filtering
                search_results = await self.anilist_client.get_top_rated_anime(min_score, limit=20)
                title_suffix = " - Top Rated"
                logger.info(f"Top rated search with min_score {min_score} returned {len(search_results) if search_results else 0} results")
            
            if not search_results:
                # Try with lower score to show what's available
                if genre and min_score > 8.0:
                    fallback_results = await self.anilist_client.search_by_genre(genre, 8.0, limit=5)
                    if fallback_results:
                        best_score = max(anime.get('score', 0) for anime in fallback_results)
                        embed = discord.Embed(
                            title="❌ Rating Terlalu Tinggi",
                            description=f"Tidak ditemukan anime **{genre}** dengan rating ≥{min_score}/10.\n\n"
                                       f"🎯 **Score tertinggi untuk genre ini: {best_score}/10**\n"
                                       f"💡 Coba turunkan minimum score atau gunakan `/recommend {genre} {best_score}`",
                            color=discord.Color.orange()
                        )
                        
                        # Show top 3 available anime
                        top_anime = fallback_results[:3]
                        for i, anime in enumerate(top_anime, 1):
                            embed.add_field(
                                name=f"#{i} {anime.get('title', 'Unknown')} ({anime.get('score', 0)}/10)",
                                value=f"📺 {anime.get('episodes', 'Unknown')} episodes | 📡 {anime.get('status', 'Unknown')}",
                                inline=False
                            )
                    else:
                        embed = discord.Embed(
                            title="❌ Tidak Ada Rekomendasi",
                            description=f"Tidak ditemukan anime dengan genre **{genre}**.\nCoba genre lain seperti: Action, Comedy, Drama, Fantasy.",
                            color=discord.Color.red()
                        )
                else:
                    embed = discord.Embed(
                        title="❌ Tidak Ada Rekomendasi",
                        description=f"Tidak ditemukan anime {'dengan genre ' + genre + ' ' if genre else ''}dengan rating minimum {min_score}/10.\nCoba turunkan rating minimum atau coba genre lain.",
                        color=discord.Color.red()
                    )
                await interaction.followup.send(embed=embed)
                return
            
            # Already filtered by API, just sort by score
            search_results.sort(key=lambda x: x.get('score') or 0, reverse=True)
            
            # Take top 5 recommendations
            recommendations = search_results[:5]
            logger.info(f"Showing {len(recommendations)} recommendations from {len(search_results)} total results")
            
            embed = discord.Embed(
                title=f"🌟 Rekomendasi Anime{title_suffix}",
                description=f"Rating minimum: {min_score}/10 | Menampilkan {len(recommendations)} anime terbaik",
                color=discord.Color.gold()
            )
            
            for i, anime in enumerate(recommendations, 1):
                title = anime.get('title', 'Unknown')
                score = anime.get('score', 0)
                episodes = anime.get('episodes', 'Unknown')
                status = anime.get('status', 'Unknown')
                synopsis = anime.get('synopsis', '')
                
                # Truncate synopsis
                if synopsis and len(synopsis) > 150:
                    synopsis = synopsis[:150] + "..."
                
                value = []
                if score and score > 0:
                    value.append(f"⭐ **Score:** {score}/10")
                if episodes and str(episodes) != '0' and episodes != 'Unknown':
                    value.append(f"📺 **Episodes:** {episodes}")
                if status:
                    value.append(f"📡 **Status:** {status.title()}")
                    
                # Add genres if available
                genres = anime.get('genres', [])
                if genres and isinstance(genres, list):
                    genre_names = []
                    for g in genres[:3]:  # Show max 3 genres
                        if isinstance(g, dict):
                            genre_names.append(g.get('name', ''))
                        else:
                            genre_names.append(str(g))
                    if genre_names:
                        value.append(f"🏷️ **Genres:** {', '.join(genre_names)}")
                
                if synopsis:
                    value.append(f"\n*{synopsis}*")
                
                embed.add_field(
                    name=f"#{i} {title}",
                    value="\n".join(value) if value else "Informasi tidak tersedia",
                    inline=False
                )
            
            # Add tips
            embed.add_field(
                name="💡 Tips",
                value="• Gunakan parameter `genre` untuk rekomendasi spesifik\n"
                      "• Sesuaikan `min_score` untuk filter rating\n"
                      "• Gunakan `/search [judul]` untuk info detail",
                inline=False
            )
            
            embed.set_footer(
                text=f"Menampilkan {len(recommendations)} dari {len(search_results)} anime yang ditemukan"
            )
            
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Error in recommend command: {e}")
            embed = discord.Embed(
                title="❌ Error",
                description="Terjadi error saat mengambil rekomendasi anime.",
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed)
    
    @app_commands.command(name="export", description="Export data tracking anime ke format JSON (Owner Only)")
    async def export_data(self, interaction: discord.Interaction):
        """Export tracking data to JSON format (Owner Only)"""
        # Check if user is owner
        if not self._is_owner(interaction.user.id):
            embed = discord.Embed(
                title="🔒 Access Denied",
                description="Hanya owner bot yang bisa menggunakan command ini.",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
            
        await interaction.response.defer()
        
        # Record command usage
        self.stats.record_command_usage('export', interaction.user.id, interaction.guild_id)
        
        try:
            # Get all data for export
            tracked_anime = self.episode_tracker.get_tracked_anime()
            last_episodes = self.episode_tracker.last_episodes
            stats_summary = self.stats.get_summary_stats()
            
            from datetime import datetime
            
            export_data = {
                'export_info': {
                    'timestamp': datetime.now().isoformat(),
                    'version': '1.0',
                    'bot_name': 'Discord Anime Bot'
                },
                'tracked_anime': tracked_anime,
                'last_episodes': last_episodes,
                'statistics': stats_summary
            }
            
            # Save to file
            import json
            export_filename = f"anime_bot_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            
            with open(export_filename, 'w', encoding='utf-8') as f:
                json.dump(export_data, f, indent=2, ensure_ascii=False)
            
            embed = discord.Embed(
                title="✅ Export Berhasil",
                description=f"Data bot berhasil di-export ke file: `{export_filename}`",
                color=discord.Color.green()
            )
            
            embed.add_field(
                name="📊 Data yang Di-export",
                value=f"🎯 **Tracked Anime:** {len(tracked_anime)}\n"
                      f"📺 **Episode Records:** {len(last_episodes)}\n"
                      f"📈 **Total Commands:** {stats_summary['total_commands']:,}\n"
                      f"👥 **Total Users:** {stats_summary['total_users']:,}",
                inline=False
            )
            
            embed.add_field(
                name="💾 File Export",
                value=f"📄 **Filename:** {export_filename}\n"
                      f"📁 **Location:** Root directory\n"
                      f"🗃️ **Format:** JSON",
                inline=False
            )
            
            embed.set_footer(text="File export dapat digunakan untuk backup atau migrate data")
            
            # Also send the file as attachment
            try:
                with open(export_filename, 'rb') as f:
                    file = discord.File(f, filename=export_filename)
                    await interaction.followup.send(embed=embed, file=file)
            except:
                await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Error in export command: {e}")
            embed = discord.Embed(
                title="❌ Error",
                description="Terjadi error saat export data.",
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed)
    
    @app_commands.command(name="cleanup", description="Membersihkan data statistik lama (Owner Only)")
    @app_commands.describe(
        days="Jumlah hari data yang akan disimpan (default: 30)"
    )
    async def cleanup_stats(self, interaction: discord.Interaction, days: Optional[int] = 30):
        """Clean up old statistical data (Owner Only)"""
        # Check if user is owner
        if not self._is_owner(interaction.user.id):
            embed = discord.Embed(
                title="🔒 Access Denied",
                description="Hanya owner bot yang bisa menggunakan command ini.",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return
            
        await interaction.response.defer()
        
        # Record command usage
        self.stats.record_command_usage('cleanup', interaction.user.id, interaction.guild_id)
        
        try:
            # Validate days parameter
            if days is None:
                days = 30
            if days < 1 or days > 365:
                embed = discord.Embed(
                    title="❌ Parameter Tidak Valid",
                    description="Jumlah hari harus antara 1-365.",
                    color=discord.Color.red()
                )
                await interaction.followup.send(embed=embed)
                return
            
            # Get stats before cleanup
            old_stats = self.stats.get_summary_stats()
            old_searches = len(self.stats.stats.get('searches', []))
            old_tracking_history = len(self.stats.stats.get('tracking_history', []))
            
            # Run cleanup
            self.stats.cleanup_old_data(days_to_keep=days or 30)
            
            # Get stats after cleanup
            new_stats = self.stats.get_summary_stats()
            new_searches = len(self.stats.stats.get('searches', []))
            new_tracking_history = len(self.stats.stats.get('tracking_history', []))
            
            # Calculate cleaned data
            searches_cleaned = old_searches - new_searches
            tracking_cleaned = old_tracking_history - new_tracking_history
            
            embed = discord.Embed(
                title="🧹 Cleanup Selesai",
                description=f"Data statistik lebih dari {days} hari telah dibersihkan.",
                color=discord.Color.green()
            )
            
            embed.add_field(
                name="📊 Data yang Dibersihkan",
                value=f"🔍 **Searches:** {searches_cleaned:,} records\n"
                      f"📺 **Tracking History:** {tracking_cleaned:,} records\n"
                      f"📅 **Daily Usage:** Data lama",
                inline=False
            )
            
            embed.add_field(
                name="📈 Data Tersisa",
                value=f"🔍 **Searches:** {new_searches:,} records\n"
                      f"📺 **Tracking History:** {new_tracking_history:,} records\n"
                      f"🤖 **Commands:** {new_stats['total_commands']:,}",
                inline=False
            )
            
            embed.set_footer(text=f"Cleanup dilakukan untuk data lebih dari {days} hari")
            
            await interaction.followup.send(embed=embed)
            
        except Exception as e:
            logger.error(f"Error in cleanup command: {e}")
            embed = discord.Embed(
                title="❌ Error",
                description="Terjadi error saat cleanup data.",
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed)

async def setup_commands(bot):
    """Setup all commands for the bot"""
    await bot.add_cog(AnimeCommands(bot))
    logger.info("Anime commands loaded successfully")
