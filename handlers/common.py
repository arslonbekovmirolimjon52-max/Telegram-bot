"""Umumiy buyruqlar: /start, /help, bekor qilish, noop."""
from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import config
from database import db
from keyboards.admin_kb import admin_menu
from keyboards.user_kb import BTN_CANCEL, main_menu
from utils.helpers import esc

router = Router(name="common")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    user = message.from_user
    await db.upsert_user(user.id, user.full_name, user.username)
    shop_name = await db.get_setting("shop_name")
    text = (
        f"Assalomu alaykum, <b>{esc(user.full_name)}</b>! 👋\n\n"
        f"🏪 <b>{esc(shop_name)}</b> rasmiy botiga xush kelibsiz!\n\n"
        "Bu bot orqali siz:\n"
        "🛍 Mahsulotlar katalogini ko'rasiz\n"
        "🛒 Onlayn buyurtma berasiz\n"
        "🔥 Eng zo'r mahsulotlar bo'yicha tavsiya olasiz\n"
        "💬 Savol berib, maslahat olasiz\n\n"
        "Quyidagi menyudan foydalaning 👇"
    )
    if user.id in config.ADMIN_IDS:
        text += "\n\n🛠 Siz adminsiz — boshqaruv paneli: /admin"
    await message.answer(text, reply_markup=main_menu())


@router.message(Command("help"))
async def cmd_help(message: Message):
    text = (
        "ℹ️ <b>Yordam</b>\n\n"
        "🛍 <b>Katalog</b> — mahsulotlarni ko'rish va savatga qo'shish\n"
        "🛒 <b>Savat</b> — tanlangan mahsulotlar va buyurtma berish\n"
        "📦 <b>Buyurtmalarim</b> — buyurtmalaringiz holati\n"
        "🔥 <b>Tavsiyalar</b> — eng ko'p sotilayotgan va yangi mahsulotlar\n"
        "💬 <b>Savol berish</b> — do'kon bilan bevosita suhbat\n\n"
        "Buyruqlar:\n"
        "/start — bosh menyu\n"
        "/cancel — joriy amalni bekor qilish"
    )
    if message.from_user.id in config.ADMIN_IDS:
        text += "\n/admin — admin panel"
    await message.answer(text)


@router.message(Command("cancel"))
@router.message(F.text == BTN_CANCEL)
async def cmd_cancel(message: Message, state: FSMContext):
    current = await state.get_state()
    await state.clear()
    if message.from_user.id in config.ADMIN_IDS:
        kb = admin_menu()
    else:
        kb = main_menu()
    if current is None:
        await message.answer("Bekor qilinadigan amal yo'q 🙂", reply_markup=kb)
    else:
        await message.answer("❌ Amal bekor qilindi.", reply_markup=kb)


@router.callback_query(F.data == "noop")
async def cb_noop(call: CallbackQuery):
    await call.answer()
