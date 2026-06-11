"""Adminlarga va mijozlarga xabarnomalar yuborish."""
import logging

from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

import config
from database import db
from utils.helpers import SOURCE_LABELS, esc, fmt_dt, fmt_money, status_label

log = logging.getLogger(__name__)


async def notify_admins(bot: Bot, text: str, kb: InlineKeyboardMarkup | None = None) -> None:
    for admin_id in config.ADMIN_IDS:
        try:
            await bot.send_message(admin_id, text, reply_markup=kb)
        except Exception as e:  # admin botni hali ishga tushirmagan bo'lishi mumkin
            log.warning("Adminga (%s) xabar yuborilmadi: %s", admin_id, e)


async def order_full_text(order_id: int) -> str:
    """Buyurtmaning to'liq matnli ko'rinishi (admin uchun)."""
    o = await db.get_order(order_id)
    if not o:
        return f"Buyurtma #{order_id} topilmadi"
    items = await db.get_order_items(order_id)
    user = await db.get_user(o["user_id"]) if o["user_id"] else None

    lines = [f"🧾 <b>Buyurtma #{order_id}</b> — {status_label(o['status'])}",
             f"📲 Manba: {SOURCE_LABELS.get(o['source'], o['source'])}", ""]
    if user:
        uname = f" (@{esc(user['username'])})" if user["username"] else ""
        lines.append(f"👤 Mijoz: {esc(user['full_name'])}{uname}")
    if o["phone"]:
        lines.append(f"📞 Tel: {esc(o['phone'])}")
    if o["address"]:
        lines.append(f"📍 Manzil: {esc(o['address'])}")
    if o["note"]:
        lines.append(f"💬 Izoh: {esc(o['note'])}")
    lines.append("")
    lines.append("🛍 <b>Tarkibi:</b>")
    for it in items:
        lines.append(
            f" • {esc(it['product_name'])} — {it['quantity']} × "
            f"{fmt_money(it['price'])} = {fmt_money(it['price'] * it['quantity'])}"
        )
    lines.append("")
    lines.append(f"💰 <b>Jami: {fmt_money(o['total'])}</b>")
    lines.append(f"🕒 {fmt_dt(o['created_at'])}")
    return "\n".join(lines)


def order_admin_kb(order_id: int, status: str) -> InlineKeyboardMarkup | None:
    """Buyurtma holatiga mos boshqaruv tugmalari."""
    if status == "new":
        rows = [[
            InlineKeyboardButton(text="✅ Tasdiqlash", callback_data=f"ostat:{order_id}:confirmed"),
            InlineKeyboardButton(text="❌ Bekor qilish", callback_data=f"ostat:{order_id}:cancelled"),
        ]]
    elif status == "confirmed":
        rows = [[
            InlineKeyboardButton(text="📦 Yetkazildi", callback_data=f"ostat:{order_id}:delivered"),
            InlineKeyboardButton(text="❌ Bekor qilish", callback_data=f"ostat:{order_id}:cancelled"),
        ]]
    else:
        return None
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def notify_new_order(bot: Bot, order_id: int) -> None:
    text = "🔔 <b>Yangi buyurtma keldi!</b>\n\n" + await order_full_text(order_id)
    await notify_admins(bot, text, order_admin_kb(order_id, "new"))


async def notify_low_stock(bot: Bot, products) -> None:
    """Minimal chegaradan pastga tushgan mahsulotlar haqida ogohlantirish."""
    if not products:
        return
    lines = ["⚠️ <b>Diqqat: tovar kam qoldi!</b>", ""]
    for p in products:
        lines.append(f"• {esc(p['name'])} — <b>{p['quantity']} ta</b> qoldi "
                     f"(chegara: {p['min_quantity']})")
    lines += ["", "📥 «Kirim qilish» bo'limi orqali zaxirani to'ldiring."]
    await notify_admins(bot, "\n".join(lines))


async def notify_customer(bot: Bot, user_id: int, text: str) -> bool:
    try:
        await bot.send_message(user_id, text)
        return True
    except Exception:
        try:
            await db.set_user_blocked(user_id, True)
        except Exception:
            pass
        return False


ORDER_STATUS_USER_TEXT = {
    "confirmed": "✅ Buyurtmangiz #{oid} tasdiqlandi!\nTez orada yetkazib beramiz. 🚚",
    "delivered": ("📦 Buyurtmangiz #{oid} yetkazildi!\n"
                  "Xaridingiz uchun rahmat! 🙏\n"
                  "Fikringizni «✍️ Fikr bildirish» orqali qoldirsangiz xursand bo'lamiz."),
    "cancelled": ("❌ Buyurtmangiz #{oid} bekor qilindi.\n"
                  "Savollar bo'lsa «☎️ Aloqa» bo'limidagi raqamga murojaat qiling."),
}
