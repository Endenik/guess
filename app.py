import os
import random
import threading
from flask import Flask
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

TOKEN = os.environ.get("TELEGRAM_TOKEN")
bot = telebot.TeleBot(TOKEN)

games = {}

# ---------- Клавиатуры ----------

def main_menu():
    kb = InlineKeyboardMarkup()
    kb.row(
        InlineKeyboardButton("🔤 Анаграммы", callback_data="menu_anagram"),
        InlineKeyboardButton("🚢 Морской бой", callback_data="menu_seabattle"),
    )
    kb.row(InlineKeyboardButton("ℹ️ Помощь", callback_data="menu_help"))
    return kb

def anagram_keyboard():
    kb = InlineKeyboardMarkup()
    kb.row(
        InlineKeyboardButton("🔁 Другое слово", callback_data="anagram_skip"),
        InlineKeyboardButton("🏠 Меню", callback_data="menu_main"),
    )
    return kb

def again_keyboard(game):
    kb = InlineKeyboardMarkup()
    kb.row(
        InlineKeyboardButton("🔄 Ещё раз", callback_data=f"again_{game}"),
        InlineKeyboardButton("🏠 Меню", callback_data="menu_main"),
    )
    return kb

def sea_keyboard(g):
    kb = InlineKeyboardMarkup()
    for r in range(8):
        row = []
        for c in range(8):
            if (r, c) in g["hits"]:
                row.append(InlineKeyboardButton("🎯" if (r, c) in g["ships"] else "💧", callback_data=f"sea_{r}_{c}"))
            else:
                row.append(InlineKeyboardButton("⬜", callback_data=f"sea_{r}_{c}"))
        kb.row(*row)
    kb.row(InlineKeyboardButton("🏠 Меню", callback_data="menu_main"))
    return kb

# ---------- Анаграммы (словарь ~500 слов) ----------

ANAGRAM_WORDS = [
    "кот","дом","лес","мир","сон","лук","сад","сыр","мяч","нос","рот","ухо","глаз","лоб","пол",
    "вода","зима","лето","осень","весна","рука","нога","стол","стул","окно","дверь","книга","полка","доска",
    "город","море","река","гора","поле","трава","цветок","птица","рыба","зверь","жук","муха","пчела","оса",
    "собака","кошка","мышка","лиса","заяц","волк","медведь","тигр","слон","жираф","зебра","обезьяна","лев","белка",
    "школа","урок","мел","ручка","тетрадь","парта","звонок","перемена","друг","ученик","учитель","класс","кабинет","задача",
    "музыка","песня","танец","театр","кино","актёр","сцена","зал","билет","афиша","концерт","нота","скрипка","пианино","гитара",
    "солнце","луна","звезда","небо","облако","дождь","снег","ветер","гроза","радуга","гром","молния","туман","роса","иней",
    "компьютер","телефон","экран","кнопка","мышь","клавиатура","монитор","принтер","сканер","камера","ноутбук","планшет","зарядка","кабель","флешка",
    "машина","автобус","поезд","самолёт","корабль","лодка","велосипед","мотоцикл","трамвай","метро","такси","грузовик","трактор","ракета",
    "хлеб","молоко","масло","мясо","овощ","фрукт","яблоко","груша","слива","вишня","банан","апельсин","лимон",
    "стена","потолок","крыша","ключ","замок","кровать","диван","кресло","шкаф","ковёр",
    "утро","день","вечер","ночь","час","минута","секунда","неделя","месяц","год","век","эпоха","время","срок","дата",
    "красный","синий","зелёный","жёлтый","белый","чёрный","серый","оранжевый","розовый","фиолетовый","коричневый","голубой","бирюзовый","малиновый","золотой",
    "большой","маленький","высокий","низкий","длинный","короткий","широкий","узкий","толстый","тонкий","старый","новый","быстрый","медленный","сильный",
    "бежать","прыгать","лететь","плыть","ехать","идти","стоять","сидеть","лежать","спать","есть","пить","читать","писать","рисовать",
    "книжка","читатель","писатель","письмо","рассказ","повесть","роман","стихи","поэма",
    "работа","завод","фабрика","офис","магазин","рынок","базар","товар","цена","деньги",
    "доктор","врач","больница","аптека","лекарство","таблетка","укол","пациент","болезнь","здоровье",
    "праздник","подарок","гость","встреча","вечеринка","торт","свеча","шарик","фейерверк","поздравление",
    "погода","прогноз","температура","шторм","ураган","наводнение","засуха","мороз","жара",
    "путешествие","отпуск","вокзал","аэропорт","гостиница","отель","палатка","рюкзак","карта",
    "спорт","футбол","хоккей","теннис","баскетбол","плавание","бег","прыжок","команда","игрок",
    "искусство","картина","художник","музей","выставка","галерея","рамка","краска","кисть","холст",
    "наука","опыт","эксперимент","лаборатория","прибор","формула","закон","теория","гипотеза","открытие",
    "космос","планета","спутник","космонавт","орбита","марс","венера","юпитер",
]

def scramble(word):
    letters = list(word)
    while True:
        random.shuffle(letters)
        s = "".join(letters)
        if s != word:
            return s

def start_anagram(chat_id, uid):
    word = random.choice(ANAGRAM_WORDS)
    scrambled = scramble(word)
    games[uid] = {"type": "anagram", "answer": word, "step": 1}
    bot.send_message(
        chat_id,
        f"🔤 *Анаграмма*\n\nСобери слово из букв:\n`{scrambled}`\n\nНапиши ответ в чат.",
        parse_mode="Markdown",
        reply_markup=anagram_keyboard()
    )

# ---------- Морской бой 8×8, 8 кораблей ----------

def new_sea_game():
    cells = [(r, c) for r in range(8) for c in range(8)]
    ships = random.sample(cells, 8)
    return {"type": "sea", "ships": set(ships), "hits": set(), "moves": 0}

def sea_board_text(g):
    lines = ["🚢 *Морской бой 8×8*", "Найди 8 кораблей за минимум ходов!", ""]
    for r in range(8):
        row = ""
        for c in range(8):
            if (r, c) in g["hits"]:
                row += "🎯 " if (r, c) in g["ships"] else "💧 "
            else:
                row += "⬜ "
        lines.append(row)
    hits = len(g["hits"] & g["ships"])
    lines.append(f"\nПопаданий: {hits}/8 · Ходов: {g['moves']}")
    return "\n".join(lines)

def start_sea(chat_id, uid):
    g = new_sea_game()
    games[uid] = g
    bot.send_message(chat_id, sea_board_text(g), parse_mode="Markdown", reply_markup=sea_keyboard(g))

# ---------- Меню и команды ----------

def show_menu(chat_id):
    bot.send_message(
        chat_id,
        "🎮 *Выбери игру:*",
        parse_mode="Markdown",
        reply_markup=main_menu()
    )

@bot.message_handler(commands=['start'])
def start(message):
    show_menu(message.chat.id)

@bot.message_handler(commands=['help'])
def help_command(message):
    bot.send_message(
        message.chat.id,
        "🎮 *Как играть:*\n\n"
        "🔤 *Анаграммы* — собери слово из перемешанных букв.\n"
        "🚢 *Морской бой* — найди 8 кораблей на поле 8×8.\n\n"
        "Команды:\n"
        "/start — меню игр\n"
        "/help — справка",
        parse_mode="Markdown"
    )

@bot.message_handler(commands=['stop'])
def stop(message):
    games.pop(message.from_user.id, None)
    bot.send_message(message.chat.id, "Игра остановлена. Напиши /start чтобы начать заново.")

# ---------- Анаграммы: ответ текстом ----------

@bot.message_handler(content_types=['text'])
def handle_text(message):
    uid = message.from_user.id
    if uid not in games or games[uid]["type"] != "anagram":
        return
    g = games[uid]
    if message.text.strip().lower() == g["answer"]:
        bot.send_message(
            message.chat.id,
            f"✅ Правильно! Слово: *{g['answer']}*",
            parse_mode="Markdown",
            reply_markup=again_keyboard("anagram")
        )
        del games[uid]
    else:
        bot.send_message(message.chat.id, "❌ Не то. Попробуй ещё раз!")

# ---------- Обработка кнопок ----------

@bot.callback_query_handler(func=lambda call: True)
def handle(call):
    uid = call.from_user.id
    chat_id = call.message.chat.id
    data = call.data
    bot.answer_callback_query(call.id)

    if data == "menu_main":
        show_menu(chat_id)
        return
    if data == "menu_help":
        help_command(call.message)
        return
    if data in ("menu_anagram", "again_anagram"):
        start_anagram(chat_id, uid)
        return
    if data in ("menu_seabattle", "again_seabattle"):
        start_sea(chat_id, uid)
        return

    if data == "anagram_skip":
        if uid in games and games[uid]["type"] == "anagram":
            start_anagram(chat_id, uid)
        return

    if data.startswith("sea_"):
        if uid not in games or games[uid]["type"] != "sea":
            return
        g = games[uid]
        _, r, c = data.split("_")
        r, c = int(r), int(c)
        if (r, c) in g["hits"]:
            return
        g["hits"].add((r, c))
        g["moves"] += 1
        if g["ships"].issubset(g["hits"]):
            bot.edit_message_text(
                f"🎉 Победа! Все 8 кораблей найдены за {g['moves']} ходов!\n\n" + sea_board_text(g),
                chat_id,
                call.message.message_id,
                parse_mode="Markdown",
                reply_markup=again_keyboard("seabattle")
            )
            del games[uid]
            return
        bot.edit_message_text(
            sea_board_text(g),
            chat_id,
            call.message.message_id,
            parse_mode="Markdown",
            reply_markup=sea_keyboard(g)
        )
        return

# ---------- Flask для Render ----------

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
