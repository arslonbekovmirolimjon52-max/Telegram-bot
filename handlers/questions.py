"""Mijoz bilan suhbat: savol berish (admin bilan aloqa) va fikr bildirish.

Savollarga avval kalit so'zlar asosida tezkor avto-javob beriladi
(ish vaqti, manzil, yetkazib berish, to'lov...), so'ng savol adminlarga
ham yuboriladi — admin bot orqali bevosita javob yozishi mumkin.
"""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database import db
from keyboards.user_kb import BTN_ASK, BTN_FEEDBACK, BTN_SKIP, cancel_kb, main_menu
from states import FeedbackFSM, QuestionFSM
from utils.helpers import esc
from utils.notify import notify_admins

router = Router(name="questions")

# Kalit so'z -> sozlamalar kaliti (tezkor avto-javob uchun)
_KEYWORD_MAP: list[tuple[tuple[str, ...], str]] = [
    (("ish vaqt", "soat nech", "qachon ish", "qachongacha", "ochiq", "yopiq"), "work_hours"),
    (("manzil", "qayer", "qaer", "joylash", "lokatsiya", "adres", "qayda"), "address"),
    (("yetkaz", "dostavka", "kuryer", "olib kel", "jo'nat"), "delivery_info"),
    (("to'lov", "tolov", "payme", "click", "karta", "naqd", "pul o'tkaz"), "payment_info"),
    (("telefon", "raqam", "bog'lan", "qo'ng'iroq", "aloqa"), "phone"),
]


async def find_auto_answer(text: str) -> str | None:
    low = (text or "").lower()
    for keywords, setting_key in _KEYWORD_MAP:
        if any(k in low for k in keywords):
            value = await db.get_setting(setting_key)
            if value:
                label = db.SETTING_LABELS.get(setting_key, setting_key)
                return f"{label}:\n{esc(value)}"
    return None


# ---------- Savol berish ----------

@router.message(F.text == BTN_ASK)
async def ask_start(message: Message, state: FSMContext):
    await state.set_state(QuestionFSM.text)
    await message.answer(
        "💬 Savolingizni yozing — operatorlarimiz tez orada javob beradi.\n"
        "Mahsulot tanlashda maslahat ham so'rashingiz mumkin 🙂",
        reply_markup=cancel_kb(),
    )


@router.message(QuestionFSM.text, F.text)
async def ask_received(message: Message, state: FSMContext):
    text = message.text.strip()[:3500]
    await state.clear()
    await db.add_feedback(message.from_user.id, "question", text)

    # Tezkor avto-javob (agar mos kelsa)
    auto = await find_auto_answer(text)
    if auto:
        await message.answer(f"⚡ <b>Tezkor javob:</b>\n\n{auto}")

    # Adminlarga yuborish (javob tugmasi bilan)
    user = message.from_user
    uname = f" (@{esc(user.username)})" if user.username else ""
    kb = InlineKeyboardBuilder()
    kb.button(text="✍️ Javob yozish", callback_data=f"qreply:{user.id}")
    await notify_admins(
        message.bot,
        f"💬 <b>Yangi savol</b>\n"
        f"👤 {esc(user.full_name)}{uname}\n\n"
        f"«{esc(text)}»",
        kb.as_markup(),
    )
    await message.answer(
        "✅ Savolingiz qabul qilindi!\n"
        "Operator javobi shu yerga, botga keladi.",
        reply_markup=main_menu(),
    )


# ---------- Fikr bildirish ----------

@router.message(F.text == BTN_FEEDBACK)
async def feedback_start(message: Message):
    kb = InlineKeyboardBuilder()
    for n in range(1, 6):
        kb.button(text="⭐" * n, callback_data=f"fbstar:{n}")
    kb.adjust(5)
    await message.answer(
        "✍️ Xizmatimizni baholang:",
        reply_markup=kb.as_markup(),
    )


@router.callback_query(F.data.startswith("fbstar:"))
async def feedback_star(call: CallbackQuery, state: FSMContext):
    rating = int(call.data.split(":")[1])
    await state.set_state(FeedbackFSM.text)
    await state.update_data(rating=rating)
    try:
        await call.message.edit_text(f"Bahoyingiz: {'⭐' * rating}")
    except Exception:
        pass
    await call.message.answer(
        "Fikringizni yozib qoldiring yoki «O'tkazib yuborish» tugmasini bosing:",
        reply_markup=cancel_kb(skip=True),
    )
    await call.answer()


@router.message(FeedbackFSM.text, F.text)
async def feedback_text(message: Message, state: FSMContext):
    data = await state.get_data()
    rating = data.get("rating")
    text = "" if message.text.strip() == BTN_SKIP else message.text.strip()[:3500]
    await state.clear()
    await db.add_feedback(message.from_user.id, "feedback", text, rating)

    user = message.from_user
    uname = f" (@{esc(user.username)})" if user.username else ""
    body = f"✍️ <b>Yangi fikr</b> {'⭐' * (rating or 0)}\n👤 {esc(user.full_name)}{uname}"
    if text:
        body += f"\n\n«{esc(text)}»"
    await notify_admins(message.bot, body)
    await message.answer(
        "🙏 Fikringiz uchun rahmat! Biz uchun juda muhim.",
        reply_markup=main_menu(),
    )
