"""
Balance management service
"""

from typing import Dict
from ..database.json_storage import JSONStorage


class BalanceService:
    """Manages user balance operations"""

    def __init__(self, storage: JSONStorage):
        self.storage = storage
        self.balance_data: Dict[str, int] = {}
        self.load()

    def load(self) -> None:
        """Load balance data from storage"""
        self.balance_data = self.storage.load_balance_data()

    def save(self) -> bool:
        """Save balance data to storage"""
        return self.storage.save_balance_data(self.balance_data)

    def get_balance(self, user_id: int) -> int:
        """Get balance for a user"""
        return self.balance_data.get(str(user_id), 0)

    def add_balance(self, user_id: int, amount: int) -> int:
        """Add balance to a user"""
        user_key = str(user_id)
        current = self.balance_data.get(user_key, 0)
        self.balance_data[user_key] = current + amount
        self.save()
        return self.balance_data[user_key]

    def remove_balance(self, user_id: int, amount: int) -> int:
        """Remove balance from a user"""
        user_key = str(user_id)
        current = self.balance_data.get(user_key, 0)
        self.balance_data[user_key] = current - amount
        self.save()
        return self.balance_data[user_key]

    def set_balance(self, user_id: int, amount: int) -> int:
        """Set balance for a user"""
        user_key = str(user_id)
        self.balance_data[user_key] = amount
        self.save()
        return self.balance_data[user_key]

    def reset_all(self) -> None:
        """Reset all balances to zero"""
        self.balance_data = {}
        self.save()

    def get_all_balances(self) -> Dict[str, int]:
        """Get all user balances"""
        return self.balance_data.copy()

    def get_leaderboard(self) -> list:
        """Get sorted leaderboard of balances"""
        return sorted(
            [(int(uid), bal) for uid, bal in self.balance_data.items()],
            key=lambda x: x[1],
            reverse=True,
        )
