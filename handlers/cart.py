"""Savat va buyurtma rasmiylashtirish."""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database import db
from keyboards.user_kb import (
    BTN_CART,
    BTN_PICKUP,
    BTN_SKIP,
    address_kb,
    cancel_kb,
    main_menu,
    phone_kb,
)
from states import OrderFSM
from utils.helpers import esc, fmt_money, norm_phone, safe_edit
from utils.notify import notify_low_stock, notify_new_order

router = Router(name="cart")


async def render_cart(user_id: int):
    """Savat matni va klaviaturasi; bo'sh bo'lsa (None, None)."""
    items = await db.cart_items(user_id)
    if not items:
        return None, None
    lines = ["🛒 <b>Savatingiz:</b>", ""]
    total = 0
    for i, it in enumerate(items, 1):
        s = it["price"] * it["qty"]
        total += s
        lines.append(f"{i}) {esc(it['name'])}")
        lines.append(f"    {it['qty']} × {fmt_money(it['price'])} = <b>{fmt_money(s)}</b>")
    lines += ["", f"💰 <b>Jami: {fmt_money(total)}</b>"]

    kb = InlineKeyboardBuilder()
    for it in items:
        pid = it["product_id"]
        kb.row(
            InlineKeyboardButton(text="➖", callback_data=f"uci:{pid}:dec"),
            InlineKeyboardButton(text=f"{it['name'][:18]} · {it['qty']}", callback_data="noop"),
            InlineKeyboardButton(text="➕", callback_data=f"uci:{pid}:inc"),
            InlineKeyboardButton(text="🗑", callback_data=f"uci:{pid}:del"),
        )
    kb.row(
        InlineKeyboardButton(text="🧹 Bo'shatish", callback_data="cart:clear"),
        InlineKeyboardButton(text="✅ Buyurtma berish", callback_data="cart:order"),
    )
    return "\n".join(lines), kb.as_markup()


EMPTY_CART_TEXT = "🛒 Savatingiz bo'sh.\n🛍 Katalogdan mahsulot tanlang!"


@router.message(F.text == BTN_CART)
async def show_cart(message: Message):
    text, kb = await render_cart(message.from_user.id)
    if not text:
        await message.answer(EMPTY_CART_TEXT)
        return
    await message.answer(text, reply_markup=kb)


@router.callback_query(F.data == "ucart")
async def cb_open_cart(call: CallbackQuery):
    text, kb = await render_cart(call.from_user.id)
    if not text:
        await call.answer("Savat bo'sh 🛒", show_alert=True)
        return
    await call.message.answer(text, reply_markup=kb)
    await call.answer()


@router.callback_query(F.data.startswith("uci:"))
async def cb_cart_item(call: CallbackQuery):
    _, pid, action = call.data.split(":")
    pid = int(pid)
    uid = call.from_user.id
    if action == "inc":
        _, err = await db.cart_change(uid, pid, +1)
        if err:
            await call.answer(f"⚠️ {err}", show_alert=True)
            return
    elif action == "dec":
        await db.cart_change(uid, pid, -1)
    elif action == "del":
        await db.cart_remove(uid, pid)
    text, kb = await render_cart(uid)
    if not text:
        await safe_edit(call.message, EMPTY_CART_TEXT)
    else:
        await safe_edit(call.message, text, kb)
    await call.answer()


@router.callback_query(F.data == "cart:clear")
async def cb_cart_clear(call: CallbackQuery):
    await db.cart_clear(call.from_user.id)
    await safe_edit(call.message, EMPTY_CART_TEXT)
    await call.answer("Savat bo'shatildi 🧹")


# ---------- Buyurtma rasmiylashtirish ----------

@router.callback_query(F.data == "cart:order")
async def checkout_start(call: CallbackQuery, state: FSMContext):
    items = await db.cart_items(call.from_user.id)
    if not items:
        await call.answer("Savat bo'sh 🛒", show_alert=True)
        return
    await state.set_state(OrderFSM.phone)
    await call.message.answer(
        "📞 Telefon raqamingizni yuboring.\n"
        "Pastdagi tugmani bossangiz raqam avtomatik yuboriladi 👇",
        reply_markup=phone_kb(),
    )
    await call.answer()


@router.message(OrderFSM.phone, F.contact)
async def checkout_phone_contact(message: Message, state: FSMContext):
    await state.update_data(phone=message.contact.phone_number)
    await _ask_address(message, state)


@router.message(OrderFSM.phone, F.text)
async def checkout_phone_text(message: Message, state: FSMContext):
    phone = norm_phone(message.text)
    if not phone:
        await message.answer(
            "⚠️ Raqam noto'g'ri ko'rinadi. Masalan: <code>+998901234567</code>\n"
            "Qaytadan yozing yoki tugma orqali yuboring."
        )
        return
    await state.update_data(phone=phone)
    await _ask_address(message, state)


async def _ask_address(message: Message, state: FSMContext):
    await state.set_state(OrderFSM.address)
    await message.answer(
        "📍 Yetkazib berish manzilini yozing.\n"
        "Yoki do'kondan o'zingiz olib ketmoqchi bo'lsangiz, pastdagi tugmani bosing 👇",
        reply_markup=address_kb(),
    )


@router.message(OrderFSM.address, F.text)
async def checkout_address(message: Message, state: FSMContext):
    address = message.text.strip()
    if address == BTN_PICKUP:
        address = "Do'kondan olib ketadi"
    if len(address) < 3:
        await message.answer("⚠️ Manzilni to'liqroq yozing.")
        return
    await state.update_data(address=address)
    await state.set_state(OrderFSM.note)
    await message.answer(
        "💬 Buyurtmaga izoh qoldirasizmi? (masalan, yetkazish vaqti)\n"
        "Izoh bo'lmasa «O'tkazib yuborish» tugmasini bosing.",
        reply_markup=cancel_kb(skip=True),
    )


@router.message(OrderFSM.note, F.text)
async def checkout_note(message: Message, state: FSMContext):
    note = None if message.text.strip() == BTN_SKIP else message.text.strip()
    await state.update_data(note=note)

    items = await db.cart_items(message.from_user.id)
    if not items:
        await state.clear()
        await message.answer(EMPTY_CART_TEXT, reply_markup=main_menu())
        return
    data = await state.get_data()
    lines = ["🧾 <b>Buyurtmani tasdiqlang:</b>", ""]
    total = 0
    for it in items:
        s = it["price"] * it["qty"]
        total += s
        lines.append(f" • {esc(it['name'])} — {it['qty']} × "
                     f"{fmt_money(it['price'])} = {fmt_money(s)}")
    lines += [
        "",
        f"💰 <b>Jami: {fmt_money(total)}</b>",
        "",
        f"📞 Tel: {esc(data['phone'])}",
        f"📍 Manzil: {esc(data['address'])}",
    ]
    if note:
        lines.append(f"💬 Izoh: {esc(note)}")

    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="✅ Tasdiqlash", callback_data="ordok"),
        InlineKeyboardButton(text="❌ Bekor qilish", callback_data="ordno"),
    )
    await state.set_state(OrderFSM.confirm)
    await message.answer("\n".join(lines), reply_markup=kb.as_markup())


@router.callback_query(OrderFSM.confirm, F.data == "ordok")
async def checkout_confirm(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    uid = call.from_user.id
    items = [(it["product_id"], it["qty"]) for it in await db.cart_items(uid)]

    order_id, problems, low = await db.create_order(
        user_id=uid,
        phone=data.get("phone"),
        address=data.get("address"),
        note=data.get("note"),
        items=items,
    )
    await state.clear()
    if not order_id:
        await safe_edit(
            call.message,
            "⚠️ <b>Buyurtmani rasmiylashtirib bo'lmadi:</b>\n"
            + "\n".join(f" • {esc(p)}" for p in problems)
            + "\n\nSavatni yangilab, qaytadan urinib ko'ring.",
        )
        await call.message.answer("Bosh menyu 👇", reply_markup=main_menu())
        await call.answer()
        return

    await db.cart_clear(uid)
    await db.set_user_phone(uid, data.get("phone", ""))
    await safe_edit(
        call.message,
        f"🎉 <b>Buyurtmangiz qabul qilindi!</b>\n\n"
        f"🧾 Buyurtma raqami: <b>#{order_id}</b>\n"
        f"Operatorlarimiz tez orada siz bilan bog'lanadi.\n\n"
        f"Holatini «📦 Buyurtmalarim» bo'limida kuzatishingiz mumkin.",
    )
    await call.message.answer("Xaridingiz uchun rahmat! 🙏", reply_markup=main_menu())
    await call.answer()

    # Adminlarga avtomatik xabar + kam qoldiq ogohlantirishi
    await notify_new_order(call.bot, order_id)
    await notify_low_stock(call.bot, low)


@router.callback_query(OrderFSM.confirm, F.data == "ordno")
async def checkout_cancel(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await safe_edit(call.message, "❌ Buyurtma bekor qilindi. Savat saqlanib qoldi.")
    await call.message.answer("Bosh menyu 👇", reply_markup=main_menu())
    await call.answer()
