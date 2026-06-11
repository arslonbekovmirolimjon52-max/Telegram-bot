"""Admin: statistika, hisobotlar va CSV eksport."""
from aiogram import F, Router
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database import db
from filters import IsAdmin
from keyboards.admin_kb import A_STATS
from utils import exports
from utils.helpers import days_ago_str, esc, fmt_money, now, safe_edit, today_start_str
from utils.reports import build_overall_report, build_period_report

router = Router(name="admin_stats")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


def _stats_menu_kb():
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text="📅 Bugun", callback_data="st:today"),
        InlineKeyboardButton(text="📆 7 kun", callback_data="st:7"),
        InlineKeyboardButton(text="🗓 30 kun", callback_data="st:30"),
    )
    kb.row(
        InlineKeyboardButton(text="📈 Umumiy", callback_data="st:all"),
        InlineKeyboardButton(text="🏆 Top mahsulotlar", callback_data="st:top"),
    )
    kb.row(
        InlineKeyboardButton(text="⚠️ Kam qolganlar", callback_data="st:low"),
        InlineKeyboardButton(text="📤 Eksport (CSV)", callback_data="st:export"),
    )
    return kb.as_markup()


def _back_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="🔙 Statistika menyusi", callback_data="st:menu")
    return kb.as_markup()


@router.message(F.text == A_STATS)
async def stats_menu(message: Message):
    await message.answer(
        "📊 <b>Statistika</b>\n\nQaysi hisobot kerak?",
        reply_markup=_stats_menu_kb(),
    )


@router.callback_query(F.data.startswith("st:"))
async def cb_stats(call: CallbackQuery):
    kind = call.data.split(":")[1]

    if kind == "menu":
        await safe_edit(call.message, "📊 <b>Statistika</b>\n\nQaysi hisobot kerak?",
                        _stats_menu_kb())

    elif kind == "today":
        text = await build_period_report(
            f"Bugungi hisobot — {now().strftime('%d.%m.%Y')}", today_start_str()
        )
        await safe_edit(call.message, text, _back_kb())

    elif kind in ("7", "30"):
        days = int(kind)
        text = await build_period_report(
            f"Oxirgi {days} kunlik hisobot", days_ago_str(days)
        )
        await safe_edit(call.message, text, _back_kb())

    elif kind == "all":
        text = await build_overall_report()
        await safe_edit(call.message, text, _back_kb())

    elif kind == "top":
        top_month = await db.get_top_sold(days_ago_str(30), 10)
        top_all = await db.get_top_sold(None, 10)
        lines = ["🏆 <b>Eng ko'p sotilgan mahsulotlar</b>", "", "📆 Oxirgi 30 kun:"]
        if top_month:
            for i, t in enumerate(top_month, 1):
                lines.append(f"{i}) {esc(t['name'])} — {t['units']} dona "
                             f"({fmt_money(t['revenue'])})")
        else:
            lines.append("  hozircha savdo yo'q")
        lines += ["", "📈 Umumiy:"]
        if top_all:
            for i, t in enumerate(top_all, 1):
                lines.append(f"{i}) {esc(t['name'])} — {t['units']} dona "
                             f"({fmt_money(t['revenue'])})")
        else:
            lines.append("  hozircha savdo yo'q")
        await safe_edit(call.message, "\n".join(lines), _back_kb())

    elif kind == "low":
        low = await db.get_low_stock()
        if not low:
            await call.answer("Kam qolgan mahsulot yo'q ✅", show_alert=True)
            return
        lines = ["⚠️ <b>Kam qolgan mahsulotlar:</b>", ""]
        for p in low:
            lines.append(f" • {esc(p['name'])} — <b>{p['quantity']}</b>/{p['min_quantity']} ta")
        lines += ["", "📥 «Kirim qilish» orqali zaxirani to'ldiring."]
        await safe_edit(call.message, "\n".join(lines), _back_kb())

    elif kind == "export":
        kb = InlineKeyboardBuilder()
        kb.row(InlineKeyboardButton(text="📦 Mahsulotlar (ombor)", callback_data="aexp:products"))
        kb.row(InlineKeyboardButton(text="💵 Savdolar (30 kun)", callback_data="aexp:sales"))
        kb.row(InlineKeyboardButton(text="🔄 Kirim-chiqim (30 kun)", callback_data="aexp:moves"))
        kb.row(InlineKeyboardButton(text="🔙 Orqaga", callback_data="st:menu"))
        await safe_edit(call.message,
                        "📤 <b>Eksport</b> — qaysi ma'lumot kerak?\n"
                        "<i>CSV fayl Excel dasturida ochiladi.</i>",
                        kb.as_markup())

    await call.answer()


@router.callback_query(F.data.startswith("aexp:"))
async def cb_export(call: CallbackQuery):
    kind = call.data.split(":")[1]
    await call.answer("Tayyorlanmoqda...")
    if kind == "products":
        file = await exports.products_csv()
        caption = "📦 Ombordagi barcha mahsulotlar"
    elif kind == "sales":
        file = await exports.sales_csv(30)
        caption = "💵 Oxirgi 30 kunlik savdolar"
    else:
        file = await exports.movements_csv(30)
        caption = "🔄 Oxirgi 30 kunlik kirim-chiqim harakatlari"
    await call.message.answer_document(file, caption=caption)
