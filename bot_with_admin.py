# bot_with_admin.py
import logging
import json
import os
import asyncio
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, ContextTypes
from flask import Flask, render_template, request, jsonify

# Logger
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# Ma'lumotlar bazasi fayli
DATA_FILE = "data.json"

# Ma'lumotlarni yuklash
def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {
        "Toshkent viloyati": {
            "Oqqoʻrgʻon tumani": {
                "hokim": "Ismi Familiyasi (hokim)",
                "mahalla": "Mahalla raisi: X. Y.",
                "yoshlar": "Yoshlar yetakchisi: Z. Q."
            }
        }
    }

# Ma'lumotlarni saqlash
def save_data(data):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

# DATA ni har safar yangilash
def get_data():
    global DATA
    DATA = load_data()
    return DATA

# Global DATA o'zgaruvchisi
DATA = load_data()

# Flask admin panel
app = Flask(__name__)
app.secret_key = 'your-secret-key-here'

# Admin panel routes
@app.route('/admin')
def admin_dashboard():
    return render_template('admin_dashboard.html', data=DATA)

@app.route('/admin/add_viloyat', methods=['POST'])
def add_viloyat():
    viloyat_nomi = request.json.get('viloyat_nomi')
    if viloyat_nomi and viloyat_nomi not in DATA:
        DATA[viloyat_nomi] = {}
        save_data(DATA)
        return jsonify({'success': True})
    return jsonify({'success': False})

@app.route('/admin/add_tuman', methods=['POST'])
def add_tuman():
    viloyat_nomi = request.json.get('viloyat_nomi')
    tuman_nomi = request.json.get('tuman_nomi')
    if viloyat_nomi in DATA and tuman_nomi:
        DATA[viloyat_nomi][tuman_nomi] = {
            "hokim": "",
            "mahalla": "",
            "yoshlar": ""
        }
        save_data(DATA)
        return jsonify({'success': True})
    return jsonify({'success': False})

@app.route('/admin/update_info', methods=['POST'])
def update_info():
    viloyat_nomi = request.json.get('viloyat_nomi')
    tuman_nomi = request.json.get('tuman_nomi')
    field = request.json.get('field')
    value = request.json.get('value')
    
    if viloyat_nomi in DATA and tuman_nomi in DATA[viloyat_nomi]:
        DATA[viloyat_nomi][tuman_nomi][field] = value
        save_data(DATA)
        return jsonify({'success': True})
    return jsonify({'success': False})

@app.route('/admin/delete_viloyat', methods=['POST'])
def delete_viloyat():
    viloyat_nomi = request.json.get('viloyat_nomi')
    if viloyat_nomi in DATA:
        del DATA[viloyat_nomi]
        save_data(DATA)
        return jsonify({'success': True})
    return jsonify({'success': False})

@app.route('/admin/delete_tuman', methods=['POST'])
def delete_tuman():
    viloyat_nomi = request.json.get('viloyat_nomi')
    tuman_nomi = request.json.get('tuman_nomi')
    if viloyat_nomi in DATA and tuman_nomi in DATA[viloyat_nomi]:
        del DATA[viloyat_nomi][tuman_nomi]
        save_data(DATA)
        return jsonify({'success': True})
    return jsonify({'success': False})

# Telegram bot qismi
def get_viloyatlar():
    data = get_data()  # har safar fayldan o'qiladi
    return list(data.keys())

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = f"Assalomu alaykum, {user.first_name}!\n\nViloyatingizni tanlang:"
    keyboard = []
    for v in get_viloyatlar():
        keyboard.append([InlineKeyboardButton(v, callback_data=f"VIL|{v}")])
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(text, reply_markup=reply_markup)

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    DATA = get_data()  # har safar tugma bosilganda fayldan o'qiladi
    query = update.callback_query
    await query.answer()
    data = query.data
    parts = data.split("|")

    if parts[0] == "VIL":
        viloyat = parts[1]
        tumans = list(DATA.get(viloyat, {}).keys())
        if not tumans:
            await query.edit_message_text(f"{viloyat} uchun tumanlar mavjud emas.")
            return
        keyboard = []
        for t in tumans:
            keyboard.append([InlineKeyboardButton(t, callback_data=f"TUM|{viloyat}|{t}")])
        keyboard.append([InlineKeyboardButton("🔙 Ortga", callback_data="BACK|VIL")])
        await query.edit_message_text(
            text=f"Viloyat: *{viloyat}*\n\nTumanni tanlang:",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown"
        )

    elif parts[0] == "TUM":
        if len(parts) < 3:
            await query.edit_message_text("Nimadir xato bo'ldi.")
            return
        viloyat, tuman = parts[1], parts[2]
        info = DATA.get(viloyat, {}).get(tuman)
        if not info:
            await query.edit_message_text(f"{tuman} uchun ma'lumot topilmadi.")
            return

        out = f"📍 *{viloyat} — {tuman}*\n\n"
        if info.get("hokim"):
            out += f"*Hokim:* {info['hokim']}\n"
        if info.get("mahalla"):
            out += f"*Mahalla vakili/raisi:* {info['mahalla']}\n"
        if info.get("yoshlar"):
            out += f"*Yoshlar yetakchisi:* {info['yoshlar']}\n"
        
        for k, v in info.items():
            if k not in ("hokim", "mahalla", "yoshlar"):
                out += f"*{k.capitalize()}:* {v}\n"

        keyboard = [
            [InlineKeyboardButton("🔙 Tumanlar", callback_data=f"VIL|{viloyat}")],
            [InlineKeyboardButton("🏠 Bosh sahifa", callback_data="BACK|VIL")]
        ]
        await query.edit_message_text(out, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(keyboard))

    elif parts[0] == "BACK":
        keyboard = []
        for v in get_viloyatlar():
            keyboard.append([InlineKeyboardButton(v, callback_data=f"VIL|{v}")])
        await query.edit_message_text("Viloyatingizni tanlang:", reply_markup=InlineKeyboardMarkup(keyboard))

    else:
        await query.edit_message_text("Noma'lum buyruq.")

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Viloyat -> tuman tanlang, tuman haqida ma'lumot olasiz.")

def run_bot():
    BOT_TOKEN = "8250661516:AAHNwNWH1JWFK83FDCv6juuptqUvAqPNA98"
    app_bot = ApplicationBuilder().token(BOT_TOKEN).build()
    app_bot.add_handler(CommandHandler("start", start))
    app_bot.add_handler(CommandHandler("help", help_command))
    app_bot.add_handler(CallbackQueryHandler(button_handler))

    print("Bot ishga tushdi...")

    # Asyncio loop to'g'ri ishlashi uchun
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(app_bot.run_polling())


if __name__ == "__main__":
    import threading
    
    # Botni alohida threadda ishga tushirish
    bot_thread = threading.Thread(target=run_bot)
    bot_thread.daemon = True
    bot_thread.start()
    
    # Web serverni asosiy threadda ishga tushirish
    print("Admin panel http://localhost:5000/admin da ishga tushdi")
    app.run(host='0.0.0.0', port=5000, debug=False)
