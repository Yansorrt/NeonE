import asyncio
import logging
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import (Message, InlineKeyboardMarkup, InlineKeyboardButton,
                            WebAppInfo)
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config import BOT_TOKEN, WEBAPP_URL
from database import init_db, create_user, get_user
from api import app
import uvicorn

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

@dp.message(CommandStart())
async def cmd_start(message: Message):
    await create_user(
        message.from_user.id,
        message.from_user.username or "",
        message.from_user.first_name or ""
    )
    user = await get_user(message.from_user.id)

    # Кнопка Web App
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="🎮 ОТКРЫТЬ ИГРУ",
            web_app=WebAppInfo(url=WEBAPP_URL)
        )],
        [InlineKeyboardButton(
            text="💡 Как играть",
            callback_data="howto"
        )],
        [InlineKeyboardButton(
            text="📊 Мой профиль",
            callback_data="profile"
        )],
    ])

    text = (
        f"🌟 <b>NEON EMPIRE</b>\n\n"
        f"Добро пожаловать, <b>{message.from_user.first_name}</b>!\n\n"
        f"Это полноценная экономическая стратегия с PvP, биржей, "
        f"кланами, квестами, чатом и статистикой.\n\n"
        f"💰 Баланс: <b>{user['balance']:,}</b> NEON\n"
        f"⚡ Энергия: <b>{user['energy']}/100</b>\n"
        f"⭐ Уровень: <b>{user['level']}</b>\n\n"
        f"Нажми <b>🎮 ОТКРЫТЬ ИГРУ</b>, чтобы начать!"
    )
    await message.answer(text, reply_markup=kb)

@dp.callback_query(F.data == "howto")
async def cb_howto(call):
    text = (
        "📖 <b>Как играть</b>\n\n"
        "🎮 Игра — это <b>Web App</b> прямо в Telegram. Нажми кнопку в меню бота.\n\n"
        "🏠 <b>Главная</b> — твой профиль и баланс\n"
        "⛏️ <b>Шахта</b> — добывай ресурсы (энергия тратится)\n"
        "🏭 <b>Бизнес</b> — покупай здания для пассивного дохода\n"
        "📈 <b>Биржа</b> — покупай и продавай активы (цены меняются)\n"
        "⚔️ <b>Арена</b> — сражайся с реальными игроками\n"
        "🗺️ <b>Экспедиции</b> — отправь команду на поиски, вернись через N минут\n"
        "🎯 <b>Квесты</b> — ежедневные задания с наградами\n"
        "👥 <b>Друзья</b> — добавляй по ID\n"
        "🏰 <b>Клан</b> — создавай или вступай\n"
        "💬 <b>Чат</b> — общайся со всеми\n"
        "📊 <b>Статистика</b> — топы игроков\n\n"
        "💡 Прогресс сохраняется автоматически"
    )
    await call.message.answer(text)
    await call.answer()

@dp.callback_query(F.data == "profile")
async def cb_profile(call):
    user = await get_user(call.from_user.id)
    if not user:
        await call.answer("Сначала запусти /start", show_alert=True)
        return
    text = (
        f"👤 <b>{user['first_name']}</b>\n\n"
        f"💰 Баланс: <b>{user['balance']:,}</b> NEON\n"
        f"⚡ Энергия: <b>{user['energy']}/100</b>\n"
        f"⭐ Уровень: <b>{user['level']}</b>\n"
        f"🏆 Репутация: <b>{user['reputation']}</b>\n"
        f"📈 Всего заработано: <b>{user['total_earned']:,}</b>\n"
        f"⚔️ Побед: <b>{user['wins']}</b> · Поражений: <b>{user['losses']}</b>"
    )
    await call.message.answer(text)
    await call.answer()

async def run_api():
    config = uvicorn.Config(app, host="0.0.0.0", port=8080, log_level="info")
    server = uvicorn.Server(config)
    await server.serve()

async def main():
    await init_db()
    # Запускаем API и бота параллельно
    asyncio.create_task(run_api())
    await asyncio.sleep(2)
    logging.info("Бот запущен")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())