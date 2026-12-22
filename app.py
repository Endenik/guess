import os
import threading
from flask import Flask
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

TOKEN = os.environ.get("TELEGRAM_TOKEN")
bot = telebot.TeleBot(TOKEN)
games = {}

def game_keyboard():
    kb = InlineKeyboardMarkup()
    kb.row(
        InlineKeyboardButton("Да", callback_data="yes"),
        InlineKeyboardButton("Нет", callback_data="no"),
        InlineKeyboardButton("Равно", callback_data="eq"),
    )
    return kb

def again_keyboard():
    kb = InlineKeyboardMarkup()
    kb.add(InlineKeyboardButton("🔄 Играть снова", callback_data="again"))
    return kb

def start_game(chat_id, uid):
    games[uid] = {"lo": 1, "hi": 1000, "step": 1}
    mid = (1 + 1000) // 2
    bot.send_message(
        chat_id,
        f"🎮 Загадай число от 1 до 1000.\n\nШаг 1: Число больше {mid}?",
        reply_markup=game_keyboard()
    )

@bot.message_handler(commands=['start'])
def start(message):
    start_game(message.chat.id, message.from_user.id)

@bot.message_handler(commands=['stop'])
def stop(message):
    games.pop(message.from_user.id, None)
    bot.send_message(message.chat.id, "Игра остановлена. Напиши /start чтобы начать заново.")

@bot.message_handler(commands=['help'])
def help_command(message):
    bot.send_message(
        message.chat.id,
        "🎮 *Как играть:*\n\n"
        "1. Нажми /start\n"
        "2. Загадай число от 1 до 1000\n"
        "3. Отвечай на вопросы кнопками:\n"
        "   • *Да* — число больше\n"
        "   • *Нет* — число меньше\n"
        "   • *Равно* — бот угадал\n\n"
        "Я угадаю за 10 вопросов или меньше!\n\n"
        "Команды:\n"
        "/start — новая игра\n"
        "/stop — остановить игру\n"
        "/help — эта справка",
        parse_mode="Markdown"
    )

@bot.callback_query_handler(func=lambda call: True)
def handle(call):
    uid = call.from_user.id
    bot.answer_callback_query(call.id)

    if call.data == "again":
        bot.edit_message_text("🔄 Новая игра!", call.message.chat.id, call.message.message_id)
        start_game(call.message.chat.id, uid)
        return

    if uid not in games:
        bot.edit_message_text("Напиши /start чтобы начать игру.", call.message.chat.id, call.message.message_id)
        return

    g = games[uid]
    mid = (g["lo"] + g["hi"]) // 2

    if call.data == "yes":
        g["lo"] = mid + 1
    elif call.data == "no":
        g["hi"] = mid - 1
    elif call.data == "eq":
        bot.edit_message_text(
            f"🎯 Твоё число: {mid}!",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=again_keyboard()
        )
        del games[uid]
        return

    g["step"] += 1

    if g["lo"] > g["hi"]:
        bot.edit_message_text(
            "🤔 Ответы противоречат друг другу.",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=again_keyboard()
        )
        del games[uid]
    elif g["lo"] == g["hi"]:
        bot.edit_message_text(
            f"🎯 Твоё число: {g['lo']}!",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=again_keyboard()
        )
        del games[uid]
    else:
        new_mid = (g["lo"] + g["hi"]) // 2
        bot.edit_message_text(
            f"Шаг {g['step']}: Число больше {new_mid}?",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=game_keyboard()
        )

app = Flask(__name__)

@app.route("/")
@app.route("/health")
def health():
    return "OK"

def run_bot():
    bot.infinity_polling()

threading.Thread(target=run_bot, daemon=True).start()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
