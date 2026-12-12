"""Точка входа PSX Bot v1.0 — Spawn World (aiogram 3 + Rich UI)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware, Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, CallbackQuery, Message, TelegramObject

import config
from database import db
from engine import touch_player
from handlers import admin, eggs, inventory, machines, menu_farm
from rich_ui import close_http_session

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("psx.bot")


class BanAndActivityMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        tg_user = data.get("event_from_user") or getattr(event, "from_user", None)
        if tg_user and not tg_user.is_bot:
            touch_player(tg_user.id)
            u = await db.get_user(tg_user.id)
            if u and int(u.get("is_banned") or 0) == 1 and not await db.is_admin(tg_user.id):
                if isinstance(event, Message):
                    await event.answer("🚫 Ваш аккаунт заблокирован.")
                elif isinstance(event, CallbackQuery):
                    await event.answer("🚫 Вы заблокированы.", show_alert=True)
                return None
        return await handler(event, data)


async def main() -> None:
    if not config.BOT_TOKEN or "ВСТАВЬ_СЮДА" in config.BOT_TOKEN:
        raise RuntimeError(
            "❌ Не задан BOT_TOKEN!\n"
            "Создай файл `.env` рядом с `bot.py` (скопируй `.env.example`) и впиши туда BOT_TOKEN и OWNER_ID."
        )

    await db.init()

    bot = Bot(token=config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.update.outer_middleware(BanAndActivityMiddleware())

    dp.include_router(menu_farm.router)
    dp.include_router(eggs.router)
    dp.include_router(inventory.router)
    dp.include_router(machines.router)
    dp.include_router(admin.router)

    @dp.callback_query(F.data == "noop")
    async def cb_noop(cb: CallbackQuery) -> None:
        await cb.answer()

    await bot.set_my_commands([
        BotCommand(command="start",    description="Главное меню Spawn World"),
        BotCommand(command="farm",     description="Фарм биома и Magma Chest"),
        BotCommand(command="eggs",     description="Магазин яиц (Обычные, Golden, Limited)"),
        BotCommand(command="inv",      description="Инвентарь питомцев и Equip Best"),
        BotCommand(command="machines", description="Машины: Golden, Fusing, Rainbow, Upgrades"),
        BotCommand(command="biomes",   description="Карта 9 биомов Spawn World"),
        BotCommand(command="ranks",    description="Ранги, Rank Rewards и Лидерборды"),
        BotCommand(command="boosts",   description="Активация бустов"),
        BotCommand(command="profile",  description="Профиль и промокоды"),
    ])

    me = await bot.get_me()
    logger.info("🐾 PSX Bot @%s (%s — %s) запущен! Rich UI: %s", me.username, config.BOT_VERSION, config.WORLD_TITLE, config.USE_RICH_MESSAGES)

    try:
        await dp.start_polling(bot)
    finally:
        await close_http_session()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
