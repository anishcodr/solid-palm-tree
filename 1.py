import logging
import asyncio
import time
from curl_cffi import requests
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, CallbackQueryHandler

# --- CONFIGURATION ---
BOT_TOKEN = '8540102385:AAEIgeQjvqTD-m1JMaJrYT5pVQCQr2BtLq4' 
API_URL = "https://www.sheinindia.in/api/category/sverse-5939-37961"
WEB_URL = "https://www.sheinindia.in/c/sverse-5939-37961"

CHECK_INTERVAL = 2  # ⏱️ Back to 2 seconds
API_TIMEOUT = 5     

logging.basicConfig(format='%(asctime)s - %(levelname)s - %(message)s', level=logging.INFO)

state = {
    "last_stock": None,
    "chat_id": None,
    "is_active": False
}

def fetch_live_stock():
    try:
        params = {
            "fields": "SITE", "currentPage": "0", "pageSize": "45",
            "format": "json", "query": ":relevance", "sortBy": "relevance",
            "gridColumns": "2", "_": str(int(time.time() * 1000))
        }
        response = requests.get(API_URL, params=params, impersonate="chrome110", timeout=API_TIMEOUT)
        if response.status_code == 200:
            return int(response.json().get('pagination', {}).get('totalResults', 0))
    except Exception as e:
        logging.error(f"Fetch error: {e}")
        return None

def get_control_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔍 Manual Check", callback_data='manual_check')],
        [InlineKeyboardButton("🔄 Restart Monitor", callback_data='restart_bot')]
    ])

async def monitor_loop(context: ContextTypes.DEFAULT_TYPE):
    while state["is_active"]:
        if state["chat_id"]:
            current = fetch_live_stock()
            
            if current is not None:
                # First run: set baseline and notify
                if state["last_stock"] is None:
                    state["last_stock"] = current
                    await context.bot.send_message(
                        state["chat_id"], 
                        f"🚀 Monitor Started\nInitial Stock: {current}\n*Filtering: Only increases > 15*",
                        parse_mode='Markdown',
                        reply_markup=get_control_keyboard()
                    )
                
                else:
                    diff = current - state["last_stock"]
                    
                    # 🔥 ONLY NOTIFY IF INCREASE IS > 15
                    if diff > 15:
                        warn = "⚠️ **MASSIVE GROWTH WARN**" if diff >= 100 else "📈 **Significant Restock**"
                        
                        msg = (
                            f"{warn}\n"
                            f"🟢 +{diff}\n"
                            f"OS: {state['last_stock']}\n"
                            f"NS: {current}\n\n"
                            f"[Link to Category]({WEB_URL})"
                        )
                        
                        await context.bot.send_message(
                            state["chat_id"], 
                            msg, 
                            parse_mode='Markdown', 
                            disable_web_page_preview=True,
                            reply_markup=get_control_keyboard()
                        )
                    
                    # Always update the baseline to the current stock 
                    # This ensures we only catch "jumps" larger than 15
                    state["last_stock"] = current
        
        await asyncio.sleep(CHECK_INTERVAL)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state["chat_id"] = update.effective_chat.id
    if not state["is_active"]:
        state["is_active"] = True
        asyncio.create_task(monitor_loop(context))
        await update.message.reply_text("✅ Monitor is now running (2s interval).\nNotifications set for increases > 15.")
    else:
        await update.message.reply_text("⚠️ Monitor is already active.", reply_markup=get_control_keyboard())

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == 'manual_check':
        curr = fetch_live_stock()
        res = f"📊 Current Stock: {curr}" if curr is not None else "❌ Fetch Failed"
        await query.message.reply_text(res)

    elif query.data == 'restart_bot':
        state["is_active"] = False
        await asyncio.sleep(2.1) 
        state["is_active"] = True
        asyncio.create_task(monitor_loop(context))
        await query.message.reply_text("🔄 Monitor restarted successfully!")

if __name__ == '__main__':
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler('start', start))
    app.add_handler(CallbackQueryHandler(button_handler))
    print("Quiet Monitor (Filtered > 15) is running...")
    app.run_polling()
