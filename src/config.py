"""
Configuration loader and environment variables management
"""

import os
from typing import Optional


class Config:
    """Centralized configuration management"""

    def __init__(self):
        self.DISCORD_BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN")
        if not self.DISCORD_BOT_TOKEN:
            raise ValueError("DISCORD_BOT_TOKEN environment variable is required")

        self.CITIES = [
            "Bridgewatch",
            "Thetford",
            "Lymhurst",
            "Fort Sterling",
            "Martlock",
            "Brecilien",
        ]

        self.ITEMS_JSON_URL = "https://raw.githubusercontent.com/ao-data/ao-bin-dumps/refs/heads/master/formatted/items.json"

        self.ROLE_EMOJI_MAPPING = {
            "⚔️": "⚔️ DPS",
            "💚": "💚 Healer",
            "🔵": "🔵 Tank",
            "🟡": "🟡 Support",
            "🐴": "🐴 BM",
            "💣": "💣 Bomb",
        }

        self.ROLE_SELECTION_DATA_FILE = "role_selection_data.json"
        self.BALANCE_DATA_FILE = "balance_data.json"
        self.MULTA_PERMISSIONS_FILE = "multa_permissions.json"

        self.DEFAULT_LANGUAGE = "EN-US"

    @property
    def token(self) -> str:
        """Get Discord bot token"""
        return self.DISCORD_BOT_TOKEN


config = Config()
