import os
import json
from dotenv import load_dotenv
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

# ================== CONFIG ==================
load_dotenv()
ADMIN_ID = int(os.getenv("ADMIN_ID"))
CACHE_DIR = "cache"

# ================== Admin Keyboards ==================
admin_buttons = [
    [KeyboardButton("📊 Statistikalar")],
    [KeyboardButton("➕ Kategoriya qo‘shish")],
    [KeyboardButton("➖ Kategoriya o‘chirish")],
    [KeyboardButton("📢 Xabar yuborish")],
    [KeyboardButton("⬅️ Orqaga")]
]
admin_markup = ReplyKeyboardMarkup(admin_buttons, resize_keyboard=True)

# ================== Start Admin ==================
async def admin_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.from_user.id != ADMIN_ID:
        await update.message.reply_text("❌ Siz admin emassiz.")
        return
    await update.message.reply_text("👑 Admin panelga xush kelibsiz:", reply_markup=admin_markup)

# ================== Admin Handler ==================
async def admin_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.from_user.id != ADMIN_ID:
        await update.message.reply_text("❌ Siz admin emassiz.")
        return

    text = update.message.text

    if text == "📊 Statistikalar":
        # Foydalanuvchilar sonini hisoblash
        users = 0
        if os.path.exists("users.json"):
            with open("users.json", "r", encoding="utf-8") as f:
                data = json.load(f)
                users = len(data)
        await update.message.reply_text(f"👥 Foydalanuvchilar soni: {users}")

    elif text == "➕ Kategoriya qo‘shish":
        await update.message.reply_text("✏️ Kategoriya nomini yuboring:")

    elif text == "➖ Kategoriya o‘chirish":
        await update.message.reply_text("🗑 O‘chirmoqchi bo‘lgan kategoriyani yuboring:")

    elif text == "📢 Xabar yuborish":
        await update.message.reply_text("📝 Foydalanuvchilarga yuboriladigan xabarni yozing:")

    elif text == "⬅️ Orqaga":
        await update.message.reply_text("Asosiy menyu:", reply_markup=ReplyKeyboardMarkup([[KeyboardButton("/start")]], resize_keyboard=True))

    else:
        await update.message.reply_text("❗ Noto‘g‘ri buyruq, tugmalardan birini tanlang.", reply_markup=admin_markup)

# ================== Main ==================
if __name__ == "__main__":
    TOKEN = os.getenv("BOT_TOKEN")
    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("admin", admin_start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, admin_handler))

    app.run_polling()
