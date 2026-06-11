"""Admin: buyurtmalarni boshqarish (tasdiqlash, yetkazish, bekor qilish)."""
from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database import db
from filters import IsAdmin
from keyboards.admin_kb import A_ORDERS
from utils.helpers import SOURCE_LABELS, fmt_dt, fmt_money, safe_edit, status_label
from utils.notify import (
    ORDER_STATUS_USER_TEXT,
    notify_customer,
    order_admin_kb,
    order_full_text,
)

router = Router(name="admin_orders")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


def _orders_menu_kb():
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="🆕 Yangi buyurtmalar", callback_data="aord:new"))
    kb.row(InlineKeyboardButton(text="✅ Tasdiqlanganlar (yetkazish kutilmoqda)",
                                callback_data="aord:confirmed"))
    kb.row(InlineKeyboardButton(text="📋 Oxirgi 10 ta buyurtma", callback_data="aord:recent"))
    return kb.as_markup()


@router.message(F.text == A_ORDERS)
async def orders_menu(message: Message):
    counts = await db.orders_status_counts()
    summary = " | ".join(f"{status_label(k)} — {v}" for k, v in counts.items()) or "hozircha yo'q"
    await message.answer(
        f"🧾 <b>Buyurtmalar</b>\n\nJami: {summary}\n\nBo'limni tanlang 👇",
        reply_markup=_orders_menu_kb(),
    )


@router.callback_query(F.data.startswith("aord:"))
async def cb_orders_list(call: CallbackQuery):
    kind = call.data.split(":")[1]

    if kind == "recent":
        orders = await db.get_recent_orders(10)
        if not orders:
            await call.answer("Hozircha buyurtma yo'q", show_alert=True)
            return
        lines = ["📋 <b>Oxirgi buyurtmalar:</b>", ""]
        for o in orders:
            lines.append(
                f"<b>#{o['id']}</b> · {fmt_dt(o['created_at'])} · "
                f"{SOURCE_LABELS.get(o['source'], o['source'])}\n"
                f"    {status_label(o['status'])} · {fmt_money(o['total'])}"
            )
        await safe_edit(call.message, "\n".join(lines), _orders_menu_kb())
        await call.answer()
        return

    orders = await db.get_orders_by_status(kind, 10)
    if not orders:
        label = "yangi" if kind == "new" else "tasdiqlangan"
        await call.answer(f"Hozircha {label} buyurtma yo'q ✅", show_alert=True)
        return
    await call.answer()
    await safe_edit(call.message, f"Quyida {len(orders)} ta buyurtma 👇")
    for o in orders:
        text = await order_full_text(o["id"])
        await call.message.answer(text, reply_markup=order_admin_kb(o["id"], o["status"]))


@router.callback_query(F.data.startswith("ostat:"))
async def cb_order_status(call: CallbackQuery):
    _, oid, new_status = call.data.split(":")
    oid = int(oid)
    order, err = await db.set_order_status(oid, new_status)
    if err:
        await call.answer(f"⚠️ {err}", show_alert=True)
        return

    text = await order_full_text(oid)
    await safe_edit(call.message, text, order_admin_kb(oid, new_status))
    await call.answer("✅ Holat yangilandi")

    # Mijozga avtomatik xabar
    if order["user_id"] and order["source"] == "bot":
        template = ORDER_STATUS_USER_TEXT.get(new_status)
        if template:
            await notify_customer(call.bot, order["user_id"], template.format(oid=oid))
