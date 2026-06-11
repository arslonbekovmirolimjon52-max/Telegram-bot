"""Admin panel: kirish, mijozlar, xabar tarqatish, sozlamalar, savolga javob."""
import asyncio

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database import db
from filters import IsAdmin
from keyboards.admin_kb import (
    A_BROADCAST,
    A_CLIENTS,
    A_SETTINGS,
    A_USERMODE,
    admin_menu,
)
from keyboards.user_kb import main_menu, cancel_kb
from states import AdminReplyFSM, BroadcastFSM, SettingFSM
from utils.helpers import esc, safe_edit

router = Router(name="admin_panel")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "🛠 <b>Admin panel</b>\n\nKerakli bo'limni tanlang 👇",
        reply_markup=admin_menu(),
    )


@router.message(F.text == A_USERMODE)
async def user_mode(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "👤 Mijoz rejimiga o'tdingiz.\nAdmin panelga qaytish: /admin",
        reply_markup=main_menu(),
    )


# ---------- Mijozlar ----------

@router.message(F.text == A_CLIENTS)
async def clients_info(message: Message):
    stats = await db.users_stats()
    await message.answer(
        f"👥 <b>Mijozlar</b>\n\n"
        f"Jami: <b>{stats['total']} ta</b>\n"
        f"Bugun qo'shilgan: {stats['today']} ta\n"
        f"Botni bloklagan: {stats['blocked']} ta\n\n"
        f"📣 Hammaga e'lon yuborish — «{A_BROADCAST}» bo'limida."
    )


# ---------- Xabar tarqatish ----------

@router.message(F.text == A_BROADCAST)
async def broadcast_start(message: Message, state: FSMContext):
    await state.set_state(BroadcastFSM.content)
    await message.answer(
        "📣 Barcha mijozlarga yuboriladigan xabarni jo'nating.\n"
        "(matn, rasm, video — istalgan ko'rinishda)",
        reply_markup=cancel_kb(),
    )


@router.message(BroadcastFSM.content)
async def broadcast_preview(message: Message, state: FSMContext):
    await state.update_data(chat_id=message.chat.id, message_id=message.message_id)
    await state.set_state(BroadcastFSM.confirm)
    count = len(await db.get_all_user_ids())
    kb = InlineKeyboardBuilder()
    kb.row(
        InlineKeyboardButton(text=f"📣 Yuborish ({count} kishiga)", callback_data="bcok"),
        InlineKeyboardButton(text="❌ Bekor qilish", callback_data="bcno"),
    )
    await message.answer(
        "👆 Yuqoridagi xabar barcha mijozlarga yuboriladi. Tasdiqlaysizmi?",
        reply_markup=kb.as_markup(),
    )


@router.callback_query(BroadcastFSM.confirm, F.data == "bcok")
async def broadcast_send(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await state.clear()
    await safe_edit(call.message, "📤 Yuborilmoqda, kuting...")
    await call.answer()

    user_ids = await db.get_all_user_ids()
    sent = failed = 0
    for uid in user_ids:
        try:
            await call.bot.copy_message(
                chat_id=uid,
                from_chat_id=data["chat_id"],
                message_id=data["message_id"],
            )
            sent += 1
        except Exception:
            failed += 1
            await db.set_user_blocked(uid, True)
        await asyncio.sleep(0.05)  # Telegram limitlariga rioya

    await call.message.answer(
        f"✅ <b>Tarqatish yakunlandi</b>\n\n"
        f"📬 Yetkazildi: {sent} ta\n"
        f"🚫 Yetkazilmadi (bloklagan): {failed} ta",
        reply_markup=admin_menu(),
    )


@router.callback_query(BroadcastFSM.confirm, F.data == "bcno")
async def broadcast_cancel(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await safe_edit(call.message, "❌ Tarqatish bekor qilindi.")
    await call.message.answer("Admin panel 👇", reply_markup=admin_menu())
    await call.answer()


# ---------- Sozlamalar ----------

def _settings_kb():
    kb = InlineKeyboardBuilder()
    for key, label in db.SETTING_LABELS.items():
        kb.button(text=label, callback_data=f"aset:{key}")
    kb.adjust(2)
    return kb.as_markup()


@router.message(F.text == A_SETTINGS)
async def settings_menu(message: Message):
    s = await db.get_all_settings()
    lines = ["⚙️ <b>Do'kon sozlamalari</b>", ""]
    for key, label in db.SETTING_LABELS.items():
        lines.append(f"{label}: {esc(s.get(key, ''))}")
    lines += ["", "O'zgartirish uchun bo'limni tanlang 👇"]
    await message.answer("\n".join(lines), reply_markup=_settings_kb())


@router.callback_query(F.data.startswith("aset:"))
async def setting_edit_start(call: CallbackQuery, state: FSMContext):
    key = call.data.split(":")[1]
    if key not in db.SETTING_LABELS:
        await call.answer()
        return
    current = await db.get_setting(key)
    await state.set_state(SettingFSM.value)
    await state.update_data(key=key)
    await call.message.answer(
        f"{db.SETTING_LABELS[key]}\n"
        f"Hozirgi qiymat: <i>{esc(current)}</i>\n\n"
        f"Yangi qiymatni yozing:",
        reply_markup=cancel_kb(),
    )
    await call.answer()


@router.message(SettingFSM.value, F.text)
async def setting_edit_save(message: Message, state: FSMContext):
    data = await state.get_data()
    await state.clear()
    await db.set_setting(data["key"], message.text.strip())
    await message.answer(
        f"✅ {db.SETTING_LABELS[data['key']]} yangilandi.",
        reply_markup=admin_menu(),
    )


# ---------- Mijoz savoliga javob ----------

@router.callback_query(F.data.startswith("qreply:"))
async def question_reply_start(call: CallbackQuery, state: FSMContext):
    target_id = int(call.data.split(":")[1])
    await state.set_state(AdminReplyFSM.text)
    await state.update_data(target_id=target_id)
    await call.message.answer(
        "✍️ Mijozga yuboriladigan javobni yozing:",
        reply_markup=cancel_kb(),
    )
    await call.answer()


@router.message(AdminReplyFSM.text, F.text)
async def question_reply_send(message: Message, state: FSMContext):
    data = await state.get_data()
    await state.clear()
    target_id = data["target_id"]
    try:
        await message.bot.send_message(
            target_id,
            f"💬 <b>Do'kon javobi:</b>\n\n{esc(message.text.strip())}",
        )
        await message.answer("✅ Javob mijozga yuborildi.", reply_markup=admin_menu())
    except Exception:
        await message.answer(
            "🚫 Yuborilmadi — mijoz botni bloklagan ko'rinadi.",
            reply_markup=admin_menu(),
        )
