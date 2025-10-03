"""
Discord command handlers for the Albion Online bot
"""

from .balance_commands import setup_balance_commands
from .regear_commands import setup_regear_commands
from .cta_commands import setup_cta_commands
from .multa_commands import setup_multa_commands
from .bot_commands import setup_bot_commands
from .price_commands import setup_price_commands

__all__ = [
    "setup_balance_commands",
    "setup_regear_commands",
    "setup_cta_commands",
    "setup_multa_commands",
    "setup_bot_commands",
    "setup_price_commands",
]
