"""Admin: mahsulotlar va kategoriyalar boshqaruvi, kirim, tezkor sotuv."""
import math

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

import config
from database import db
from filters import IsAdmin
from keyboards.admin_kb import A_CATS, A_PRODUCTS, A_SALE, A_STOCK_IN, admin_menu
from keyboards.user_kb import BTN_SKIP, cancel_kb
from states import (
    CategoryFSM,
    EditProductFSM,
    NewProductFSM,
    QuickSaleFSM,
    StockInFSM,
)
from utils.helpers import esc, fmt_dt, fmt_money, parse_int, parse_money, safe_edit
from utils.notify import notify_low_stock

router = Router(name="admin_products")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())

PER_PAGE = 8

# Tahrirlanadigan maydonlar: tugma matni va so'rov matni
FIELD_META = {
    "name": ("✏️ Nomi", "Yangi nomni yozing:"),
    "price": ("💵 Sotish narxi", "Yangi sotish narxini yozing (so'mda):"),
    "cost_price": ("📉 Kelish narxi", "Yangi kelish (tan) narxini yozing (so'mda):"),
    "quantity": ("🔢 Qoldiqni tuzatish", "Ombordagi haqiqiy sonni yozing (inventarizatsiya):"),
    "min_quantity": ("⚠️ Min chegara", "Minimal qoldiq chegarasini yozing (shu songa tushganda ogohlantiraman):"),
    "description": ("📝 Tavsif", "Yangi tavsifni yozing («-» yuborsangiz tavsif o'chiriladi):"),
    "photo": ("🖼 Rasm", "Yangi rasmni yuboring:"),
}


# ======================= Mahsulotlar bo'limi =======================

@router.message(F.text == A_PRODUCTS)
async def products_menu(message: Message):
    kb = InlineKeyboardBuilder()
    kb.row(InlineKeyboardButton(text="➕ Yangi mahsulot", callback_data="padd"))
    kb.row(InlineKeyboardButton(text="📋 Mahsulotlar ro'yxati", callback_data="aplist:0"))
    kb.row(InlineKeyboardButton(text="⚠️ Kam qolganlar", callback_data="alow"))
    inv = await db.inventory_summary()
    await message.answer(
        f"📦 <b>Mahsulotlar</b>\n\n"
        f"Omborda: {inv['kinds']} xil, jami {inv['units']} dona\n"
        f"Sotuv qiymati: {fmt_money(inv['sale_value'])}",
        reply_markup=kb.as_markup(),
    )


@router.callback_query(F.data == "alow")
async def cb_low_stock(call: CallbackQuery):
    low = await db.get_low_stock()
    if not low:
        await call.answer("Hammasi yetarli — kam qolgan mahsulot yo'q ✅", show_alert=True)
        return
    lines = ["⚠️ <b>Kam qolgan mahsulotlar:</b>", ""]
    for p in low:
        lines.append(f" • {esc(p['name'])} — <b>{p['quantity']}</b>/{p['min_quantity']} ta")
    lines += ["", "📥 «Kirim qilish» orqali to'ldiring."]
    await safe_edit(call.message, "\n".join(lines))
    await call.answer()


@router.callback_query(F.data.startswith("aplist:"))
async def cb_products_list(call: CallbackQuery):
    page = int(call.data.split(":")[1])
    products, total = await db.get_products_page(None, page, PER_PAGE, active_only=False)
    if not total:
        await call.answer("Hozircha mahsulot yo'q. «➕ Yangi mahsulot» dan boshlang.",
                          show_alert=True)
        return
    pages = max(1, math.ceil(total / PER_PAGE))
    page = min(page, pages - 1)

    kb = InlineKeyboardBuilder()
    for p in products:
        mark = "✅" if p["is_active"] else "🚫"
        kb.row(InlineKeyboardButton(
            text=f"{mark} {p['name']} · {p['quantity']} ta",
            callback_data=f"aprod:{p['id']}:{page}",
        ))
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="⬅️", callback_data=f"aplist:{page - 1}"))
    nav.append(InlineKeyboardButton(text=f"{page + 1}/{pages}", callback_data="noop"))
    if page < pages - 1:
        nav.append(InlineKeyboardButton(text="➡️", callback_data=f"aplist:{page + 1}"))
    kb.row(*nav)
    await safe_edit(call.message, f"📋 <b>Mahsulotlar</b> (jami {total} ta):", kb.as_markup())
    await call.answer()


async def _admin_product_view(p):
    cat = await db.get_category(p["category_id"]) if p["category_id"] else None
    margin = p["price"] - p["cost_price"]
    lines = [
        f"📦 <b>#{p['id']} · {esc(p['name'])}</b> "
        f"{'✅ faol' if p['is_active'] else '🚫 nofaol'}",
        f"🗂 Kategoriya: {esc(cat['name']) if cat else '-'}",
    ]
    if p["description"]:
        lines.append(f"📝 {esc(p['description'])}")
    lines += [
        "",
        f"💵 Sotish narxi: <b>{fmt_money(p['price'])}</b>",
        f"📉 Kelish narxi: {fmt_money(p['cost_price'])} "
        f"(foyda: {fmt_money(margin)})",
        f"🔢 Qoldiq: <b>{p['quantity']} ta</b> (min chegara: {p['min_quantity']})",
        f"🕒 Qo'shilgan: {fmt_dt(p['created_at'])}",
    ]
    return "\n".join(lines)


def _admin_product_kb(p, page: int = 0):
    pid = p["id"]
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text=FIELD_META["name"][0], callback_data=f"pedit:{pid}:name"),
        InlineKeyboardButton(text=FIELD_META["price"][0], callback_data=f"pedit:{pid}:price"),
    )
    kb.row(
        InlineKeyboardButton(text=FIELD_META["cost_price"][0], callback_data=f"pedit:{pid}:cost_price"),
        InlineKeyboardButton(text=FIELD_META["quantity"][0], callback_data=f"pedit:{pid}:quantity"),
    )
    kb.row(
        InlineKeyboardButton(text=FIELD_META["min_quantity"][0], callback_data=f"pedit:{pid}:min_quantity"),
        InlineKeyboardButton(text=FIELD_META["description"][0], callback_data=f"pedit:{pid}:description"),
    )
    kb.row(
        InlineKeyboardButton(text=FIELD_META["photo"][0], callback_data=f"pedit:{pid}:photo"),
        InlineKeyboardButton(text="🗂 Kategoriya", callback_data=f"pcatsel:{pid}"),
    )
    kb.row(
        InlineKeyboardButton(
            text="🚫 Nofaol qilish" if p["is_active"] else "✅ Faollashtirish",
            callback_data=f"ptog:{pid}",
        ),
        InlineKeyboardButton(text="🗑 O'chirish", callback_data=f"pdel:{pid}"),
    )
    kb.row(InlineKeyboardButton(text="🔙 Ro'yxat", callback_data=f"aplist:{page}"))
    return kb.as_markup()


async def _show_admin_product(message: Message, pid: int, page: int = 0, edit: bool = False):
    p = await db.get_product(pid)
    if not p:
        await message.answer("Mahsulot topilmadi.")
        return
    text = await _admin_product_view(p)
    kb = _admin_product_kb(p, page)
    if p["photo_id"]:
        if edit:
            try:
                await message.delete()
            except Exception:
                pass
        await message.answer_photo(p["photo_id"], caption=text, reply_markup=kb)
    elif edit:
        await safe_edit(message, text, kb)
    else:
        await message.answer(text, reply_markup=kb)


@router.callback_query(F.data.startswith("aprod:"))
async def cb_admin_product(call: CallbackQuery):
    _, pid, page = call.data.split(":")
    await _show_admin_product(call.message, int(pid), int(page), edit=True)
    await call.answer()


@router.callback_query(F.data.startswith("ptog:"))
async def cb_toggle_product(call: CallbackQuery):
    pid = int(call.data.split(":")[1])
    p = await db.get_product(pid)
    if not p:
        await call.answer("Topilmadi", show_alert=True)
        return
    await db.set_product_active(pid, not p["is_active"])
    await _show_admin_product(call.message, pid, edit=True)
    await call.answer("Holat o'zgartirildi")


@router.callback_query(F.data.startswith("pdelok:"))
async def cb_delete_product_confirm(call: CallbackQuery):
    pid = int(call.data.split(":")[1])
    ok, err = await db.delete_product(pid)
    if not ok:
        await call.answer(err, show_alert=True)
        return
    await safe_edit(call.message, "🗑 Mahsulot o'chirildi.")
    await call.answer()


@router.callback_query(F.data.startswith("pdel:"))
async def cb_delete_product_ask(call: CallbackQuery):
    pid = int(call.data.split(":")[1])
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="🗑 Ha, o'chirilsin", callback_data=f"pdelok:{pid}"),
        InlineKeyboardButton(text="🔙 Yo'q", callback_data=f"aprod:{pid}:0"),
    )
    p = await db.get_product(pid)
    await safe_edit(
        call.message,
        f"❓ «{esc(p['name']) if p else pid}» butunlay o'chirilsinmi?\n"
        f"<i>Sotuv tarixi bor mahsulotni o'chirib bo'lmaydi — uni nofaol qilish mumkin.</i>",
        kb.as_markup(),
    )
    await call.answer()


# --- Kategoriyani o'zgartirish ---

@router.callback_query(F.data.startswith("pcatsel:"))
async def cb_product_cat_select(call: CallbackQuery):
    pid = int(call.data.split(":")[1])
    cats = await db.get_categories()
    if not cats:
        await call.answer("Avval kategoriya yarating", show_alert=True)
        return
    kb = InlineKeyboardBuilder()
    for c in cats:
        kb.button(text=c["name"], callback_data=f"pcatset:{pid}:{c['id']}")
    kb.adjust(2)
    kb.row(InlineKeyboardButton(text="🔙 Orqaga", callback_data=f"aprod:{pid}:0"))
    await safe_edit(call.message, "🗂 Yangi kategoriyani tanlang:", kb.as_markup())
    await call.answer()


@router.callback_query(F.data.startswith("pcatset:"))
async def cb_product_cat_set(call: CallbackQuery):
    _, pid, cid = call.data.split(":")
    await db.update_product(int(pid), "category_id", int(cid))
    await _show_admin_product(call.message, int(pid), edit=True)
    await call.answer("Kategoriya o'zgartirildi ✅")


# --- Maydonni tahrirlash ---

@router.callback_query(F.data.startswith("pedit:"))
async def cb_edit_field(call: CallbackQuery, state: FSMContext):
    _, pid, field = call.data.split(":")
    if field not in FIELD_META:
        await call.answer()
        return
    await state.set_state(EditProductFSM.value)
    await state.update_data(pid=int(pid), field=field)
    p = await db.get_product(int(pid))
    await call.message.answer(
        f"📦 <b>{esc(p['name']) if p else pid}</b>\n{FIELD_META[field][1]}",
        reply_markup=cancel_kb(),
    )
    await call.answer()


@router.message(EditProductFSM.value, F.photo)
async def edit_field_photo(message: Message, state: FSMContext):
    data = await state.get_data()
    if data["field"] != "photo":
        await message.answer("⚠️ Bu maydon uchun matn kiriting.")
        return
    await state.clear()
    await db.update_product(data["pid"], "photo_id", message.photo[-1].file_id)
    await message.answer("✅ Rasm yangilandi.", reply_markup=admin_menu())
    await _show_admin_product(message, data["pid"])


@router.message(EditProductFSM.value, F.text)
async def edit_field_text(message: Message, state: FSMContext):
    data = await state.get_data()
    pid, field = data["pid"], data["field"]
    raw = message.text.strip()

    if field == "photo":
        await message.answer("⚠️ Rasm yuboring (matn emas).")
        return
    if field in ("price", "cost_price"):
        value = parse_money(raw)
        if value is None:
            await message.answer("⚠️ Narxni raqam bilan yozing, masalan: 25000")
            return
    elif field in ("quantity", "min_quantity"):
        value = parse_int(raw)
        if value is None:
            await message.answer("⚠️ Butun son yozing, masalan: 10")
            return
    elif field == "description":
        value = "" if raw == "-" else raw
    else:  # name
        if len(raw) < 2:
            await message.answer("⚠️ Nom juda qisqa.")
            return
        value = raw

    await state.clear()
    if field == "quantity":
        _, err, _ = await db.set_stock_absolute(pid, value)
        if err:
            await message.answer(f"⚠️ {err}", reply_markup=admin_menu())
            return
    else:
        await db.update_product(pid, field, value)
    await message.answer("✅ Saqlandi.", reply_markup=admin_menu())
    await _show_admin_product(message, pid)


# ======================= Yangi mahsulot qo'shish =======================

@router.callback_query(F.data == "padd")
async def new_product_start(call: CallbackQuery, state: FSMContext):
    cats = await db.get_categories()
    if not cats:
        await call.answer(
            "Avval «🗂 Kategoriyalar» bo'limida kamida bitta kategoriya yarating.",
            show_alert=True,
        )
        return
    await state.set_state(NewProductFSM.name)
    await call.message.answer(
        "➕ <b>Yangi mahsulot</b>\n\n1/8. Mahsulot nomini yozing:",
        reply_markup=cancel_kb(),
    )
    await call.answer()


@router.message(NewProductFSM.name, F.text)
async def new_product_name(message: Message, state: FSMContext):
    name = message.text.strip()
    if len(name) < 2:
        await message.answer("⚠️ Nom juda qisqa, qaytadan yozing.")
        return
    await state.update_data(name=name)
    await state.set_state(NewProductFSM.category)
    cats = await db.get_categories()
    kb = InlineKeyboardBuilder()
    for c in cats:
        kb.button(text=c["name"], callback_data=f"npcat:{c['id']}")
    kb.adjust(2)
    await message.answer("2/8. Kategoriyani tanlang:", reply_markup=kb.as_markup())


@router.callback_query(NewProductFSM.category, F.data.startswith("npcat:"))
async def new_product_category(call: CallbackQuery, state: FSMContext):
    await state.update_data(category_id=int(call.data.split(":")[1]))
    await state.set_state(NewProductFSM.price)
    await call.message.answer(
        "3/8. Sotish narxini yozing (so'mda), masalan: 25000",
        reply_markup=cancel_kb(),
    )
    await call.answer()


@router.message(NewProductFSM.price, F.text)
async def new_product_price(message: Message, state: FSMContext):
    price = parse_money(message.text)
    if price is None or price <= 0:
        await message.answer("⚠️ Narxni raqam bilan yozing, masalan: 25000")
        return
    await state.update_data(price=price)
    await state.set_state(NewProductFSM.cost)
    await message.answer(
        "4/8. Kelish (tan) narxini yozing — foyda hisobi uchun.\n"
        "Bilmasangiz «O'tkazib yuborish» tugmasini bosing (0 deb olinadi).",
        reply_markup=cancel_kb(skip=True),
    )


@router.message(NewProductFSM.cost, F.text)
async def new_product_cost(message: Message, state: FSMContext):
    if message.text.strip() == BTN_SKIP:
        cost = 0.0
    else:
        cost = parse_money(message.text)
        if cost is None:
            await message.answer("⚠️ Narxni raqam bilan yozing yoki o'tkazib yuboring.")
            return
    await state.update_data(cost=cost)
    await state.set_state(NewProductFSM.quantity)
    await message.answer(
        "5/8. Omborga nechta keldi? (boshlang'ich soni):",
        reply_markup=cancel_kb(),
    )


@router.message(NewProductFSM.quantity, F.text)
async def new_product_quantity(message: Message, state: FSMContext):
    qty = parse_int(message.text)
    if qty is None:
        await message.answer("⚠️ Butun son yozing, masalan: 20")
        return
    await state.update_data(quantity=qty)
    await state.set_state(NewProductFSM.min_quantity)
    await message.answer(
        f"6/8. Minimal qoldiq chegarasi — shu songa tushganda ogohlantiraman.\n"
        f"Standart: {config.LOW_STOCK_DEFAULT} (o'tkazib yuborsangiz shu olinadi).",
        reply_markup=cancel_kb(skip=True),
    )


@router.message(NewProductFSM.min_quantity, F.text)
async def new_product_min_quantity(message: Message, state: FSMContext):
    if message.text.strip() == BTN_SKIP:
        min_q = config.LOW_STOCK_DEFAULT
    else:
        min_q = parse_int(message.text)
        if min_q is None:
            await message.answer("⚠️ Butun son yozing yoki o'tkazib yuboring.")
            return
    await state.update_data(min_quantity=min_q)
    await state.set_state(NewProductFSM.description)
    await message.answer(
        "7/8. Mahsulot tavsifini yozing (xususiyatlari, afzalliklari):",
        reply_markup=cancel_kb(skip=True),
    )


@router.message(NewProductFSM.description, F.text)
async def new_product_description(message: Message, state: FSMContext):
    desc = "" if message.text.strip() == BTN_SKIP else message.text.strip()
    await state.update_data(description=desc)
    await state.set_state(NewProductFSM.photo)
    await message.answer(
        "8/8. Mahsulot rasmini yuboring:",
        reply_markup=cancel_kb(skip=True),
    )


async def _new_product_preview(message: Message, state: FSMContext):
    data = await state.get_data()
    cat = await db.get_category(data["category_id"])
    photo_label = "bor" if data.get("photo_id") else "yo'q"
    text = (
        "✅ <b>Tekshiring:</b>\n\n"
        f"📦 Nomi: <b>{esc(data['name'])}</b>\n"
        f"🗂 Kategoriya: {esc(cat['name']) if cat else '-'}\n"
        f"💵 Sotish narxi: {fmt_money(data['price'])}\n"
        f"📉 Kelish narxi: {fmt_money(data['cost'])}\n"
        f"🔢 Boshlang'ich soni: {data['quantity']} ta\n"
        f"⚠️ Min chegara: {data['min_quantity']} ta\n"
        f"📝 Tavsif: {esc(data['description']) or '-'}\n"
        f"🖼 Rasm: {photo_label}"
    )
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="✅ Saqlash", callback_data="npok"),
        InlineKeyboardButton(text="❌ Bekor qilish", callback_data="npno"),
    )
    await state.set_state(NewProductFSM.confirm)
    if data.get("photo_id"):
        await message.answer_photo(data["photo_id"], caption=text, reply_markup=kb.as_markup())
    else:
        await message.answer(text, reply_markup=kb.as_markup())


@router.message(NewProductFSM.photo, F.photo)
async def new_product_photo(message: Message, state: FSMContext):
    await state.update_data(photo_id=message.photo[-1].file_id)
    await _new_product_preview(message, state)


@router.message(NewProductFSM.photo, F.text == BTN_SKIP)
async def new_product_photo_skip(message: Message, state: FSMContext):
    await state.update_data(photo_id=None)
    await _new_product_preview(message, state)


@router.message(NewProductFSM.photo)
async def new_product_photo_other(message: Message):
    await message.answer("⚠️ Rasm yuboring yoki «O'tkazib yuborish» tugmasini bosing.")


@router.callback_query(NewProductFSM.confirm, F.data == "npok")
async def new_product_save(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await state.clear()
    pid = await db.add_product(
        name=data["name"],
        category_id=data["category_id"],
        price=data["price"],
        cost_price=data["cost"],
        quantity=data["quantity"],
        min_quantity=data["min_quantity"],
        description=data["description"],
        photo_id=data.get("photo_id"),
    )
    await call.message.answer(
        f"🎉 <b>{esc(data['name'])}</b> katalogga qo'shildi! (ID: {pid})",
        reply_markup=admin_menu(),
    )
    await call.answer()


@router.callback_query(NewProductFSM.confirm, F.data == "npno")
async def new_product_cancel(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await call.message.answer("❌ Bekor qilindi.", reply_markup=admin_menu())
    await call.answer()


# ======================= Kategoriyalar =======================

async def _categories_admin_view():
    cats = await db.get_categories()
    kb = InlineKeyboardBuilder()
    for c in cats:
        kb.row(InlineKeyboardButton(
            text=f"{c['name']} ({c['cnt']} ta mahsulot)",
            callback_data=f"acat:{c['id']}",
        ))
    kb.row(InlineKeyboardButton(text="➕ Kategoriya qo'shish", callback_data="acadd"))
    text = ("🗂 <b>Kategoriyalar</b>\n\nO'chirish uchun kategoriyani tanlang:"
            if cats else "🗂 Hozircha kategoriya yo'q. Birinchisini qo'shing:")
    return text, kb.as_markup()


@router.message(F.text == A_CATS)
async def categories_menu(message: Message):
    text, kb = await _categories_admin_view()
    await message.answer(text, reply_markup=kb)


@router.callback_query(F.data == "acback")
async def cb_categories_back(call: CallbackQuery):
    text, kb = await _categories_admin_view()
    await safe_edit(call.message, text, kb)
    await call.answer()


@router.callback_query(F.data == "acadd")
async def category_add_start(call: CallbackQuery, state: FSMContext):
    await state.set_state(CategoryFSM.name)
    await call.message.answer(
        "🗂 Yangi kategoriya nomini yozing:", reply_markup=cancel_kb()
    )
    await call.answer()


@router.message(CategoryFSM.name, F.text)
async def category_add_save(message: Message, state: FSMContext):
    name = message.text.strip()
    if len(name) < 2:
        await message.answer("⚠️ Nom juda qisqa, qaytadan yozing.")
        return
    cid = await db.add_category(name)
    await state.clear()
    if cid is None:
        await message.answer("⚠️ Bunday kategoriya allaqachon bor.", reply_markup=admin_menu())
    else:
        await message.answer(f"✅ «{esc(name)}» kategoriyasi qo'shildi.",
                             reply_markup=admin_menu())


@router.callback_query(F.data.startswith("acat:"))
async def cb_category_actions(call: CallbackQuery):
    cid = int(call.data.split(":")[1])
    cat = await db.get_category(cid)
    if not cat:
        await call.answer("Topilmadi", show_alert=True)
        return
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="🗑 O'chirish", callback_data=f"acdel:{cid}"),
        InlineKeyboardButton(text="🔙 Orqaga", callback_data="acback"),
    )
    await safe_edit(call.message, f"🗂 <b>{esc(cat['name'])}</b> — nima qilamiz?",
                    kb.as_markup())
    await call.answer()


@router.callback_query(F.data.startswith("acdel:"))
async def cb_category_delete(call: CallbackQuery):
    cid = int(call.data.split(":")[1])
    ok, err = await db.delete_category(cid)
    if not ok:
        await call.answer(f"⚠️ {err}", show_alert=True)
        return
    text, kb = await _categories_admin_view()
    await safe_edit(call.message, text, kb)
    await call.answer("O'chirildi ✅")


# ======================= Kirim qilish =======================

def _product_pick_kb(products, prefix: str):
    kb = InlineKeyboardBuilder()
    for p in products:
        kb.row(InlineKeyboardButton(
            text=f"{p['name']} · qoldiq {p['quantity']} ta",
            callback_data=f"{prefix}:{p['id']}",
        ))
    return kb.as_markup()


@router.message(F.text == A_STOCK_IN)
async def stock_in_start(message: Message, state: FSMContext):
    await state.set_state(StockInFSM.search)
    await message.answer(
        "📥 <b>Kirim qilish</b>\n\n"
        "Qaysi mahsulot keldi? Nomini yoki ID raqamini yozing:",
        reply_markup=cancel_kb(),
    )


@router.message(StockInFSM.search, F.text)
async def stock_in_search(message: Message, state: FSMContext):
    results = await db.search_products(message.text, limit=10, active_only=False)
    if not results:
        await message.answer("😔 Topilmadi. Boshqacha yozib ko'ring:")
        return
    await message.answer(
        "Mahsulotni tanlang:", reply_markup=_product_pick_kb(results, "kpick")
    )


@router.callback_query(StockInFSM.search, F.data.startswith("kpick:"))
async def stock_in_pick(call: CallbackQuery, state: FSMContext):
    pid = int(call.data.split(":")[1])
    p = await db.get_product(pid)
    if not p:
        await call.answer("Topilmadi", show_alert=True)
        return
    await state.update_data(pid=pid)
    await state.set_state(StockInFSM.quantity)
    await call.message.answer(
        f"📦 <b>{esc(p['name'])}</b>\n"
        f"Hozir omborda: {p['quantity']} ta\n\n"
        f"Nechta keldi?",
        reply_markup=cancel_kb(),
    )
    await call.answer()


@router.message(StockInFSM.quantity, F.text)
async def stock_in_quantity(message: Message, state: FSMContext):
    qty = parse_int(message.text)
    if not qty:
        await message.answer("⚠️ Musbat butun son yozing, masalan: 50")
        return
    await state.update_data(qty=qty)
    await state.set_state(StockInFSM.cost)
    await message.answer(
        "Kelish narxi o'zgardimi? Yangi narxni yozing yoki o'tkazib yuboring:",
        reply_markup=cancel_kb(skip=True),
    )


@router.message(StockInFSM.cost, F.text)
async def stock_in_finish(message: Message, state: FSMContext):
    data = await state.get_data()
    new_cost = None
    if message.text.strip() != BTN_SKIP:
        new_cost = parse_money(message.text)
        if new_cost is None:
            await message.answer("⚠️ Narxni raqam bilan yozing yoki o'tkazib yuboring.")
            return
    await state.clear()

    p, err, _ = await db.change_stock(data["pid"], +data["qty"], "in", "Kirim")
    if err:
        await message.answer(f"⚠️ {err}", reply_markup=admin_menu())
        return
    if new_cost is not None:
        await db.update_product(data["pid"], "cost_price", new_cost)
    await message.answer(
        f"✅ <b>Kirim saqlandi</b>\n\n"
        f"📦 {esc(p['name'])}: +{data['qty']} ta\n"
        f"🔢 Endi omborda: <b>{p['quantity']} ta</b>"
        + (f"\n📉 Yangi kelish narxi: {fmt_money(new_cost)}" if new_cost is not None else ""),
        reply_markup=admin_menu(),
    )


# ======================= Tezkor sotuv (do'kondagi savdo) =======================

@router.message(F.text == A_SALE)
async def quick_sale_start(message: Message, state: FSMContext):
    await state.set_state(QuickSaleFSM.search)
    await message.answer(
        "💵 <b>Tezkor sotuv</b> — do'kondagi naqd savdoni qayd qilish.\n\n"
        "Qaysi mahsulot sotildi? Nomini yoki ID raqamini yozing:",
        reply_markup=cancel_kb(),
    )


@router.message(QuickSaleFSM.search, F.text)
async def quick_sale_search(message: Message, state: FSMContext):
    results = await db.search_products(message.text, limit=10, active_only=True)
    if not results:
        await message.answer("😔 Topilmadi. Boshqacha yozib ko'ring:")
        return
    await message.answer(
        "Mahsulotni tanlang:", reply_markup=_product_pick_kb(results, "spick")
    )


@router.callback_query(QuickSaleFSM.search, F.data.startswith("spick:"))
async def quick_sale_pick(call: CallbackQuery, state: FSMContext):
    pid = int(call.data.split(":")[1])
    p = await db.get_product(pid)
    if not p:
        await call.answer("Topilmadi", show_alert=True)
        return
    if p["quantity"] <= 0:
        await call.answer("Bu mahsulot omborda tugagan ⛔", show_alert=True)
        return
    await state.update_data(pid=pid)
    await state.set_state(QuickSaleFSM.quantity)
    await call.message.answer(
        f"📦 <b>{esc(p['name'])}</b> · {fmt_money(p['price'])}\n"
        f"Omborda: {p['quantity']} ta\n\n"
        f"Nechta sotildi?",
        reply_markup=cancel_kb(),
    )
    await call.answer()


@router.message(QuickSaleFSM.quantity, F.text)
async def quick_sale_quantity(message: Message, state: FSMContext):
    qty = parse_int(message.text)
    if not qty:
        await message.answer("⚠️ Musbat butun son yozing, masalan: 2")
        return
    data = await state.get_data()
    p = await db.get_product(data["pid"])
    if not p or p["quantity"] < qty:
        await message.answer(
            f"⚠️ Omborda faqat {p['quantity'] if p else 0} ta bor. Qaytadan yozing:"
        )
        return
    await state.update_data(qty=qty)
    await state.set_state(QuickSaleFSM.confirm)
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="✅ Qayd qilish", callback_data="ssok"),
        InlineKeyboardButton(text="❌ Bekor qilish", callback_data="ssno"),
    )
    await message.answer(
        f"💵 <b>Sotuvni tasdiqlang:</b>\n\n"
        f"📦 {esc(p['name'])}\n"
        f"🔢 {qty} × {fmt_money(p['price'])} = <b>{fmt_money(qty * p['price'])}</b>",
        reply_markup=kb.as_markup(),
    )


@router.callback_query(QuickSaleFSM.confirm, F.data == "ssok")
async def quick_sale_save(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await state.clear()
    order_id, problems, low = await db.create_order(
        user_id=None,
        phone=None,
        address=None,
        note="Do'kondagi sotuv",
        items=[(data["pid"], data["qty"])],
        source="shop",
        status="delivered",
    )
    if not order_id:
        await safe_edit(call.message,
                        "⚠️ Qayd qilinmadi:\n" + "\n".join(f" • {esc(p)}" for p in problems))
        await call.answer()
        return
    o = await db.get_order(order_id)
    await safe_edit(
        call.message,
        f"✅ <b>Sotuv #{order_id} qayd etildi</b>\n"
        f"💰 Summa: {fmt_money(o['total'])}\n\n"
        f"Ombordan avtomatik ayirildi, statistikaga qo'shildi.",
    )
    await call.message.answer("Admin panel 👇", reply_markup=admin_menu())
    await call.answer()
    await notify_low_stock(call.bot, low)


@router.callback_query(QuickSaleFSM.confirm, F.data == "ssno")
async def quick_sale_cancel(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await safe_edit(call.message, "❌ Sotuv bekor qilindi.")
    await call.message.answer("Admin panel 👇", reply_markup=admin_menu())
    await call.answer()
