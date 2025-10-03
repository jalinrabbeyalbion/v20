# Albion Online Discord Bot

## Overview

A professional multilingual Discord bot designed specifically for Albion Online guilds. The bot provides comprehensive guild management features including real-time market price lookup, member balance tracking, regear request management, CTA (Call to Arms) coordination, role selection systems, and fine management. Built with discord.py 2.6.3 and Python 3.11, the bot supports 9 languages and serves as a complete guild operations platform.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Core Framework
- **Discord Integration**: Built on discord.py 2.6.3 with slash commands (app_commands) for modern Discord UI/UX
- **Asynchronous Design**: Fully async architecture using asyncio for concurrent operations and responsive bot behavior
- **Command System**: Slash command-based interface with role-based permission controls (Owner, Admin, Manager, Member tiers)

### Data Management
- **JSON-based Storage**: Lightweight file-based persistence for:
  - User balances (`balances.json` implied)
  - Role selection state (`role_selection_data.json`)
  - Translation strings (`bot-language/translations.json`)
  - CTA thread tracking
- **No Database**: Architecture choice to keep deployment simple and avoid external database dependencies
- **In-Memory Caching**: Market items data cached in memory after HTTP fetch for fast lookups

### External API Integration
- **Albion Online Market Data**: 
  - Fetches live market prices from Albion Online's official API
  - Downloads and caches item definitions from `ao-data/ao-bin-dumps` GitHub repository
  - Real-time price queries across 6 cities (Bridgewatch, Thetford, Lymhurst, Fort Sterling, Martlock, Brecilien)
  - Quality tier system (1-5: Normal to Masterpiece)

### Internationalization (i18n)
- **Multi-language Support**: 9 languages with complete translation coverage
- **Translation System**: JSON-based key-value translation files loaded at runtime
- **Dynamic Font Selection**: Language-specific font loading for image generation (PIL/Pillow)
- **Global Language State**: Bot-wide language setting controlled by owner

### Image Generation
- **Market Price Tables**: Uses Pillow (PIL) to generate visual price comparison tables
- **Custom Fonts**: Font files (.ttf) stored in root directory for text rendering
- **Async Image Processing**: ThreadPoolExecutor for non-blocking image generation

### Permission Architecture
- **Three-Tier System**:
  1. **Owner Commands**: Server owner only (`/bot-install`, `/bot-delete`, `/balance-reset`)
  2. **Admin/Manager Commands**: Guild leadership (`/regear-pay`, `/cta-open`, `/cta-close`, balance management)
  3. **Member Commands**: All users (`/balance-check`, `/lb`, `/build-price`)
- **Special Permissions**: Fine system with custom permission tracking (member and role-based)

### CTA (Call to Arms) System
- **Thread-based Organization**: Creates dated threads in role-specific channels
- **Unified Management**: Dropdown-based selection interface for closing multiple CTAs
- **Auto-mention System**: Automatic role tagging when closing CTAs
- **Date/Time Formatting**: Standardized "DD/MM/YYYY HH:MM" format for thread names

### Role Selection System
- **Persistent Message**: Single message with reaction buttons for role assignment
- **Game Roles**: Six Albion-specific roles (DPS, Healer, Tank, Support, BM, Bomb)
- **Emoji Mapping**: Direct emoji-to-role mapping stored in constants
- **State Persistence**: Message/channel IDs saved to JSON for bot restarts

### Error Handling & User Experience
- **Simplified Error Messages**: Clean, non-technical error responses
- **No Auto-suggestions**: Removed noisy item suggestion system (v18 improvement)
- **Autocomplete Support**: Command parameter autocompletion for better UX
- **Fuzzy Matching**: Item name similarity matching using `difflib` for search queries

### Project Structure
```
/
├── src/main.py                    # Main bot code
├── bot-language/
│   ├── translations.json          # i18n strings
│   └── *.ttf                      # Font files
├── docs/                          # Documentation
│   ├── CHANGELOG.md
│   ├── HOW_TO_USE.md
│   └── CONTRIBUTING.md
├── role_selection_data.json       # Role system state
└── pyproject.toml                 # Project config
```

## External Dependencies

### Third-party Libraries
- **discord.py 2.6.3**: Primary Discord API wrapper
- **aiohttp**: Async HTTP client for Albion API requests
- **Pillow (PIL)**: Image generation for price tables
- **asyncio**: Built-in async runtime

### External APIs & Services
- **Albion Online Market API**: Real-time market price data
- **GitHub (ao-data/ao-bin-dumps)**: Item definitions and metadata
  - URL: `https://raw.githubusercontent.com/ao-data/ao-bin-dumps/refs/heads/master/formatted/items.json`

### Discord Platform Features
- **Slash Commands**: Modern command interface via app_commands
- **Threads**: Used for CTA organization
- **Embeds**: Rich message formatting
- **Buttons/Dropdowns**: Interactive UI components (role selection, CTA management)
- **File Attachments**: Support for regear request uploads (up to 5 files)

### Environment Configuration
- **Required Environment Variable**: `DISCORD_BOT_TOKEN` for bot authentication
- **No Database Setup**: Zero external database dependencies
- **No Additional Services**: Self-contained deployment model