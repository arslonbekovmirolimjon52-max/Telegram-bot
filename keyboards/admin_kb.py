"""Admin uchun klaviaturalar."""
from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

A_PRODUCTS = "📦 Mahsulotlar"
A_CATS = "🗂 Kategoriyalar"
A_STOCK_IN = "📥 Kirim qilish"
A_SALE = "💵 Tezkor sotuv"
A_ORDERS = "🧾 Buyurtmalar"
A_STATS = "📊 Statistika"
A_BROADCAST = "📣 Xabar yuborish"
A_CLIENTS = "👥 Mijozlar"
A_SETTINGS = "⚙️ Sozlamalar"
A_USERMODE = "👤 Mijoz rejimi"


def admin_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=A_PRODUCTS), KeyboardButton(text=A_CATS)],
            [KeyboardButton(text=A_STOCK_IN), KeyboardButton(text=A_SALE)],
            [KeyboardButton(text=A_ORDERS), KeyboardButton(text=A_STATS)],
            [KeyboardButton(text=A_BROADCAST), KeyboardButton(text=A_CLIENTS)],
            [KeyboardButton(text=A_SETTINGS), KeyboardButton(text=A_USERMODE)],
        ],
        resize_keyboard=True,
    )
