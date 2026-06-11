"""Maxsus filtrlar."""
from aiogram.filters import BaseFilter

import config


class IsAdmin(BaseFilter):
    """Faqat .env dagi ADMIN_IDS ro'yxatidagi foydalanuvchilarni o'tkazadi."""

    async def __call__(self, event) -> bool:
        user = getattr(event, "from_user", None)
        return bool(user and user.id in config.ADMIN_IDS)
