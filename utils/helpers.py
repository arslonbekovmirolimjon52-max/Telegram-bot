"""Formatlash va boshqa mayda yordamchi funksiyalar."""
import html
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message

import config

TZ = ZoneInfo(config.TIMEZONE)

STATUS_LABELS = {
    "new": "🆕 Yangi",
    "confirmed": "✅ Tasdiqlangan",
    "delivered": "📦 Yetkazilgan",
    "cancelled": "❌ Bekor qilingan",
}
SOURCE_LABELS = {"bot": "🤖 Bot orqali", "shop": "🏪 Do'kondan"}


def now() -> datetime:
    return datetime.now(TZ)


def now_str() -> str:
    return now().strftime("%Y-%m-%d %H:%M:%S")


def today_start_str() -> str:
    return now().strftime("%Y-%m-%d") + " 00:00:00"


def days_ago_str(days: int) -> str:
    return (now() - timedelta(days=days)).strftime("%Y-%m-%d") + " 00:00:00"


def fmt_dt(value: str) -> str:
    """'2026-06-11 14:30:00' -> '11.06.2026 14:30'."""
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").strftime("%d.%m.%Y %H:%M")
    except (TypeError, ValueError):
        return value or "-"


def esc(text) -> str:
    """HTML belgilarini xavfsiz ko'rinishga keltiradi."""
    return html.escape(str(text)) if text is not None else ""


def fmt_money(value) -> str:
    """12500 -> '12 500 so'm'."""
    value = float(value or 0)
    if value == int(value):
        s = f"{int(value):,}"
    else:
        s = f"{value:,.2f}"
    return s.replace(",", " ") + f" {config.CURRENCY}"


def parse_money(text: str) -> float | None:
    """'12 000', '12000', "12'000" kabi yozuvlarni songa aylantiradi."""
    t = (text or "").strip().replace(" ", "").replace(",", "").replace("'", "")
    try:
        v = float(t)
    except ValueError:
        return None
    return v if 0 <= v < 10**12 else None


def parse_int(text: str) -> int | None:
    t = (text or "").strip().replace(" ", "")
    if t.isdigit():
        v = int(t)
        return v if v < 10**9 else None
    return None


def norm_phone(text: str) -> str | None:
    """Telefon raqamini tekshiradi va tozalaydi; noto'g'ri bo'lsa None."""
    t = re.sub(r"[ \-()]", "", text or "")
    return t if re.fullmatch(r"\+?\d{7,15}", t) else None


def status_label(status: str) -> str:
    return STATUS_LABELS.get(status, status)


async def safe_edit(message: Message, text: str, kb=None) -> Message:
    """Xabarni tahrirlaydi; rasm bo'lsa yoki tahrirlab bo'lmasa — yangisini yuboradi."""
    if message.photo:
        try:
            await message.delete()
        except TelegramBadRequest:
            pass
        return await message.answer(text, reply_markup=kb)
    try:
        return await message.edit_text(text, reply_markup=kb)
    except TelegramBadRequest as e:
        if "message is not modified" in str(e):
            return message
        try:
            await message.delete()
        except TelegramBadRequest:
            pass
        return await message.answer(text, reply_markup=kb)
