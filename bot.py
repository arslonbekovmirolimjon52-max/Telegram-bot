"""Do'kon botini ishga tushirish nuqtasi.

Ishlatish:
    1. .env.example dan nusxa olib .env yarating va to'ldiring
    2. pip install -r requirements.txt
    3. python bot.py
"""
import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, BotCommandScopeChat

import config
from database import db
from handlers import (
    admin_orders,
    admin_panel,
    admin_products,
    admin_stats,
    cart,
    catalog,
    common,
    questions,
    user_menu,
)
from utils.scheduler import setup_scheduler

log = logging.getLogger(__name__)


async def set_commands(bot: Bot) -> None:
    user_commands = [
        BotCommand(command="start", description="🏪 Bosh menyu"),
        BotCommand(command="help", description="ℹ️ Yordam"),
        BotCommand(command="cancel", description="❌ Amalni bekor qilish"),
    ]
    await bot.set_my_commands(user_commands)
    admin_commands = user_commands + [
        BotCommand(command="admin", description="🛠 Admin panel"),
    ]
    for admin_id in config.ADMIN_IDS:
        try:
            await bot.set_my_commands(
                admin_commands, scope=BotCommandScopeChat(chat_id=admin_id)
            )
        except Exception:
            # Admin botni hali ishga tushirmagan bo'lsa xato beradi — muammo emas
            pass


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    )
    config.validate()
    await db.init_db()

    bot = Bot(
        token=config.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    # Routerlar tartibi muhim: avval umumiy buyruqlar, keyin admin,
    # keyin mijoz bo'limlari, eng oxirida fallback (user_menu).
    dp.include_routers(
        common.router,
        admin_panel.router,
        admin_products.router,
        admin_orders.router,
        admin_stats.router,
        catalog.router,
        cart.router,
        questions.router,
        user_menu.router,
    )

    scheduler = setup_scheduler(bot)
    await set_commands(bot)
    await bot.delete_webhook(drop_pending_updates=True)

    me = await bot.get_me()
    log.info("Bot ishga tushdi: @%s", me.username)
    try:
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print("Bot to'xtatildi.")
