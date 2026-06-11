"""Bot sozlamalari — .env faylidan o'qiladi."""
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN: str = os.getenv("BOT_TOKEN", "").strip()
ADMIN_IDS: tuple[int, ...] = tuple(
    int(x) for x in re.split(r"[,\s]+", os.getenv("ADMIN_IDS", "").strip()) if x.isdigit()
)
TIMEZONE: str = os.getenv("TIMEZONE", "Asia/Tashkent").strip()
DB_PATH: str = os.getenv("DB_PATH", "data/shop.db").strip()
DAILY_REPORT_HOUR: int = int(os.getenv("DAILY_REPORT_HOUR", "21"))
LOW_STOCK_DEFAULT: int = int(os.getenv("LOW_STOCK_DEFAULT", "5"))
CURRENCY: str = os.getenv("CURRENCY", "so'm").strip()


def validate() -> None:
    """Ishga tushirishdan oldin majburiy sozlamalarni tekshiradi."""
    errors = []
    if not BOT_TOKEN:
        errors.append(
            "BOT_TOKEN kiritilmagan — @BotFather dan token oling va .env fayliga yozing."
        )
    if not ADMIN_IDS:
        errors.append(
            "ADMIN_IDS kiritilmagan — o'z Telegram ID raqamingizni .env fayliga yozing "
            "(ID ni @userinfobot orqali bilib olishingiz mumkin)."
        )
    if errors:
        for e in errors:
            print(f"❌ XATO: {e}", file=sys.stderr)
        sys.exit(1)
    parent = Path(DB_PATH).parent
    if str(parent) not in ("", "."):
        parent.mkdir(parents=True, exist_ok=True)
