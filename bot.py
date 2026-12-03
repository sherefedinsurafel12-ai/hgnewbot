import telebot
from telebot import types

TOKEN = "9130858292:AAGLz5FyZHvakLJg0_V51msflCfUxYDgAns"
ADMIN_ID = None

bot = telebot.TeleBot(TOKEN)

user_state = {}
user_balances = {}
registered_users = {}  # {chat_id: phone_number}


def send_main_menu(chat_id):
  bal = user_balances.get(chat_id, 0)
  markup = types.InlineKeyboardMarkup()
  web_app = types.WebAppInfo(f"https://hgludo.netlify.app?bal={bal}")
  markup.add(types.InlineKeyboardButton("🎮 Play Ludo", web_app=web_app))
  bot.send_message(
      chat_id, "🎲 እንኳን ወደ HG Ludo በደህና መጡ!", reply_markup=markup
  )


@bot.message_handler(commands=["start", "play"])
def start_game(message):
  chat_id = message.chat.id
  if chat_id not in registered_users:
    user_state[chat_id] = "waiting_phone"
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
    func=lambda message: user_state.get(message.chat.id) == "waiting_phone"
)
def register_phone(message):
  chat_id = message.chat.id
  phone = message.text.strip()
  if phone.isdigit() and len(phone) in (9, 10, 12, 13):
    registered_users[chat_id] = phone
    user_state.pop(chat_id, None)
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
  global ADMIN_ID
  ADMIN_ID = message.chat.id
  bot.reply_to(message, "✅ አድሚን ሆነህ ተመዝግበሃል!")


@bot.message_handler(commands=["balance"])
def check_balance(message):
  bal = user_balances.get(message.chat.id, 0)
  bot.reply_to(
      message, f"💰 ያለዎት ቀሪ ሂሳብ፡ **{bal} ብር**", parse_mode="Markdown"
  )


@bot.message_handler(commands=["deposit"])
def deposit_command(message):
  chat_id = message.chat.id
  user_state.pop(chat_id, None)
  saved_phone = registered_users.get(chat_id, "አልተመዘገበም")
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
  user_state[call.message.chat.id] = "waiting_amount"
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
      types.InlineKeyboardButton(
          amt, callback_data=f"amt_{amt.split()[0]}"
      )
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
  user_state[chat_id] = f"waiting_receipt:{amount_num}"
  saved_phone = registered_users.get(chat_id, "አልተመዘገበም")
  text = (
      f"📥 የሚያስገቡት መጠን፡ **{amount_num} ብር**\n"
      f"📱 የተመዘገበ ቁጥርዎ፡ `{saved_phone}`\n\n"
      f"📱 **ቴሌብር ቁጥር፡** `0920824248`\n"
      f"👤 **ስም፡** Surafel\n\n"
      f"🧾 ብሩን ካስገቡ በኋላ የክፍያ SMS ወይም ደረሰኝ ይላኩ።"
  )
  if message_id:
    bot.edit_message_text(
        chat_id=chat_id, message_id=message_id, text=text, parse_mode="Markdown"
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
    user_balances[uid] = user_balances.get(uid, 0) + amt
    bot.edit_message_text(
        f"✅ {amt} ብር ተቀባይነት አግኝቷል (ID: {uid})",
        call.message.chat.id,
        call.message.message_id,
    )
    bot.send_message(
        uid,
        f"🎉 የላኩት **{amt} ብር** ተረጋግጦ ወደ ሂሳብዎ ገብቷል! አሁን ያለዎት ቀሪ ሂሳብ፡"
        f" **{user_balances[uid]} ብር**",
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
    func=lambda message: str(
        user_state.get(message.chat.id, "")
    ).startswith("waiting_receipt:")
)
def receive_receipt(message):
  chat_id = message.chat.id
  amt = int(user_state[chat_id].split(":")[1])
  saved_phone = registered_users.get(chat_id, "አልተመዘገበም")
  user_state.pop(chat_id, None)
  if ADMIN_ID:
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
        ADMIN_ID,
        f"📥 አዲስ የክፍያ ጥያቄ\n👤 User ID: `{chat_id}`\n📱 ቁጥር: `{saved_phone}`\n💰"
        f" መጠን: **{amt} ብር**",
        parse_mode="Markdown",
        reply_markup=markup,
    )
  bot.send_message(
      chat_id, "⏳ ማስረጃዎ ደርሶናል፣ በአድሚን ሲረጋገጥ ሂሳብዎ ይሞላል።"
  )

import os, threading
from http.server import HTTPServer, BaseHTTPRequestHandler

class _RenderHealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")
    def log_message(self, format, *args):
        pass

threading.Thread(
    target=lambda: HTTPServer(("0.0.0.0", int(os.environ.get("PORT", 10000))), _RenderHealthHandler).serve_forever(),
    daemon=True,
).start()

print("Bot is running...")
bot.infinity_polling(skip_pending=True)
