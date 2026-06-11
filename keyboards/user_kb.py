"""Mijoz uchun klaviaturalar."""
from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

BTN_CATALOG = "🛍 Katalog"
BTN_SEARCH = "🔍 Qidirish"
BTN_CART = "🛒 Savat"
BTN_MY_ORDERS = "📦 Buyurtmalarim"
BTN_RECS = "🔥 Tavsiyalar"
BTN_INFO = "ℹ️ Ma'lumot"
BTN_ASK = "💬 Savol berish"
BTN_FEEDBACK = "✍️ Fikr bildirish"
BTN_CONTACT = "☎️ Aloqa"

BTN_CANCEL = "❌ Bekor qilish"
BTN_SKIP = "⏭ O'tkazib yuborish"
BTN_SHARE_PHONE = "📱 Raqamni yuborish"
BTN_PICKUP = "🏬 Do'kondan olib ketaman"


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_CATALOG), KeyboardButton(text=BTN_SEARCH)],
            [KeyboardButton(text=BTN_CART), KeyboardButton(text=BTN_MY_ORDERS)],
            [KeyboardButton(text=BTN_RECS), KeyboardButton(text=BTN_INFO)],
            [KeyboardButton(text=BTN_ASK), KeyboardButton(text=BTN_FEEDBACK)],
            [KeyboardButton(text=BTN_CONTACT)],
        ],
        resize_keyboard=True,
    )


def cancel_kb(skip: bool = False) -> ReplyKeyboardMarkup:
    rows = []
    if skip:
        rows.append([KeyboardButton(text=BTN_SKIP)])
    rows.append([KeyboardButton(text=BTN_CANCEL)])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


def phone_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_SHARE_PHONE, request_contact=True)],
            [KeyboardButton(text=BTN_CANCEL)],
        ],
        resize_keyboard=True,
    )


def address_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_PICKUP)],
            [KeyboardButton(text=BTN_CANCEL)],
        ],
        resize_keyboard=True,
    )
