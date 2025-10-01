import os
from io import BytesIO
from dotenv import load_dotenv
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters
import httpx
import asyncio

# ================== CONFIG ==================
load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
UNSPLASH_ACCESS_KEY = os.getenv("UNSPLASH_ACCESS_KEY")

# ================== Keyboards ==================
main_buttons = [[KeyboardButton("🎲 Random")],[KeyboardButton("🗂 Kategoriyalar")],[KeyboardButton("ℹ️ Malumot")]]
main_markup = ReplyKeyboardMarkup(main_buttons, resize_keyboard=True)

categories = [
    "Nature 🌿", "Cats 🐱", "Tech 💻", "Food 🍔", "Animals 🦁",
    "Travel ✈️", "Space 🌌", "Cars 🚗", "Art 🎨", "Sports 🏀",
    "Mountains ⛰️", "Beach 🏖️", "Cities 🏙️", "Music 🎵", "Fashion 👗"
]
category_markup = ReplyKeyboardMarkup([[cat] for cat in categories]+[[KeyboardButton("⬅️ Orqaga")]], resize_keyboard=True)

# ================== User Data ==================
user_data = {}  # chat_id -> {"photos":[], "index":0, "query":"", "msgs":[]}

# ================== Semaphore for parallel downloads ==================
semaphore = asyncio.Semaphore(5)  # bir vaqtning o'zida 5 rasm yuklanadi

# ================== Unsplash Fetch ==================
async def fetch_unsplash(query="random", count=50):
    headers = {"Authorization": f"Client-ID {UNSPLASH_ACCESS_KEY}"}
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            if query.lower() == "random":
                url = f"https://api.unsplash.com/photos/random?count={count}"
                resp = await client.get(url, headers=headers)
                data = resp.json()
            else:
                url = f"https://api.unsplash.com/search/photos?query={query}&per_page={count}"
                resp = await client.get(url, headers=headers)
                data = resp.json().get("results", [])
        photos = [{"url": r['urls']['regular'], "author": r['user']['name']} for r in data]
        return photos
    except Exception as e:
        print("Unsplash fetch xatolik:", e)
        return []

# ================== Prefetch Images ==================
async def prefetch_bytes(photos):
    async def download(photo):
        async with semaphore:
            if "bytes" not in photo:
                try:
                    async with httpx.AsyncClient(timeout=30.0) as client:
                        resp = await client.get(photo["url"])
                        b = BytesIO(resp.content)
                        b.name = f"{photo['author']}.jpg"
                        photo["bytes"] = b
                except Exception as e:
                    print(f"Rasm yuklash xatolik ({photo['author']}):", e)
    await asyncio.gather(*(download(p) for p in photos))

# ================== Send Photo ==================
async def send_photo(chat_id, context, data):
    index = data["index"]
    if index >= len(data["photos"]):
        await context.bot.send_message(chat_id=chat_id, text="❌ Rasmlar tugadi...")
        return

    photo = data["photos"][index]

    # Darhol loading xabarini yuboramiz
    loading_msg = await context.bot.send_message(chat_id=chat_id, text="📥 Rasm yuklanmoqda...")

    # Agar rasm BytesIO tayyor bo'lmasa, backgroundda yuklaymiz
    if "bytes" not in photo:
        asyncio.create_task(prefetch_bytes([photo]))

    inline_kb = InlineKeyboardMarkup([[
        InlineKeyboardButton("⬅️ Oldingi", callback_data="prev"),
        InlineKeyboardButton(f"{index+1}/{len(data['photos'])}", callback_data="count"),
        InlineKeyboardButton("➡️ Keyingi", callback_data="next")
    ]])

    # 10 soniyagacha kutamiz, foydalanuvchi loadingni ko‘radi
    wait_time = 0
    while "bytes" not in photo and wait_time < 10:
        await asyncio.sleep(0.2)
        wait_time += 0.2

    try:
        if "bytes" in photo:
            msg = await context.bot.send_photo(chat_id=chat_id, photo=photo["bytes"], caption=f"📸 {photo['author']}", reply_markup=inline_kb)
        else:
            msg = await context.bot.send_message(chat_id=chat_id, text=f"❌ {photo['author']} rasmini yuklab bo'lmadi.")
    except Exception as e:
        print("Telegramga yuborish xatolik:", e)
        await context.bot.send_message(chat_id=chat_id, text="❌ Telegramga rasm yuborishda xatolik bo'ldi.")

    await loading_msg.delete()

    # Eskilarni o'chirish
    if "msgs" not in data: data["msgs"] = []
    data["msgs"].append(msg.message_id)
    if len(data["msgs"]) > 2:
        try:
            await context.bot.delete_message(chat_id=chat_id, message_id=data["msgs"].pop(0))
        except: pass

# ================== Handlers ==================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Salom! 🌟 Unsplash Rasm Botga xush kelibsiz.\nQuyidagi tugmalardan tanlang:", reply_markup=main_markup)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    chat_id = update.message.chat.id

    loading_msg = await context.bot.send_message(chat_id=chat_id, text="📥 Rasmlar yuklanmoqda...")

    try:
        if text == "🎲 Random":
            photos = await fetch_unsplash("random", count=50)
            user_data[chat_id] = {"photos": photos, "index": 0, "query": "random", "msgs": []}
            asyncio.create_task(prefetch_bytes(photos))
            await send_photo(chat_id, context, user_data[chat_id])

        elif text == "🗂 Kategoriyalar":
            await context.bot.edit_message_text(chat_id=chat_id, message_id=loading_msg.message_id, text="Kategoriya tanlang:", reply_markup=category_markup)

        elif text in categories:
            query = text.split()[0]
            photos = await fetch_unsplash(query, count=50)
            user_data[chat_id] = {"photos": photos, "index": 0, "query": query, "msgs": []}
            asyncio.create_task(prefetch_bytes(photos))
            await send_photo(chat_id, context, user_data[chat_id])

        elif text == "⬅️ Orqaga":
            await context.bot.edit_message_text(chat_id=chat_id, message_id=loading_msg.message_id, text="Asosiy menyu:", reply_markup=main_markup)

        elif text == "ℹ️ Malumot":
            await context.bot.edit_message_text(
                chat_id=chat_id,
                message_id=loading_msg.message_id,
                text="📖 Unsplash Rasm Bot – Foydalanuvchi Qo‘llanmasi\n🎲 Random rasmlar\n🗂 Kategoriya rasmlar\n⬅️ / ➡️ Oldingi / Keyingi\n📥 Rasm yuklanmoqda\n💾 Kesh ishlaydi\n⚡ Juda tez va professional",
                reply_markup=main_markup
            )

        else:
            await context.bot.edit_message_text(chat_id=chat_id, message_id=loading_msg.message_id, text="Iltimos, tugmalardan birini tanlang.", reply_markup=main_markup)

    finally:
        try: await loading_msg.delete()
        except: pass

# ================== Callback ==================
async def button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    chat_id = query.message.chat.id
    data = user_data.get(chat_id)
    if not data:
        await query.answer()
        return

    if query.data == "next":
        data["index"] += 1
        if data["index"] >= len(data["photos"]) - 10:
            new_photos = await fetch_unsplash(data["query"], count=50)
            data["photos"].extend(new_photos)
            asyncio.create_task(prefetch_bytes(new_photos))

    elif query.data == "prev":
        data["index"] = max(0, data["index"] - 1)

    await send_photo(chat_id, context, data)
    try: await query.answer()
    except: pass

# ================== Main ==================
if __name__ == "__main__":
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_handler(CallbackQueryHandler(button))
    print("Bot ishga tushdi...")
    app.run_polling()
