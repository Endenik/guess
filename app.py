import os
import random
import threading
from flask import Flask
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

TOKEN = os.environ.get("TELEGRAM_TOKEN")
bot = telebot.TeleBot(TOKEN)

games = {}
stats = {}  # uid -> {game: {"played": n, "won": n, "best": n}}

# ---------- Статистика ----------

def get_stats(uid):
    return stats.setdefault(uid, {
        "guess": {"played": 0, "won": 0, "best": None},
        "anagram": {"played": 0, "won": 0, "best": None},
        "sea": {"played": 0, "won": 0, "best": None},
    })

def record_start(uid, game):
    s = get_stats(uid)[game]
    s["played"] += 1

def record_win(uid, game, score=None):
    s = get_stats(uid)[game]
    s["won"] += 1
    if score is not None:
        if s["best"] is None or score < s["best"]:
            s["best"] = score

def stats_text(uid):
    s = get_stats(uid)
    lines = ["📊 *Статистика*", ""]
    names = {"guess": "🔢 Угадай число", "anagram": "🔤 Анаграммы", "sea": "🚢 Морской бой"}
    for key, name in names.items():
        d = s[key]
        best = d["best"] if d["best"] is not None else "—"
        lines.append(f"{name}: партий {d['played']}, побед {d['won']}, лучший результат {best}")
    return "\n".join(lines)

# ---------- Клавиатуры ----------

def main_menu():
    kb = InlineKeyboardMarkup()
    kb.row(
        InlineKeyboardButton("🔢 Угадай число", callback_data="menu_guess"),
        InlineKeyboardButton("🔤 Анаграммы", callback_data="menu_anagram"),
    )
    kb.row(InlineKeyboardButton("🚢 Морской бой", callback_data="menu_seabattle"))
    kb.row(
        InlineKeyboardButton("📊 Статистика", callback_data="menu_stats"),
        InlineKeyboardButton("ℹ️ Помощь", callback_data="menu_help"),
    )
    return kb

def guess_keyboard():
    kb = InlineKeyboardMarkup()
    kb.row(
        InlineKeyboardButton("Да", callback_data="yes"),
        InlineKeyboardButton("Нет", callback_data="no"),
        InlineKeyboardButton("Равно", callback_data="eq"),
    )
    return kb

def anagram_keyboard():
    kb = InlineKeyboardMarkup()
    kb.row(
        InlineKeyboardButton("💡 Подсказка", callback_data="anagram_hint"),
        InlineKeyboardButton("🔁 Другое слово", callback_data="anagram_skip"),
    )
    kb.row(InlineKeyboardButton("🏠 Меню", callback_data="menu_main"))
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
    for r in range(5):
        row = []
        for c in range(5):
            if (r, c) in g["hits"]:
                row.append(InlineKeyboardButton("🎯" if (r, c) in g["ships"] else "💧", callback_data=f"sea_{r}_{c}"))
            else:
                row.append(InlineKeyboardButton("⬜", callback_data=f"sea_{r}_{c}"))
        kb.row(*row)
    kb.row(InlineKeyboardButton("🏠 Меню", callback_data="menu_main"))
    return kb

# ---------- Угадай число ----------

def start_guess(chat_id, uid):
    record_start(uid, "guess")
    games[uid] = {"type": "guess", "lo": 1, "hi": 1000, "step": 1}
    mid = (1 + 1000) // 2
    bot.send_message(
        chat_id,
        f"🔢 *Угадай число*\n\nЗагадай число от 1 до 1000.\n"
        f"Я спрашиваю: «Число больше {mid}?»\n"
        "Жми «Да» или «Нет». Если угадал — жми «Равно».",
        parse_mode="Markdown",
        reply_markup=guess_keyboard()
    )

# ---------- Анаграммы ----------

ANAGRAM_WORDS = [
    ("кот", "домашнее животное, ловит мышей"),
    ("дом", "здание, где живут люди"),
    ("лес", "много деревьев"),
    ("мир", "всё, что нас окружает; отсутствие войны"),
    ("сон", "бывает ночью, когда спишь"),
    ("лук", "овощ, от которого плачут"),
    ("сад", "участок с деревьями и цветами"),
    ("сыр", "молочный продукт, его едят с хлебом"),
    ("мяч", "им играют в футбол"),
    ("нос", "орган обоняния"),
    ("вода", "без неё не прожить, льётся из крана"),
    ("зима", "самое холодное время года"),
    ("лето", "самое тёплое время года"),
    ("осень", "время года, когда желтеют листья"),
    ("весна", "время года, когда тает снег"),
    ("рука", "часть тела с пятью пальцами"),
    ("нога", "на ней ходим, обуваем"),
    ("стол", "за ним едят и работают"),
    ("стул", "на нём сидят"),
    ("окно", "через него смотрят на улицу"),
    ("дверь", "через неё входят в комнату"),
    ("книга", "её читают, в ней страницы"),
    ("город", "крупное поселение с улицами"),
    ("море", "большой водоём с солёной водой"),
    ("река", "течёт, впадает в море"),
    ("гора", "высокая вершина"),
    ("поле", "там растёт пшеница"),
    ("трава", "зелёная, растёт на земле"),
    ("цветок", "красивое растение, бывает с запахом"),
    ("птица", "летает, поёт"),
    ("рыба", "плавает, живёт в воде"),
    ("собака", "друг человека, лает"),
    ("кошка", "мяукает, ловит мышей"),
    ("лиса", "хитрая, рыжая"),
    ("заяц", "длинные уши, боится волка"),
    ("волк", "серый, живёт в лесу"),
    ("медведь", "большой, любит мёд"),
    ("тигр", "полосатый хищник"),
    ("слон", "самое крупное сухопутное животное"),
    ("жираф", "самое высокое животное"),
    ("школа", "там учатся дети"),
    ("урок", "45 минут в школе"),
    ("ручка", "ею пишут"),
    ("тетрадь", "в ней пишут в клетку или линейку"),
    ("друг", "тот, кто всегда рядом и поможет"),
    ("учитель", "учит детей в школе"),
    ("музыка", "её слушают, из нот"),
    ("песня", "музыка со словами"),
    ("танец", "движения под музыку"),
    ("театр", "там показывают спектакли"),
    ("кино", "фильм на большом экране"),
    ("билет", "нужен, чтобы пройти на мероприятие"),
    ("солнце", "светит днём, жёлтое"),
    ("луна", "светит ночью"),
    ("звезда", "светится в ночном небе"),
    ("небо", "над нами, голубое днём"),
    ("облако", "белое, плывёт по небу"),
    ("дождь", "капает с неба"),
    ("снег", "белый, зимой"),
    ("ветер", "дует, качает деревья"),
    ("гроза", "гром и молния"),
    ("радуга", "разноцветная после дождя"),
    ("компьютер", "на нём работают и играют"),
    ("телефон", "по нему звонят"),
    ("экран", "на него смотрят"),
    ("кнопка", "на неё нажимают"),
    ("машина", "на ней ездят по дороге"),
    ("автобус", "возит людей по городу"),
    ("поезд", "едет по рельсам"),
    ("самолёт", "летает в небе"),
    ("корабль", "плавает по морю"),
    ("велосипед", "два колеса, педали"),
    ("хлеб", "его пекут из муки"),
    ("молоко", "белое, даёт корова"),
    ("яблоко", "фрукт, бывает красным и зелёным"),
    ("банан", "жёлтый, длинный"),
    ("стена", "ограждает комнату"),
    ("крыша", "над домом"),
    ("ключ", "открывает замок"),
    ("кровать", "на ней спят"),
    ("диван", "мягкая мебель, на нём сидят"),
    ("шкаф", "там висит одежда"),
    ("утро", "начало дня"),
    ("вечер", "конец дня"),
    ("ночь", "тёмное время суток"),
    ("час", "60 минут"),
    ("минута", "60 секунд"),
    ("неделя", "7 дней"),
    ("месяц", "12 в году"),
    ("год", "365 дней"),
    ("красный", "цвет крови"),
    ("синий", "цвет неба"),
    ("зелёный", "цвет травы"),
    ("жёлтый", "цвет солнца"),
    ("белый", "цвет снега"),
    ("чёрный", "самый тёмный цвет"),
    ("большой", "противоположность маленькому"),
    ("маленький", "противоположность большому"),
    ("быстрый", "противоположность медленному"),
    ("медленный", "противоположность быстрому"),
    ("работа", "то, что делают за деньги"),
    ("магазин", "там покупают продукты"),
    ("доктор", "лечит людей"),
    ("врач", "лечит людей"),
    ("больница", "там лечат"),
    ("праздник", "веселье, подарки"),
    ("подарок", "дарят на праздник"),
    ("погода", "то, что за окном"),
    ("мороз", "сильный холод"),
    ("жара", "сильная теплота"),
    ("спорт", "бег, футбол, плавание"),
    ("футбол", "игра с мячом и голами"),
    ("хоккей", "игра на льду с шайбой"),
    ("картина", "её рисуют"),
    ("музей", "там выставлены экспонаты"),
    ("наука", "изучает мир"),
    ("опыт", "проводят в лаборатории"),
    ("космос", "там звёзды и планеты"),
    ("планета", "Земля, Марс, Венера"),
    ("ракета", "летит в космос"),
]

def scramble(word):
    letters = list(word)
    while True:
        random.shuffle(letters)
        s = "".join(letters)
        if s != word:
            return s

def start_anagram(chat_id, uid):
    word, assoc = random.choice(ANAGRAM_WORDS)
    scrambled = scramble(word)
    record_start(uid, "anagram")
    games[uid] = {
        "type": "anagram",
        "answer": word,
        "assoc": assoc,
        "scrambled": scrambled,
        "hint_level": 0,
    }
    bot.send_message(
        chat_id,
        "🔤 *Анаграмма*\n\n"
        f"Собери слово из букв: `{scrambled}`\n\n"
        "Напиши ответ в чат. Нужна помощь — жми «💡 Подсказка».",
        parse_mode="Markdown",
        reply_markup=anagram_keyboard()
    )

def anagram_hint(uid):
    g = games.get(uid)
    if not g or g["type"] != "anagram":
        return "Игра не активна. Нажми /start."
    word = g["answer"]
    level = g["hint_level"]
    if level == 0:
        g["hint_level"] = 1
        return f"💡 Подсказка 1/4: в слове *{len(word)}* букв."
    if level == 1:
        g["hint_level"] = 2
        return f"💡 Подсказка 2/4: первая буква — *{word[0].upper()}*."
    if level == 2:
        g["hint_level"] = 3
        return f"💡 Подсказка 3/4: последняя буква — *{word[-1].upper()}*."
    g["hint_level"] = 4
    return f"💡 Подсказка 4/4: {g['assoc']}."

# ---------- Морской бой 5×5, 5 кораблей ----------

def new_sea_game():
    cells = [(r, c) for r in range(5) for c in range(5)]
    ships = random.sample(cells, 5)
    return {"type": "sea", "ships": set(ships), "hits": set(), "moves": 0}

def sea_board_text(g):
    lines = ["🚢 *Морской бой 5×5*", "Найди 5 кораблей. Жми на клетки.", ""]
    for r in range(5):
        row = ""
        for c in range(5):
            if (r, c) in g["hits"]:
                row += "🎯 " if (r, c) in g["ships"] else "💧 "
            else:
                row += "⬜ "
        lines.append(row)
    hits = len(g["hits"] & g["ships"])
    lines.append(f"\nПопаданий: {hits}/5 · Ходов: {g['moves']}")
    return "\n".join(lines)

def start_sea(chat_id, uid):
    record_start(uid, "sea")
    g = new_sea_game()
    games[uid] = g
    bot.send_message(chat_id, sea_board_text(g), parse_mode="Markdown", reply_markup=sea_keyboard(g))

# ---------- Меню и команды ----------

def show_menu(chat_id):
    bot.send_message(
        chat_id,
        "🎮 *Главное меню*\nВыбери игру кнопкой ниже:",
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
        "ℹ️ *Как играть — по шагам*\n\n"
        "1️⃣ Нажми /start — появится меню с кнопками.\n"
        "2️⃣ Нажми кнопку игры.\n\n"
        "🔢 *Угадай число*\n"
        "• Загадай число 1–1000.\n"
        "• Бот спрашивает «больше ли X?».\n"
        "• Жми «Да» / «Нет» / «Равно».\n\n"
        "🔤 *Анаграммы*\n"
        "• Бот даёт перемешанные буквы.\n"
        "• Напиши слово в чат.\n"
        "• Застрял — жми «💡 Подсказка» (4 уровня).\n\n"
        "🚢 *Морской бой*\n"
        "• Поле 5×5, спрятано 5 кораблей.\n"
        "• Жми на клетки: 🎯 — попал, 💧 — мимо.\n"
        "• Найди все 5 — победа.\n\n"
        "📊 Статистика — в главном меню.",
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
        record_win(uid, "anagram")
        bot.send_message(
            message.chat.id,
            f"✅ Правильно! Слово: *{g['answer']}*",
            parse_mode="Markdown",
            reply_markup=again_keyboard("anagram")
        )
        del games[uid]
    else:
        bot.send_message(message.chat.id, "❌ Не то. Попробуй ещё раз или жми «💡 Подсказка».")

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
    if data == "menu_stats":
        bot.send_message(chat_id, stats_text(uid), parse_mode="Markdown")
        return
    if data in ("menu_guess", "again_guess"):
        start_guess(chat_id, uid)
        return
    if data in ("menu_anagram", "again_anagram"):
        start_anagram(chat_id, uid)
        return
    if data in ("menu_seabattle", "again_seabattle"):
        start_sea(chat_id, uid)
        return

    # Угадай число
    if data in ("yes", "no", "eq"):
        if uid not in games or games[uid]["type"] != "guess":
            return
        g = games[uid]
        mid = (g["lo"] + g["hi"]) // 2

        if data == "yes":
            g["lo"] = mid + 1
        elif data == "no":
            g["hi"] = mid - 1
        elif data == "eq":
            record_win(uid, "guess", g["step"])
            bot.edit_message_text(
                f"🎯 Твоё число: {mid}!",
                chat_id,
                call.message.message_id,
                reply_markup=again_keyboard("guess")
            )
            del games[uid]
            return

        g["step"] += 1

        if g["lo"] > g["hi"]:
            bot.edit_message_text(
                "🤔 Ответы противоречат друг другу.",
                chat_id,
                call.message.message_id,
                reply_markup=again_keyboard("guess")
            )
            del games[uid]
        elif g["lo"] == g["hi"]:
            record_win(uid, "guess", g["step"])
            bot.edit_message_text(
                f"🎯 Твоё число: {g['lo']}!",
                chat_id,
                call.message.message_id,
                reply_markup=again_keyboard("guess")
            )
            del games[uid]
        else:
            new_mid = (g["lo"] + g["hi"]) // 2
            bot.edit_message_text(
                f"Шаг {g['step']}: Число больше {new_mid}?",
                chat_id,
                call.message.message_id,
                reply_markup=guess_keyboard()
            )
        return

    # Анаграмма — подсказка / другое слово
    if data == "anagram_hint":
        hint = anagram_hint(uid)
        bot.send_message(chat_id, hint, parse_mode="Markdown")
        return
    if data == "anagram_skip":
        if uid in games and games[uid]["type"] == "anagram":
            start_anagram(chat_id, uid)
        return

    # Морской бой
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
            record_win(uid, "sea", g["moves"])
            bot.edit_message_text(
                f"🎉 Победа! Все 5 кораблей найдены за {g['moves']} ходов!\n\n" + sea_board_text(g),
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
