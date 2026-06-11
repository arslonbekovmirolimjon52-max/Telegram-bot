"""Katalog: kategoriyalar, mahsulotlar ro'yxati, mahsulot kartasi, qidiruv."""
import math

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database import db
from keyboards.user_kb import BTN_CATALOG, BTN_SEARCH, cancel_kb, main_menu
from states import SearchFSM
from utils.helpers import esc, fmt_money, safe_edit

router = Router(name="catalog")

PER_PAGE = 8


def _categories_kb(categories):
    kb = InlineKeyboardBuilder()
    for c in categories:
        kb.button(text=f"{c['name']} ({c['cnt']})", callback_data=f"ucat:{c['id']}:0")
    kb.adjust(2)
    return kb.as_markup()


async def _category_page_view(cat_id: int, page: int):
    """Kategoriya sahifasi matni va klaviaturasini tayyorlaydi."""
    cat = await db.get_category(cat_id)
    products, total = await db.get_products_page(cat_id, page, PER_PAGE)
    pages = max(1, math.ceil(total / PER_PAGE))
    page = min(page, pages - 1)

    kb = InlineKeyboardBuilder()
    for p in products:
        mark = "" if p["quantity"] > 0 else " ⛔"
        kb.row(InlineKeyboardButton(
            text=f"{p['name']} · {fmt_money(p['price'])}{mark}",
            callback_data=f"uprod:{p['id']}:{cat_id}:{page}",
        ))
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="⬅️", callback_data=f"ucat:{cat_id}:{page - 1}"))
    nav.append(InlineKeyboardButton(text=f"{page + 1}/{pages}", callback_data="noop"))
    if page < pages - 1:
        nav.append(InlineKeyboardButton(text="➡️", callback_data=f"ucat:{cat_id}:{page + 1}"))
    kb.row(*nav)
    kb.row(InlineKeyboardButton(text="🔙 Kategoriyalar", callback_data="ucats"))

    name = cat["name"] if cat else "Katalog"
    text = f"🗂 <b>{esc(name)}</b> — mahsulotni tanlang:"
    return text, kb.as_markup()


def product_card_text(p) -> str:
    lines = [f"📦 <b>{esc(p['name'])}</b>"]
    if p["description"]:
        lines += ["", esc(p["description"])]
    lines += ["", f"💵 Narx: <b>{fmt_money(p['price'])}</b>"]
    if p["quantity"] > 0:
        lines.append(f"📊 Omborda: {p['quantity']} ta")
    else:
        lines.append("📊 <i>Hozircha tugagan</i> ⛔")
    return "\n".join(lines)


def product_card_kb(p, cat_id: int = 0, page: int = 0):
    kb = InlineKeyboardBuilder()
    if p["quantity"] > 0:
        kb.row(InlineKeyboardButton(text="🛒 Savatga qo'shish", callback_data=f"uadd:{p['id']}"))
    kb.row(
        InlineKeyboardButton(text="🛒 Savatni ochish", callback_data="ucart"),
        InlineKeyboardButton(
            text="🔙 Orqaga",
            callback_data=f"ucat:{cat_id}:{page}" if cat_id else "ucats",
        ),
    )
    return kb.as_markup()


@router.message(F.text == BTN_CATALOG)
async def show_catalog(message: Message):
    categories = await db.get_categories(only_with_active=True)
    if not categories:
        await message.answer(
            "😔 Hozircha katalog bo'sh.\nTez orada mahsulotlar qo'shiladi!"
        )
        return
    await message.answer("🗂 <b>Kategoriyani tanlang:</b>",
                         reply_markup=_categories_kb(categories))


@router.callback_query(F.data == "ucats")
async def cb_categories(call: CallbackQuery):
    categories = await db.get_categories(only_with_active=True)
    if not categories:
        await call.answer("Katalog bo'sh", show_alert=True)
        return
    await safe_edit(call.message, "🗂 <b>Kategoriyani tanlang:</b>",
                    _categories_kb(categories))
    await call.answer()


@router.callback_query(F.data.startswith("ucat:"))
async def cb_category_page(call: CallbackQuery):
    _, cat_id, page = call.data.split(":")
    text, kb = await _category_page_view(int(cat_id), int(page))
    await safe_edit(call.message, text, kb)
    await call.answer()


@router.callback_query(F.data.startswith("uprod:"))
async def cb_product_card(call: CallbackQuery):
    _, pid, cat_id, page = call.data.split(":")
    p = await db.get_product(int(pid))
    if not p or not p["is_active"]:
        await call.answer("Mahsulot topilmadi", show_alert=True)
        return
    text = product_card_text(p)
    kb = product_card_kb(p, int(cat_id), int(page))
    if p["photo_id"]:
        try:
            await call.message.delete()
        except Exception:
            pass
        await call.message.answer_photo(p["photo_id"], caption=text, reply_markup=kb)
    else:
        await safe_edit(call.message, text, kb)
    await call.answer()


@router.callback_query(F.data.startswith("uadd:"))
async def cb_add_to_cart(call: CallbackQuery):
    pid = int(call.data.split(":")[1])
    new_qty, err = await db.cart_change(call.from_user.id, pid, +1)
    if err:
        await call.answer(f"⚠️ {err}", show_alert=True)
        return
    await call.answer(f"✅ Savatga qo'shildi ({new_qty} ta)")


# ---------- Qidiruv ----------

@router.message(F.text == BTN_SEARCH)
async def search_start(message: Message, state: FSMContext):
    await state.set_state(SearchFSM.query)
    await message.answer(
        "🔍 Qidirayotgan mahsulot nomini yozing:", reply_markup=cancel_kb()
    )


@router.message(SearchFSM.query, F.text)
async def search_run(message: Message, state: FSMContext):
    query = message.text.strip()
    if len(query) < 2:
        await message.answer("Kamida 2 ta harf yozing 🙂")
        return
    results = await db.search_products(query, limit=10)
    await state.clear()
    if not results:
        await message.answer(
            f"😔 «{esc(query)}» bo'yicha hech narsa topilmadi.\n"
            "Boshqacha yozib ko'ring yoki katalogni oching.",
            reply_markup=main_menu(),
        )
        return
    kb = InlineKeyboardBuilder()
    for p in results:
        mark = "" if p["quantity"] > 0 else " ⛔"
        kb.row(InlineKeyboardButton(
            text=f"{p['name']} · {fmt_money(p['price'])}{mark}",
            callback_data=f"uprod:{p['id']}:0:0",
        ))
    await message.answer("Mana topilganlar 👇", reply_markup=main_menu())
    await message.answer(
        f"🔍 <b>«{esc(query)}» bo'yicha natijalar:</b>",
        reply_markup=kb.as_markup(),
    )
