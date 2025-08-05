# Discord Anime Tracker
# Overview

This is a comprehensive Discord bot and web dashboard for anime tracking that provides advanced episode progress monitoring similar to AniList's web functionality. The bot uses Discord.py with AniList GraphQL API for accurate anime data and features real-time episode tracking, airing schedules, countdown timers, and comprehensive progress management through both Discord slash commands and a modern web interface.

# User Preferences

Preferred communication style: Simple, everyday language in Indonesian (Bahasa Indonesia).

# System Architecture

## Bot Framework Architecture
The application uses Discord.py with a command-based architecture built on top of Discord's slash command system. The main bot class (`AnimeBot`) extends `commands.Bot` and implements proper setup hooks for command synchronization and bot initialization.

## Command Structure
Commands are organized using Discord.py's Cog system for modularity and clean separation of concerns. The `AnimeCommands` cog handles all anime-related slash commands with proper parameter validation and error handling.

## API Integration Pattern
The bot implements a dedicated API client (`JikanAPIClient`) that handles all external API communication with the Jikan API. This client includes built-in rate limiting (1 request per second) to respect API constraints and proper session management using aiohttp for asynchronous HTTP requests.

## Search Algorithm Enhancement (Updated August 2025)
The search system has been enhanced with intelligent ranking algorithms that prioritize exact matches and relevant results. The bot now uses multi-level similarity scoring (1000 points for exact matches, 800+ for all query words found, etc.) and avoids API ordering parameters that can interfere with relevance, ensuring users get the most accurate anime search results.

## Access Control System (Updated August 2025)
Episode tracking commands (`/track`, `/untrack`, `/tracklist`, `/autodiscover`) are restricted to owner-only access (User ID: 834308678521847828). This prevents unauthorized users from managing the tracking system while keeping the `/search` command publicly available. Non-owner users receive an "Access Denied" message when attempting to use restricted commands.

## Auto-Discovery System (Updated August 2025)
The bot features an intelligent auto-discovery system that automatically finds and tracks popular seasonal anime without manual input. The system runs on startup and daily at noon, using criteria like score ≥ 6.5/10 or popularity ≤ 1000 to filter quality anime. The `/autodiscover` command allows manual triggering of the discovery process, making anime tracking effortless for users.

## Pagination System (Updated August 2025)
The bot features interactive pagination systems for both `/infodiscover` and `/tracklist` commands. The `/infodiscover` command allows browsing seasonal anime with Previous/Next buttons, while the enhanced `/tracklist` command now provides detailed tracking information with progress bars, episode counts, and status indicators. Both systems display 6 items per page with Info buttons for accessing help and criteria information.

## Enhanced Tracking List Display (Updated August 2025)
The `/tracklist` command has been upgraded from a simple list to a comprehensive tracking dashboard. It now features detailed anime information including progress bars showing episode completion percentage, status indicators with emojis, English titles, addition dates, and interactive pagination. The system displays tracking statistics and provides helpful guidance for users to manage their anime tracking effectively.

## Advanced Statistics System (Updated August 2025)
The bot now includes a comprehensive statistics tracking system that monitors all user interactions, command usage, search queries, and tracking activities. The system provides detailed analytics through the `/stats` command, including daily usage charts, popular commands, user-specific statistics, and recent activity summaries. All statistical data is automatically managed with cleanup capabilities to maintain optimal performance.

## Enhanced Recommendation Engine (Updated August 2025)  
The `/recommend` command now provides precise anime recommendations using AniList's GraphQL API with dedicated genre filtering and score-based search. The system uses proper API filters (`genre_in`, `averageScore_greater`) instead of text-based searches, ensuring accurate results. Users can specify any genre (Romance, Action, Comedy, etc.) and minimum score (default 8.0/10) to get exactly what they're looking for, with fallback mechanisms for broader searches when strict filtering yields no results.

## Data Management & Export Features (Updated August 2025)
The bot includes robust data management capabilities with `/export` command for JSON backup generation and `/cleanup` command for statistical data maintenance. These features allow complete data portability and automated cleanup of historical records while preserving important tracking information and usage statistics.

## Advanced Episode Progress Tracking System (Updated August 2025)
The bot now features comprehensive episode progress tracking similar to AniList's web functionality, providing real-time episode monitoring, airing schedules, and countdown timers. The `/progress` Discord command displays detailed progress bars, current episode counts, and next episode air dates with precise countdown timers. The web dashboard includes a dedicated Progress page with live countdown timers, progress bars, airing status indicators, and interactive progress management. This system uses AniList's GraphQL API to fetch accurate airing schedule data including next episode timestamps and time-until-airing calculations.

**Bug Fix (August 2025)**: Fixed critical episode count synchronization issue where currently airing anime displayed total episodes as watched episodes instead of actual progress. Both Discord commands and web dashboard now apply consistent correction logic that resets incorrect episode counts to 0 for currently airing anime, ensuring accurate progress tracking across all interfaces.

**Episode Tracking Enhancement (August 2025)**: Upgraded episode tracking system to use AniList GraphQL API as primary source for accurate episode data, with Jikan API as fallback. The system now uses AniList's airing schedule data to get precise current episode counts and next episode information. Includes automatic correction for incorrect stored data, manual commands (`/checkepisodes`, `/resetepisodes`) for owner maintenance, and Discord webhook notifications when new episodes are detected. Fixed JavaScript syntax errors in web dashboard for proper functionality.

## Enhanced Web Dashboard with Modern UI (Updated August 2025)
The bot features a comprehensive Flask-based web dashboard running on port 5000 with upgraded glassmorphism design using Inter font family. New features include dedicated tracking, analytics, and progress pages with toast notification system, search functionality, auto-refresh capabilities, and real-time statistics updates. The Progress page provides visual episode tracking with countdown timers, progress bars, and interactive episode management. The interface provides complete monitoring of tracking activities, seasonal anime discovery, command usage analytics, and user activity metrics with responsive design for optimal experience across all devices.

## Advanced Error Handling & Recovery (Updated August 2025)
The architecture includes comprehensive error handling at multiple levels:
- Enhanced Discord API error handling with retry mechanisms for 503 server errors
- API-level error handling for network failures and invalid responses with graceful fallbacks
- Command-level error handling for user input validation and timeout management
- Web dashboard error boundaries with user-friendly error messages and recovery options
- Bot-level logging and monitoring for debugging and maintenance with real-time status updates

## Response Formatting
The bot uses Discord's rich embed system to format responses with structured information display, including thumbnails, organized fields, and color-coded status indicators for better user experience.

## Configuration Management
Environment variables are used for sensitive configuration like bot tokens, loaded through python-dotenv for secure credential management.

# External Dependencies

## Discord API
- **discord.py**: Primary framework for Discord bot functionality and slash command implementation
- **Discord Developer Portal**: Required for bot token generation and application management

## Anime Data Sources
- **AniList GraphQL API**: Primary data source providing comprehensive anime database access with real-time data
- **Jikan API (v4)**: Secondary/fallback API for MyAnimeList data when AniList is unavailable
- **MyAnimeList**: Underlying data source for additional anime information and metadata

## HTTP Client
- **aiohttp**: Asynchronous HTTP client for efficient API requests with proper timeout and session management

## Environment Management
- **python-dotenv**: Secure environment variable management for configuration and credentials

## Runtime Requirements
- **Python 3.8+**: Minimum runtime environment
- **Internet connectivity**: Required for real-time API access to external services
