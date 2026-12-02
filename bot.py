import telebot
from telebot import types

TOKEN="9130858292:AAGLz5FyZHvakLJg0_V51msflCfUxYDgAns"
ADMIN_ID = None
bot = telebot.TeleBot(TOKEN)

user_state = {}
user_balances = {}
@bot.message_handler(commands=['start', 'play'])
def start_game(message):
    bal = user_balances.get(message.chat.id, 0)
    markup = types.InlineKeyboardMarkup()
    web_app = types.WebAppInfo(f"https://hgludo.netlify.app?bal={bal}")
    markup.add(types.InlineKeyboardButton("🎮 Play Ludo", web_app=web_app))
    bot.send_message(message.chat.id, "🎲 እንኳን ወደ HG Ludo በደህና መጡ!", reply_markup=markup)

@bot.message_handler(commands=['admin'])
def set_admin(message):
    global ADMIN_ID
    ADMIN_ID = message.chat.id
    bot.reply_to(message, "✅ አድሚን ሆነህ ተመዝግበሃል!")

@bot.message_handler(commands=['balance'])
def check_balance(message):
    bal = user_balances.get(message.chat.id, 0)
    bot.reply_to(message, f"💰 ያለዎት ቀሪ ሂሳብ: **{bal} ብር**", parse_mode="Markdown")

@bot.message_handler(commands=['deposit'])
def deposit_command(message):
    user_state.pop(message.chat.id, None)
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("Telebirr", callback_data="method_telebirr"))
    bot.send_message(message.chat.id, "💳 የማስገቢያ መንገድ ይምረጡ", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "method_telebirr")
def show_amounts(call):
    user_state[call.message.chat.id] = "waiting_amount"
    amounts = [
        "50 ብር", "100 ብር", "200 ብር",
        "500 ብር", "800 ብር", "1000 ብር",
        "2000 ብር", "3000 ብር", "4000 ብር",
        "5000 ብር", "6000 ብር", "7000 ብር",
        "8000 ብር", "9000 ብር", "10000 ብር"
    ]
    markup = types.InlineKeyboardMarkup(row_width=3)
    buttons = [types.InlineKeyboardButton(amt, callback_data=f"amt_{amt.split()[0]}") for amt in amounts]
    markup.add(*buttons)
    bot.edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text="💵 ማስገባት የፈለጉትን ብር ይምረጡ ወይም ከስር ይጻፉልን",
        reply_markup=markup
    )

def send_payment_info(chat_id, amount_num, message_id=None):
    user_state[chat_id] = f"waiting_receipt:{amount_num}"
    text = (
        f"💰 የሚያስገቡት መጠን: **{amount_num} ብር**\n\n"
        f"📱 **የቴሌብር ቁጥር:** `0920824248`\n"
        f"👤 **ስም:** Surafel\n\n"
        f"📌 ብሩን ካስገቡ በኋላ የደረሰኝ ፎቶ ወይም የቴሌብር SMS ጽሑፉን እዚሁ ይላኩልን።"
    )
    if message_id:
        bot.edit_message_text(chat_id=chat_id, message_id=message_id, text=text, parse_mode="Markdown")
    else:
        bot.send_message(chat_id, text, parse_mode="Markdown")

@bot.callback_query_handler(func=lambda call: call.data.startswith("amt_"))
def amount_selected(call):
    amt = call.data.replace("amt_", "")
    send_payment_info(call.message.chat.id, amt, call.message.message_id)

@bot.callback_query_handler(func=lambda call: call.data.startswith(("app_", "rej_")))
def admin_decision(call):
    action, uid, amt = call.data.split("_")
    uid, amt = int(uid), int(amt)
    if action == "app":
        user_balances[uid] = user_balances.get(uid, 0) + amt
        bot.edit_message_text(f"✅ {amt} ብር ተፈቅዷል (ID: {uid})።", call.message.chat.id, call.message.message_id)
        bot.send_message(uid, f"🎉 **{amt} ብር** በተሳካ ሁኔታ ወደ ሂሳብዎ ገብቷል!\n💰 አዲስ ቀሪ ሂሳብ: **{user_balances[uid]} ብር**", parse_mode="Markdown")
    else:
        bot.edit_message_text(f"❌ {amt} ብር ውድቅ ተደርጓል (ID: {uid})።", call.message.chat.id, call.message.message_id)
        bot.send_message(uid, "❌ የላኩት የክፍያ ማረጋገጫ ትክክል ስላልሆነ ውድቅ ተደርጓል። እባክዎ ደግመው ያረጋግጡ።")

@bot.message_handler(content_types=['text', 'photo'])
def handle_user_input(message):
    state = user_state.get(message.chat.id, "")
    if state == "waiting_amount" and message.text and message.text.strip().isdigit():
        send_payment_info(message.chat.id, message.text.strip())
    elif state.startswith("waiting_receipt:"):
        amt = state.split(":")[1]
        user_state.pop(message.chat.id, None)
        bot.reply_to(message, "✅ ደረሰኝዎ ደርሶናል! በጥቂት ሰከንዶች ውስጥ ተረጋግጦ ሂሳብዎ ላይ ይገባል።")
        if ADMIN_ID:
            markup = types.InlineKeyboardMarkup()
            markup.add(
                types.InlineKeyboardButton("✅ Approve", callback_data=f"app_{message.chat.id}_{amt}"),
                types.InlineKeyboardButton("❌ Reject", callback_data=f"rej_{message.chat.id}_{amt}")
            )
            bot.forward_message(ADMIN_ID, message.chat.id, message.message_id)
            bot.send_message(ADMIN_ID, f"🔔 አዲስ ክፍያ: **{amt} ብር**\n👤 ተጫዋች: {message.from_user.first_name}", reply_markup=markup, parse_mode="Markdown")


bot.infinity_polling()
