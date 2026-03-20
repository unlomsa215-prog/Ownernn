import telebot
import sqlite3
import time
import datetime
import random
import string
import threading
from telebot import types

# ---------------------------- CONFIGURATION -----------------------------
TOKEN = "7988463720:AAEZZtjMZG3BoobzV7TKi0Slx5_gxtI9U"
ADMIN_PASSWORD = "1388019284"
OWNER_USERNAME = "nikitos_kyn"
WITHDRAW_CONTACT = "kyniks"

bot = telebot.TeleBot(TOKEN)
bot_info = bot.get_me()
BOT_USERNAME = bot_info.username

# ---------------------------- DATABASE SETUP ----------------------------
def init_db():
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    # Users table
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (user_id INTEGER PRIMARY KEY,
                  username TEXT,
                  first_name TEXT,
                  coins INTEGER DEFAULT 0,
                  last_bonus_time INTEGER DEFAULT 0,
                  last_daily_time INTEGER DEFAULT 0)''')
    # Complaints table
    c.execute('''CREATE TABLE IF NOT EXISTS complaints
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER,
                  player_name TEXT,
                  reason TEXT,
                  status TEXT DEFAULT 'pending',
                  created_at INTEGER)''')
    # Deputy applications table
    c.execute('''CREATE TABLE IF NOT EXISTS deputy_apps
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER,
                  reason TEXT,
                  status TEXT DEFAULT 'pending',
                  created_at INTEGER)''')
    # Promo codes table
    c.execute('''CREATE TABLE IF NOT EXISTS promo_codes
                 (code TEXT PRIMARY KEY,
                  amount INTEGER,
                  created_by INTEGER,
                  used_by INTEGER DEFAULT NULL)''')
    conn.commit()
    conn.close()

init_db()

# ---------------------------- DATABASE FUNCTIONS ------------------------
def get_user(user_id, username=None, first_name=None):
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    user = c.fetchone()
    if user is None:
        # New user: give 1,000,000 coins
        c.execute("INSERT INTO users (user_id, username, first_name, coins) VALUES (?, ?, ?, ?)",
                  (user_id, username, first_name, 1000000))
        conn.commit()
        conn.close()
        return {'user_id': user_id, 'username': username, 'first_name': first_name, 'coins': 1000000,
                'last_bonus_time': 0, 'last_daily_time': 0}
    else:
        conn.close()
        return {'user_id': user[0], 'username': user[1], 'first_name': user[2], 'coins': user[3],
                'last_bonus_time': user[4], 'last_daily_time': user[5]}

def update_coins(user_id, delta):
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute("UPDATE users SET coins = coins + ? WHERE user_id = ?", (delta, user_id))
    conn.commit()
    conn.close()

def set_coins(user_id, amount):
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute("UPDATE users SET coins = ? WHERE user_id = ?", (amount, user_id))
    conn.commit()
    conn.close()

def add_complaint(user_id, player_name, reason):
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute("INSERT INTO complaints (user_id, player_name, reason, created_at) VALUES (?, ?, ?, ?)",
              (user_id, player_name, reason, int(time.time())))
    conn.commit()
    conn.close()

def get_pending_complaints():
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute("SELECT id, user_id, player_name, reason, created_at FROM complaints WHERE status = 'pending'")
    rows = c.fetchall()
    conn.close()
    return rows

def approve_complaint(complaint_id):
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute("UPDATE complaints SET status = 'approved' WHERE id = ?", (complaint_id,))
    conn.commit()
    conn.close()

def reject_complaint(complaint_id):
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute("UPDATE complaints SET status = 'rejected' WHERE id = ?", (complaint_id,))
    conn.commit()
    conn.close()

def add_deputy_app(user_id, reason):
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute("INSERT INTO deputy_apps (user_id, reason, created_at) VALUES (?, ?, ?)",
              (user_id, reason, int(time.time())))
    conn.commit()
    conn.close()

def get_pending_deputy_apps():
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute("SELECT id, user_id, reason, created_at FROM deputy_apps WHERE status = 'pending'")
    rows = c.fetchall()
    conn.close()
    return rows

def approve_deputy_app(app_id):
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute("UPDATE deputy_apps SET status = 'approved' WHERE id = ?", (app_id,))
    conn.commit()
    conn.close()

def reject_deputy_app(app_id):
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute("UPDATE deputy_apps SET status = 'rejected' WHERE id = ?", (app_id,))
    conn.commit()
    conn.close()

def create_promo_code(code, amount, admin_id):
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    try:
        c.execute("INSERT INTO promo_codes (code, amount, created_by) VALUES (?, ?, ?)",
                  (code, amount, admin_id))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def redeem_promo_code(code, user_id):
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute("SELECT amount, used_by FROM promo_codes WHERE code = ?", (code,))
    row = c.fetchone()
    if row and row[1] is None:
        amount = row[0]
        c.execute("UPDATE promo_codes SET used_by = ? WHERE code = ?", (user_id, code))
        update_coins(user_id, amount)
        conn.commit()
        conn.close()
        return amount
    conn.close()
    return None

def get_bonus(user_id):
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute("SELECT last_bonus_time FROM users WHERE user_id = ?", (user_id,))
    last = c.fetchone()[0]
    now = int(time.time())
    if now - last >= 86400:  # 24 hours
        c.execute("UPDATE users SET coins = coins + 2500000, last_bonus_time = ? WHERE user_id = ?",
                  (now, user_id))
        conn.commit()
        conn.close()
        return True
    else:
        remaining = 86400 - (now - last)
        hours = remaining // 3600
        minutes = (remaining % 3600) // 60
        conn.close()
        return False, f"{hours} ч {minutes} мин"

def get_daily(user_id):
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute("SELECT last_daily_time FROM users WHERE user_id = ?", (user_id,))
    last = c.fetchone()[0]
    now = int(time.time())
    if now - last >= 86400:
        c.execute("UPDATE users SET coins = coins + 100000, last_daily_time = ? WHERE user_id = ?",
                  (now, user_id))
        conn.commit()
        conn.close()
        return True
    else:
        remaining = 86400 - (now - last)
        hours = remaining // 3600
        minutes = (remaining % 3600) // 60
        conn.close()
        return False, f"{hours} ч {minutes} мин"

def get_leaderboard(limit=10):
    conn = sqlite3.connect('bot_data.db')
    c = conn.cursor()
    c.execute("SELECT user_id, username, first_name, coins FROM users ORDER BY coins DESC LIMIT ?", (limit,))
    rows = c.fetchall()
    conn.close()
    return rows

# ---------------------------- ADMIN SESSION -----------------------------
admin_sessions = {}  # user_id: bool (authenticated)

# ---------------------------- KEYBOARDS ---------------------------------
def main_menu():
    markup = types.InlineKeyboardMarkup(row_width=2)
    btn1 = types.InlineKeyboardButton("💰 Баланс", callback_data="balance")
    btn2 = types.InlineKeyboardButton("📝 Пожаловаться", callback_data="complain")
    btn3 = types.InlineKeyboardButton("👔 Заявка на зам.владельца", callback_data="deputy")
    btn4 = types.InlineKeyboardButton("🎁 Бонус", callback_data="bonus")
    btn5 = types.InlineKeyboardButton("🎫 Ежедневная награда", callback_data="daily")
    btn6 = types.InlineKeyboardButton("💸 Вывод", callback_data="withdraw")
    btn7 = types.InlineKeyboardButton("🏆 Топ игроков", callback_data="leaderboard")
    markup.add(btn1, btn2, btn3, btn4, btn5, btn6, btn7)
    return markup

def admin_menu():
    markup = types.InlineKeyboardMarkup(row_width=2)
    btn1 = types.InlineKeyboardButton("📋 Жалобы (ожидают)", callback_data="admin_complaints")
    btn2 = types.InlineKeyboardButton("👔 Заявки на зам.владельца", callback_data="admin_deputies")
    btn3 = types.InlineKeyboardButton("💰 Выдать валюту", callback_data="admin_issue")
    btn4 = types.InlineKeyboardButton("🎫 Создать промокод", callback_data="admin_create_promo")
    btn5 = types.InlineKeyboardButton("👥 Просмотр пользователей", callback_data="admin_users")
    btn6 = types.InlineKeyboardButton("🔙 Выйти", callback_data="admin_exit")
    markup.add(btn1, btn2, btn3, btn4, btn5, btn6)
    return markup

# ---------------------------- BOT HANDLERS ------------------------------
@bot.message_handler(commands=['start'])
def start(message):
    user = get_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
    bot.send_message(message.chat.id,
                     f"🌟 *Добро пожаловать в BORZOV Squad Bot!* 🌟\n\n"
                     f"Ваш баланс: {user['coins']} coins\n"
                     f"Используйте меню для навигации.",
                     parse_mode="Markdown", reply_markup=main_menu())

@bot.message_handler(commands=['help'])
def help_command(message):
    bot.send_message(message.chat.id,
                     "📌 *Команды:*\n"
                     "/start - Главное меню\n"
                     "/balance - Проверить баланс\n"
                     "/bonus - Получить бонус (раз в 24ч)\n"
                     "/daily - Ежедневная награда\n"
                     "/leaderboard - Топ игроков\n"
                     "/redeem [код] - Активировать промокод\n"
                     "/admin - Вход в админ-панель (требуется пароль)",
                     parse_mode="Markdown")

@bot.message_handler(commands=['balance'])
def balance(message):
    user = get_user(message.from_user.id)
    bot.send_message(message.chat.id, f"💰 Ваш баланс: *{user['coins']}* coins", parse_mode="Markdown")

@bot.message_handler(commands=['bonus'])
def bonus_command(message):
    user = get_user(message.from_user.id)
    result = get_bonus(message.from_user.id)
    if result is True:
        bot.send_message(message.chat.id, "🎉 Поздравляем! Вы получили бонус *2,500,000 coins*!",
                         parse_mode="Markdown")
    else:
        msg, remaining = result
        bot.send_message(message.chat.id, f"⏳ Бонус можно получить через {remaining}.")

@bot.message_handler(commands=['daily'])
def daily_command(message):
    user = get_user(message.from_user.id)
    result = get_daily(message.from_user.id)
    if result is True:
        bot.send_message(message.chat.id, "🎁 Ежедневная награда получена! +100,000 coins.")
    else:
        msg, remaining = result
        bot.send_message(message.chat.id, f"⏳ Следующая награда через {remaining}.")

@bot.message_handler(commands=['leaderboard'])
def leaderboard_command(message):
    top = get_leaderboard()
    text = "🏆 *Топ игроков по коинам:*\n\n"
    for i, (uid, uname, fname, coins) in enumerate(top, 1):
        name = uname or fname or str(uid)
        text += f"{i}. @{name} — {coins} coins\n"
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

@bot.message_handler(commands=['redeem'])
def redeem(message):
    args = message.text.split()
    if len(args) != 2:
        bot.reply_to(message, "❌ Использование: /redeem КОД")
        return
    code = args[1].strip()
    amount = redeem_promo_code(code, message.from_user.id)
    if amount:
        bot.reply_to(message, f"✅ Промокод активирован! Вы получили {amount} coins.")
    else:
        bot.reply_to(message, "❌ Неверный или уже использованный промокод.")

# Admin entry
@bot.message_handler(commands=['admin'])
def admin_entry(message):
    bot.send_message(message.chat.id, "🔐 Введите пароль для доступа к админ-панели:")
    bot.register_next_step_handler(message, check_admin_password)

def check_admin_password(message):
    if message.text == ADMIN_PASSWORD:
        admin_sessions[message.from_user.id] = True
        bot.send_message(message.chat.id, "✅ Доступ разрешён.", reply_markup=admin_menu())
    else:
        bot.send_message(message.chat.id, "❌ Неверный пароль. Доступ запрещён.")

# Callback handlers
@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    user_id = call.from_user.id
    data = call.data

    # Main menu actions
    if data == "balance":
        user = get_user(user_id)
        bot.answer_callback_query(call.id)
        bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
                              text=f"💰 Ваш баланс: {user['coins']} coins", reply_markup=main_menu())
    elif data == "complain":
        bot.answer_callback_query(call.id)
        msg = bot.send_message(call.message.chat.id, "📝 Введите *никнейм игрока* из семьи BORZOV Squad, на которого хотите пожаловаться:", parse_mode="Markdown")
        bot.register_next_step_handler(msg, process_complain_name, call.message)
    elif data == "deputy":
        bot.answer_callback_query(call.id)
        msg = bot.send_message(call.message.chat.id, "👔 Напишите *причину* подачи заявки на пост заместителя владельца:", parse_mode="Markdown")
        bot.register_next_step_handler(msg, process_deputy_reason, call.message)
    elif data == "bonus":
        user = get_user(user_id)
        result = get_bonus(user_id)
        if result is True:
            bot.answer_callback_query(call.id, "🎉 Бонус получен! +2,500,000 coins", show_alert=True)
            bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
                                  text="🎉 Бонус начислен! Используйте меню.", reply_markup=main_menu())
        else:
            msg, remaining = result
            bot.answer_callback_query(call.id, f"⏳ Бонус через {remaining}", show_alert=True)
    elif data == "daily":
        user = get_user(user_id)
        result = get_daily(user_id)
        if result is True:
            bot.answer_callback_query(call.id, "🎁 Ежедневная награда получена! +100,000 coins", show_alert=True)
            bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
                                  text="🎁 Награда начислена! Используйте меню.", reply_markup=main_menu())
        else:
            msg, remaining = result
            bot.answer_callback_query(call.id, f"⏳ Следующая награда через {remaining}", show_alert=True)
    elif data == "withdraw":
        bot.answer_callback_query(call.id)
        bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
                              text=f"💸 Чтобы вывести средства, напишите в личные сообщения @{WITHDRAW_CONTACT}.\n"
                                   f"Укажите ваш ник и сумму. Вывод производится ежедневно.",
                              reply_markup=main_menu())
    elif data == "leaderboard":
        top = get_leaderboard()
        text = "🏆 *Топ игроков по коинам:*\n\n"
        for i, (uid, uname, fname, coins) in enumerate(top, 1):
            name = uname or fname or str(uid)
            text += f"{i}. @{name} — {coins} coins\n"
        bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
                              text=text, parse_mode="Markdown", reply_markup=main_menu())

    # Admin panel actions
    elif data.startswith("admin_"):
        if user_id not in admin_sessions:
            bot.answer_callback_query(call.id, "❌ Вы не авторизованы в админ-панели. Используйте /admin", show_alert=True)
            return

        if data == "admin_complaints":
            complaints = get_pending_complaints()
            if not complaints:
                bot.answer_callback_query(call.id, "Нет ожидающих жалоб.")
                return
            for comp in complaints:
                comp_id, uid, pname, reason, _ = comp
                text = f"Жалоба #{comp_id}\nОт: @{get_user(uid)['username'] or str(uid)}\nИгрок: {pname}\nПричина: {reason}"
                markup = types.InlineKeyboardMarkup()
                markup.add(types.InlineKeyboardButton("✅ Одобрить", callback_data=f"approve_complaint_{comp_id}"),
                           types.InlineKeyboardButton("❌ Отклонить", callback_data=f"reject_complaint_{comp_id}"))
                bot.send_message(call.message.chat.id, text, reply_markup=markup)
            bot.answer_callback_query(call.id)

        elif data == "admin_deputies":
            apps = get_pending_deputy_apps()
            if not apps:
                bot.answer_callback_query(call.id, "Нет ожидающих заявок.")
                return
            for app in apps:
                app_id, uid, reason, _ = app
                text = f"Заявка на зам.владельца #{app_id}\nОт: @{get_user(uid)['username'] or str(uid)}\nПричина: {reason}"
                markup = types.InlineKeyboardMarkup()
                markup.add(types.InlineKeyboardButton("✅ Одобрить", callback_data=f"approve_deputy_{app_id}"),
                           types.InlineKeyboardButton("❌ Отклонить", callback_data=f"reject_deputy_{app_id}"))
                bot.send_message(call.message.chat.id, text, reply_markup=markup)
            bot.answer_callback_query(call.id)

        elif data == "admin_issue":
            msg = bot.send_message(call.message.chat.id, "Введите *user_id* или *username* игрока и сумму через пробел.\nПример: `123456789 50000`", parse_mode="Markdown")
            bot.register_next_step_handler(msg, process_issue_currency)
            bot.answer_callback_query(call.id)

        elif data == "admin_create_promo":
            msg = bot.send_message(call.message.chat.id, "Введите *код промокода* и *сумму* через пробел.\nПример: `SUMMER1000 10000`", parse_mode="Markdown")
            bot.register_next_step_handler(msg, process_create_promo, user_id)
            bot.answer_callback_query(call.id)

        elif data == "admin_users":
            conn = sqlite3.connect('bot_data.db')
            c = conn.cursor()
            c.execute("SELECT user_id, username, first_name, coins FROM users ORDER BY coins DESC LIMIT 20")
            users = c.fetchall()
            conn.close()
            text = "👥 *Последние 20 пользователей:*\n\n"
            for uid, uname, fname, coins in users:
                name = uname or fname or str(uid)
                text += f"ID: {uid} | {name} — {coins} coins\n"
            bot.send_message(call.message.chat.id, text, parse_mode="Markdown")
            bot.answer_callback_query(call.id)

        elif data == "admin_exit":
            if user_id in admin_sessions:
                del admin_sessions[user_id]
            bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id,
                                  text="Вы вышли из админ-панели.", reply_markup=main_menu())
            bot.answer_callback_query(call.id)

    # Approval/rejection callbacks
    elif data.startswith("approve_complaint_"):
        comp_id = int(data.split("_")[2])
        approve_complaint(comp_id)
        bot.answer_callback_query(call.id, "Жалоба одобрена.")
        bot.edit_message_reply_markup(chat_id=call.message.chat.id, message_id=call.message.message_id, reply_markup=None)
    elif data.startswith("reject_complaint_"):
        comp_id = int(data.split("_")[2])
        reject_complaint(comp_id)
        bot.answer_callback_query(call.id, "Жалоба отклонена.")
        bot.edit_message_reply_markup(chat_id=call.message.chat.id, message_id=call.message.message_id, reply_markup=None)
    elif data.startswith("approve_deputy_"):
        app_id = int(data.split("_")[2])
        approve_deputy_app(app_id)
        bot.answer_callback_query(call.id, "Заявка одобрена.")
        bot.edit_message_reply_markup(chat_id=call.message.chat.id, message_id=call.message.message_id, reply_markup=None)
    elif data.startswith("reject_deputy_"):
        app_id = int(data.split("_")[2])
        reject_deputy_app(app_id)
        bot.answer_callback_query(call.id, "Заявка отклонена.")
        bot.edit_message_reply_markup(chat_id=call.message.chat.id, message_id=call.message.message_id, reply_markup=None)

# Step handlers for forms
def process_complain_name(message, original_msg):
    player_name = message.text
    msg2 = bot.send_message(message.chat.id, "📝 Напишите *причину* жалобы:", parse_mode="Markdown")
    bot.register_next_step_handler(msg2, process_complain_reason, player_name, original_msg)

def process_complain_reason(message, player_name, original_msg):
    reason = message.text
    add_complaint(message.from_user.id, player_name, reason)
    bot.send_message(message.chat.id, "✅ Жалоба отправлена на рассмотрение администрации.")
    bot.edit_message_text(chat_id=original_msg.chat.id, message_id=original_msg.message_id,
                          text="📝 Жалоба отправлена", reply_markup=main_menu())

def process_deputy_reason(message, original_msg):
    reason = message.text
    add_deputy_app(message.from_user.id, reason)
    bot.send_message(message.chat.id, "✅ Заявка на пост заместителя отправлена.")
    bot.edit_message_text(chat_id=original_msg.chat.id, message_id=original_msg.message_id,
                          text="👔 Заявка отправлена", reply_markup=main_menu())

def process_issue_currency(message):
    try:
        parts = message.text.split()
        if len(parts) != 2:
            raise ValueError
        target = parts[0]
        amount = int(parts[1])
        # Try as user_id first
        if target.isdigit():
            user_id = int(target)
            user = get_user(user_id)
            if user:
                update_coins(user_id, amount)
                bot.send_message(message.chat.id, f"✅ Пользователю {user_id} начислено {amount} coins.")
            else:
                bot.send_message(message.chat.id, "❌ Пользователь не найден.")
        else:
            # assume username without @
            target = target.lstrip('@')
            conn = sqlite3.connect('bot_data.db')
            c = conn.cursor()
            c.execute("SELECT user_id FROM users WHERE username = ?", (target,))
            row = c.fetchone()
            conn.close()
            if row:
                user_id = row[0]
                update_coins(user_id, amount)
                bot.send_message(message.chat.id, f"✅ Пользователю @{target} начислено {amount} coins.")
            else:
                bot.send_message(message.chat.id, "❌ Пользователь не найден.")
    except:
        bot.send_message(message.chat.id, "❌ Неверный формат. Используйте: user_id сумма  или @username сумма")

def process_create_promo(message, admin_id):
    try:
        parts = message.text.split()
        if len(parts) != 2:
            raise ValueError
        code = parts[0].upper()
        amount = int(parts[1])
        if create_promo_code(code, amount, admin_id):
            bot.send_message(message.chat.id, f"✅ Промокод `{code}` на {amount} coins создан.", parse_mode="Markdown")
        else:
            bot.send_message(message.chat.id, "❌ Такой код уже существует.")
    except:
        bot.send_message(message.chat.id, "❌ Неверный формат. Пример: SUMMER1000 10000")

# ---------------------------- RUN BOT -----------------------------------
if __name__ == "__main__":
    print("Bot started...")
    bot.infinity_polling()