"""Mijoz menyusi: buyurtmalarim, tavsiyalar, ma'lumot, aloqa + fallback."""
from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

import config
from database import db
from keyboards.user_kb import (
    BTN_CONTACT,
    BTN_INFO,
    BTN_MY_ORDERS,
    BTN_RECS,
    main_menu,
)
from utils.helpers import esc, fmt_dt, fmt_money, safe_edit, status_label

router = Router(name="user_menu")

# Mijozga ko'rsatiladigan ma'lumot bo'limlari
_INFO_KEYS = ("work_hours", "address", "delivery_info", "payment_info", "about")


@router.message(F.text == BTN_MY_ORDERS)
async def my_orders(message: Message):
    orders = await db.get_user_orders(message.from_user.id, limit=10)
    if not orders:
        await message.answer(
            "📦 Sizda hali buyurtma yo'q.\n🛍 Katalogdan birinchi xaridni qiling!"
        )
        return
    lines = ["📦 <b>Buyurtmalaringiz:</b>", ""]
    for o in orders:
        lines.append(
            f"<b>#{o['id']}</b> · {fmt_dt(o['created_at'])}\n"
            f"    {status_label(o['status'])} · {fmt_money(o['total'])} · "
            f"{o['item_cnt']} xil mahsulot"
        )
    lines += ["", "Savollar bo'lsa: «☎️ Aloqa» yoki «💬 Savol berish»"]
    await message.answer("\n".join(lines))


@router.message(F.text == BTN_RECS)
async def recommendations(message: Message):
    top = await db.get_top_sold(limit=5)
    newest = await db.get_newest_products(limit=5)

    lines = ["🔥 <b>Tavsiyalarimiz</b>", ""]
    kb = InlineKeyboardBuilder()
    shown = set()

    if top:
        lines.append("🏆 <b>Eng ko'p sotilayotganlar:</b>")
        for t in top:
            p = await db.get_product(t["product_id"]) if t["product_id"] else None
            if not p or not p["is_active"]:
                continue
            lines.append(f" • {esc(p['name'])} — {fmt_money(p['price'])}")
            if p["id"] not in shown:
                kb.row(InlineKeyboardButton(
                    text=f"🏆 {p['name']}", callback_data=f"uprod:{p['id']}:0:0"
                ))
                shown.add(p["id"])
        lines.append("")
    if newest:
        lines.append("🆕 <b>Yangi kelganlar:</b>")
        for p in newest:
            lines.append(f" • {esc(p['name'])} — {fmt_money(p['price'])}")
            if p["id"] not in shown:
                kb.row(InlineKeyboardButton(
                    text=f"🆕 {p['name']}", callback_data=f"uprod:{p['id']}:0:0"
                ))
                shown.add(p["id"])

    if not shown:
        await message.answer("😔 Hozircha tavsiyalar yo'q — katalog to'ldirilmoqda.")
        return
    lines.append("")
    lines.append("Batafsil ko'rish uchun mahsulotni tanlang 👇")
    await message.answer("\n".join(lines), reply_markup=kb.as_markup())


def _info_menu_kb():
    kb = InlineKeyboardBuilder()
    for key in _INFO_KEYS:
        kb.button(text=db.SETTING_LABELS[key], callback_data=f"uinfo:{key}")
    kb.adjust(2)
    return kb.as_markup()


@router.message(F.text == BTN_INFO)
async def info_menu(message: Message):
    await message.answer(
        "ℹ️ <b>Qaysi ma'lumot kerak?</b>", reply_markup=_info_menu_kb()
    )


@router.callback_query(F.data.startswith("uinfo:"))
async def cb_info(call: CallbackQuery):
    key = call.data.split(":")[1]
    if key == "menu":
        await safe_edit(call.message, "ℹ️ <b>Qaysi ma'lumot kerak?</b>", _info_menu_kb())
        await call.answer()
        return
    if key not in _INFO_KEYS:
        await call.answer()
        return
    value = await db.get_setting(key)
    kb = InlineKeyboardBuilder()
    kb.button(text="🔙 Orqaga", callback_data="uinfo:menu")
    await safe_edit(
        call.message,
        f"{db.SETTING_LABELS[key]}\n\n{esc(value)}",
        kb.as_markup(),
    )
    await call.answer()


@router.message(F.text == BTN_CONTACT)
async def contact(message: Message):
    s = await db.get_all_settings()
    await message.answer(
        f"☎️ <b>Biz bilan aloqa</b>\n\n"
        f"🏪 {esc(s.get('shop_name', ''))}\n"
        f"📞 {esc(s.get('phone', ''))}\n"
        f"📍 {esc(s.get('address', ''))}\n"
        f"🕒 {esc(s.get('work_hours', ''))}\n\n"
        f"Yozma savol uchun: «💬 Savol berish»"
    )


# ---------- Fallback (eng oxirgi handlerlar) ----------

@router.message(F.text)
async def fallback_text(message: Message):
    text = "Kechirasiz, tushunmadim 🤔\nQuyidagi menyudan foydalaning 👇"
    if message.from_user.id in config.ADMIN_IDS:
        text += "\n\n🛠 Admin panel: /admin"
    await message.answer(text, reply_markup=main_menu())


@router.message()
async def fallback_other(message: Message):
    await message.answer(
        "Bu turdagi xabarni qabul qila olmayman 🙂\nMenyudan foydalaning 👇",
        reply_markup=main_menu(),
    )


@router.callback_query()
async def fallback_callback(call: CallbackQuery):
    # Eskirgan tugmalar uchun
    await call.answer("Bu tugma eskirgan. Menyudan qayta urinib ko'ring.")
