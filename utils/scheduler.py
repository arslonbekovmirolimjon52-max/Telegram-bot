"""Avtomatik vazifalar: kunlik va haftalik hisobotlar.

Bot hech qanday qo'shimcha buyruqsiz, o'zi mustaqil ravishda adminlarga
hisobot yuborib turadi.
"""
import logging

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler

import config
from utils.helpers import days_ago_str, now, today_start_str
from utils.notify import notify_admins
from utils.reports import build_period_report

log = logging.getLogger(__name__)


async def send_daily_report(bot: Bot) -> None:
    title = f"Kunlik hisobot — {now().strftime('%d.%m.%Y')}"
    text = await build_period_report(title, today_start_str())
    text += "\n\n🤖 <i>Avtomatik hisobot</i>"
    await notify_admins(bot, text)
    log.info("Kunlik hisobot yuborildi")


async def send_weekly_report(bot: Bot) -> None:
    title = "Haftalik hisobot — oxirgi 7 kun"
    text = await build_period_report(title, days_ago_str(7))
    text += "\n\n🤖 <i>Avtomatik hisobot</i>"
    await notify_admins(bot, text)
    log.info("Haftalik hisobot yuborildi")


def setup_scheduler(bot: Bot) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone=config.TIMEZONE)
    scheduler.add_job(
        send_daily_report, "cron",
        hour=config.DAILY_REPORT_HOUR, minute=0, args=[bot],
    )
    scheduler.add_job(
        send_weekly_report, "cron",
        day_of_week="mon", hour=9, minute=0, args=[bot],
    )
    scheduler.start()
    log.info(
        "Rejalashtiruvchi ishga tushdi: kunlik %02d:00, haftalik dush 09:00 (%s)",
        config.DAILY_REPORT_HOUR, config.TIMEZONE,
    )
    return scheduler
