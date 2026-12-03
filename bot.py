import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import psycopg2
import telebot
from telebot import types

TOKEN = (
    os.environ.get("BOT_TOKEN")
    or "9130858292:AAGLz5FyZHvakLJg0_V51msflCfUxYDgAns"
)
DATABASE_URL = os.environ.get("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL environment variable is not set!")

bot = telebot.TeleBot(TOKEN)

_memory_state = {}


def get_conn():
    return psycopg2.connect(DATABASE_URL, sslmode="require")


def init_db():
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    chat_id BIGINT PRIMARY KEY,
                    phone TEXT,
                    balance BIGINT NOT NULL DEFAULT 0
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS user_states (
                    chat_id BIGINT PRIMARY KEY,
                    state TEXT
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS bot_config (
                    key TEXT PRIMARY KEY,
                    value TEXT
                );
            """)
        conn.commit()


def get_admin_id():
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT value FROM bot_config WHERE key = 'admin_id'"
                )
                row = cur.fetchone()
                return int(row[0]) if row and row[0] else None
    except Exception as e:
        print("DB get_admin_id error:", e)
        return None


def set_admin_id(chat_id):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO bot_config (key, value)
                VALUES ('admin_id', %s)
                ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value;
            """,
                (str(chat_id),),
            )
        conn.commit()


def ensure_user(chat_id):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO users (chat_id, balance)
                VALUES (%s, 0)
                ON CONFLICT (chat_id) DO NOTHING;
            """,
                (chat_id,),
            )
        conn.commit()


def get_user_phone(chat_id):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT phone FROM users WHERE chat_id = %s", (chat_id,)
                )
                row = cur.fetchone()
                return row[0] if row else None
    except Exception as e:
        print("DB get_user_phone error:", e)
        return None


def set_user_phone(chat_id, phone):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO users (chat_id, phone, balance)
                VALUES (%s, %s, 0)
                ON CONFLICT (chat_id) DO UPDATE SET phone = EXCLUDED.phone;
            """,
                (chat_id, phone),
            )
        conn.commit()


def get_user_balance(chat_id):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT balance FROM users WHERE chat_id = %s", (chat_id,)
                )
                row = cur.fetchone()
                return int(row[0]) if row else 0
    except Exception as e:
        print("DB get_user_balance error:", e)
        return 0


def add_user_balance(chat_id, amount):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO users (chat_id, balance)
                VALUES (%s, %s)
                ON CONFLICT (chat_id) DO UPDATE SET balance = users.balance + EXCLUDED.balance
                RETURNING balance;
            """,
                (chat_id, int(amount)),
            )
            new_bal = cur.fetchone()[0]
        conn.commit()
        return int(new_bal)


def get_state(chat_id):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT state FROM user_states WHERE chat_id = %s",
                    (chat_id,),
                )
                row = cur.fetchone()
                return row[0] if row else None
    except Exception as e:
        print("DB get_state error:", e)
        return _memory_state.get(chat_id)


def set_state(chat_id, state):
    _memory_state[chat_id] = state
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                if state is None:
                    cur.execute(
                        "DELETE FROM user_states WHERE chat_id = %s", (chat_id,)
                    )
                else:
                    cur.execute(
                        """
                        INSERT INTO user_states (chat_id, state)
                        VALUES (%s, %s)
                        ON CONFLICT (chat_id) DO UPDATE SET state = EXCLUDED.state;
                    """,
                        (chat_id, state),
                    )
            conn.commit()
    except Exception as e:
        print("DB set_state error:", e)


def send_main_menu(chat_id):
    ensure_user(chat_id)
    bal = get_user_balance(chat_id)
    markup = types.InlineKeyboardMarkup()
    web_app = types.WebAppInfo(f"https://hgludo.netlify.app?bal={bal}")
    markup.add(types.InlineKeyboardButton("🎮 Play Ludo", web_app=web_app))
    bot.send_message(
        chat_id, "🎲 እንኳን ወደ HG Ludo በደህና መጡ!", reply_markup=markup
    )


@bot.message_handler(commands=["start", "play"])
def start_game(message):
    chat_id = message.chat.id
    ensure_user(chat_id)
    phone = get_user_phone(chat_id)
    if not phone:
        set_state(chat_id, "waiting_phone")
        bot.send_message(
            chat_id,
            "📱💳 መጀመሪያ መመዝገብ አለብህ!\n\n"
            "እባክዎ **ቴሌብር (Telebirr)** ወይም **ንግድ ባንክ (CBE)** የሚጠቀሙበትን"
            " ስልክ ቁጥር ያስገቡ (format: `09XXXXXXXX`)።\n"
            "ይህ ቁጥር በኋላ ዲፖዚት (Deposit) እና ዊዝድሮ (Withdraw) ሲያደርጉ"
            " ይጠቅምዎታል።",
            parse_mode="Markdown",
        )
    else:
        send_main_menu(chat_id)


@bot.message_handler(
    func=lambda message: get_state(message.chat.id) == "waiting_phone"
)
def register_phone(message):
    chat_id = message.chat.id
    phone = (message.text or "").strip()
    if phone.isdigit() and len(phone) in (9, 10, 12, 13):
        set_user_phone(chat_id, phone)
        set_state(chat_id, None)
        bot.send_message(
            chat_id,
            f"✅ ምዝገባዎ ተሳክቷል!\n📱 የተመዘገበ የቴሌብር / ባንክ ቁጥር፡ `{phone}`",
            parse_mode="Markdown",
        )
        send_main_menu(chat_id)
    else:
        bot.send_message(
            chat_id,
            "❌ እባክዎ የቴሌብር ወይም ንግድ ባንክ የሚጠቀሙበትን ትክክለኛ ስልክ ቁጥር"
            " ያስገቡ (ለምሳሌ `0912345678`)፦",
            parse_mode="Markdown",
        )


@bot.message_handler(commands=["admin"])
def set_admin(message):
    set_admin_id(message.chat.id)
    bot.reply_to(message, "✅ አድሚን ሆነህ ተመዝግበሃል!")


@bot.message_handler(commands=["balance"])
def check_balance(message):
    ensure_user(message.chat.id)
    bal = get_user_balance(message.chat.id)
    bot.reply_to(
        message, f"💰 ያለዎት ቀሪ ሂሳብ፡ **{bal} ብር**", parse_mode="Markdown"
    )


@bot.message_handler(commands=["deposit"])
def deposit_command(message):
    chat_id = message.chat.id
    ensure_user(chat_id)
    set_state(chat_id, None)
    saved_phone = get_user_phone(chat_id) or "አልተመዘገበም"
    markup = types.InlineKeyboardMarkup()
    markup.add(
        types.InlineKeyboardButton("Telebirr", callback_data="method_telebirr")
    )
    bot.send_message(
        chat_id,
        f"📱 የርስዎ ቁጥር፡ `{saved_phone}`\n💳 የማስገቢያ መንገድ ይምረጡ፦",
        parse_mode="Markdown",
        reply_markup=markup,
    )


@bot.callback_query_handler(func=lambda call: call.data == "method_telebirr")
def show_amounts(call):
    set_state(call.message.chat.id, "waiting_amount")
    amounts = [
        "50 ብር",
        "100 ብር",
        "200 ብር",
        "500 ብር",
        "800 ብር",
        "1000 ብር",
        "2000 ብር",
        "3000 ብር",
        "4000 ብር",
        "5000 ብር",
        "6000 ብር",
        "7000 ብር",
        "8000 ብር",
        "9000 ብር",
        "10000 ብር",
    ]
    markup = types.InlineKeyboardMarkup(row_width=3)
    buttons = [
        types.InlineKeyboardButton(amt, callback_data=f"amt_{amt.split()[0]}")
        for amt in amounts
    ]
    markup.add(*buttons)
    bot.edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text="💵 ማስገባት የሚፈልጉትን የብር መጠን ይምረጡ፦",
        reply_markup=markup,
    )


def send_payment_info(chat_id, amount_num, message_id=None):
    set_state(chat_id, f"waiting_receipt:{amount_num}")
    saved_phone = get_user_phone(chat_id) or "አልተመዘገበም"
    text = (
        f"📥 የሚያስገቡት መጠን፡ **{amount_num} ብር**\n"
        f"📱 የተመዘገበ ቁጥርዎ፡ `{saved_phone}`\n\n"
        f"📱 **ቴሌብር ቁጥር፡** `0920824248`\n"
        f"👤 **ስም፡** Surafel\n\n"
        f"🧾 ብሩን ካስገቡ በኋላ የክፍያ SMS ወይም ደረሰኝ ይላኩ።"
    )
    if message_id:
        bot.edit_message_text(
            chat_id=chat_id,
            message_id=message_id,
            text=text,
            parse_mode="Markdown",
        )
    else:
        bot.send_message(chat_id, text, parse_mode="Markdown")


@bot.callback_query_handler(func=lambda call: call.data.startswith("amt_"))
def amount_selected(call):
    amt = call.data.replace("amt_", "")
    send_payment_info(call.message.chat.id, amt, call.message.message_id)


@bot.callback_query_handler(
    func=lambda call: call.data.startswith(("app_", "rej_"))
)
def admin_decision(call):
    action, uid, amt = call.data.split("_")
    uid, amt = int(uid), int(amt)
    if action == "app":
        new_bal = add_user_balance(uid, amt)
        bot.edit_message_text(
            f"✅ {amt} ብር ተቀባይነት አግኝቷል (ID: {uid})",
            call.message.chat.id,
            call.message.message_id,
        )
        bot.send_message(
            uid,
            f"🎉 የላኩት **{amt} ብር** ተረጋግጦ ወደ ሂሳብዎ ገብቷል! አሁን ያለዎት ቀሪ"
            f" ሂሳብ፡ **{new_bal} ብር**",
            parse_mode="Markdown",
        )
    else:
        bot.edit_message_text(
            f"❌ ውድቅ ተደርጓል (ID: {uid})",
            call.message.chat.id,
            call.message.message_id,
        )
        bot.send_message(uid, "❌ የላኩት የክፍያ ማስረጃ ውድቅ ተደርጓል።")


@bot.message_handler(
    func=lambda message: str(get_state(message.chat.id) or "").startswith(
        "waiting_receipt:"
    )
)
def receive_receipt(message):
    chat_id = message.chat.id
    current_state = get_state(chat_id) or ""
    amt = int(current_state.split(":")[1])
    saved_phone = get_user_phone(chat_id) or "አልተመዘገበም"
    set_state(chat_id, None)
    admin_id = get_admin_id()
    if admin_id:
        markup = types.InlineKeyboardMarkup()
        markup.add(
            types.InlineKeyboardButton(
                "✅ Approve", callback_data=f"app_{chat_id}_{amt}"
            ),
            types.InlineKeyboardButton(
                "❌ Reject", callback_data=f"rej_{chat_id}_{amt}"
            ),
        )
        bot.send_message(
            admin_id,
            f"📥 አዲስ የክፍያ ጥያቄ\n👤 User ID: `{chat_id}`\n📱 ቁጥር:"
            f" `{saved_phone}`\n💰 መጠን: **{amt} ብር**",
            parse_mode="Markdown",
            reply_markup=markup,
        )
    bot.send_message(
        chat_id, "⏳ ማስረጃዎ ደርሶናል፣ በአድሚን ሲረጋገጥ ሂሳብዎ ይሞላል።"
    )


class _RenderHealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")

    def log_message(self, format, *args):
        pass


init_db()
threading.Thread(
    target=lambda: HTTPServer(
        ("0.0.0.0", int(os.environ.get("PORT", 10000))), _RenderHealthHandler
    ).serve_forever(),
    daemon=True,
).start()
print("Bot is running with Supabase PostgreSQL...")
bot.infinity_polling(skip_pending=True)
