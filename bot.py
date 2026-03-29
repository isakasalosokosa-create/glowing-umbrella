import asyncio
import sqlite3
import random
from datetime import datetime
from aiogram import Bot, Dispatcher, types, F
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.fsm.storage.memory import MemoryStorage

# ТОКЕН ЗАМЕНИ НА НОВЫЙ
TOKEN = "7991920232:AAFgSw82BeYdJ0imvYoaNkashAtoMd9gyC0"

bot = Bot(token=TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# База данных
conn = sqlite3.connect("game_bot.db")
cursor = conn.cursor()
cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    balance INTEGER DEFAULT 2500,
    last_bonus TEXT
)
""")
conn.commit()

def get_user(user_id):
    cursor.execute("SELECT balance, last_bonus FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    if not row:
        cursor.execute("INSERT INTO users (user_id, balance, last_bonus) VALUES (?, 2500, NULL)", (user_id,))
        conn.commit()
        return 2500, None
    return row

def update_balance(user_id, delta):
    cursor.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (delta, user_id))
    conn.commit()

def set_last_bonus(user_id, time_str):
    cursor.execute("UPDATE users SET last_bonus = ? WHERE user_id = ?", (time_str, user_id))
    conn.commit()

# Игры
def play_mines(bet):
    mult = random.choice([0, 0, 0.5, 1.5, 2, 2.5, 3])
    win = int(bet * mult)
    return win, mult

def play_joker(bet):
    mult = random.choice([0, 0, 0.3, 1.2, 2, 2.2, 3.5])
    win = int(bet * mult)
    return win, mult

def play_casino(bet):
    mult = random.choice([0, 0.2, 0.5, 1, 1.5, 2, 2.5, 5])
    win = int(bet * mult)
    return win, mult

# ИСПРАВЛЕНО: message.date уже datetime объект
def is_fresh(message: Message) -> bool:
    now = datetime.now()
    msg_time = message.date  # УЖЕ datetime, не нужен fromtimestamp
    diff = (now - msg_time).total_seconds()
    return diff <= 10

# КОМАНДА СТАРТ
@dp.message(lambda msg: msg.text and msg.text.lower() == "старт")
async def start_cmd(message: Message):
    if not is_fresh(message):
        return
    await message.answer("🎲 Бот готов.\n\nКоманды:\nмины [ставка]\nджокер [ставка]\nказино [ставка]\nб — баланс")

# БАЛАНС
@dp.message(lambda msg: msg.text and msg.text.lower() in ["б", "баланс"])
async def balance_cmd(message: Message):
    if not is_fresh(message):
        return
    user_id = message.from_user.id
    balance, _ = get_user(user_id)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎁 БОНУС 2500", callback_data="bonus")]
    ])
    await message.answer(f"💰 Баланс: {balance} тонн", reply_markup=keyboard)

# БОНУС
@dp.callback_query(lambda c: c.data == "bonus")
async def bonus_callback(callback: CallbackQuery):
    user_id = callback.from_user.id
    balance, last_bonus_str = get_user(user_id)
    now = datetime.now()
    if last_bonus_str:
        last = datetime.fromisoformat(last_bonus_str)
        hours_passed = (now - last).total_seconds() / 3600
        if hours_passed < 10:
            left = 10 - hours_passed
            await callback.answer(f"Бонус через {left:.1f} ч", show_alert=True)
            return
    new_balance = balance + 2500
    cursor.execute("UPDATE users SET balance = ? WHERE user_id = ?", (new_balance, user_id))
    set_last_bonus(user_id, now.isoformat())
    conn.commit()
    await callback.message.edit_text(f"💰 +2500 тонн!\nНовый баланс: {new_balance} тонн")
    await callback.answer()

# ИГРОВЫЕ КОМАНДЫ
@dp.message(lambda msg: msg.text and len(msg.text.split()) == 2)
async def game_command(message: Message):
    if not is_fresh(message):
        return
    user_id = message.from_user.id
    text = message.text.lower()
    parts = text.split()
    game_name = parts[0]
    try:
        bet = int(parts[1])
    except:
        return
    balance, _ = get_user(user_id)
    if bet < 1:
        await message.answer("❌ Ставка должна быть от 1 тонны")
        return
    if bet > balance:
        await message.answer(f"❌ Не хватает тонн. Баланс: {balance}")
        return
    if game_name == "мины":
        win, mult = play_mines(bet)
    elif game_name == "джокер":
        win, mult = play_joker(bet)
    elif game_name == "казино":
        win, mult = play_casino(bet)
    else:
        return
    delta = win - bet
    update_balance(user_id, delta)
    new_balance = balance + delta
    if win > bet:
        await message.answer(f"🎉 ВЫИГРАЛ! +{win} тонн (x{mult})\n💰 Баланс: {new_balance} тонн")
    elif win == bet:
        await message.answer(f"🤝 Ничья. Вернули {win} тонн\n💰 Баланс: {new_balance} тонн")
    else:
        await message.answer(f"😞 ПРОИГРАЛ. {win} тонн (x{mult})\n💰 Баланс: {new_balance} тонн")

# ЗАПУСК
async def main():
    print("✅ Бот запущен и работает!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())