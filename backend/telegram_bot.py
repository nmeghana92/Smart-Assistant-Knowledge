# telegram_bot.py
import os
import logging
import httpx
from dotenv import load_dotenv
from telegram import Update, constants
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)
import re

# -----------------------------------------------------------
# Load environment variables
# -----------------------------------------------------------
load_dotenv()
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000/chat/")
TIMEOUT = 30.0
MAX_TELEGRAM_MESSAGE = 3900

if not TELEGRAM_BOT_TOKEN:
    raise RuntimeError("❌ TELEGRAM_BOT_TOKEN not set in environment or .env")

# -----------------------------------------------------------
# Logging setup
# -----------------------------------------------------------
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# -----------------------------------------------------------
# Helper functions
# -----------------------------------------------------------
def split_text_for_telegram(text: str, chunk_size: int = MAX_TELEGRAM_MESSAGE):
    """Splits a long string into smaller, Telegram-safe chunks."""
    parts = []
    while len(text) > chunk_size:
        part = text[:chunk_size]
        
        # Try to cut at the last newline before the chunk limit
        cut_at = part.rfind("\n")
        if cut_at <= 0:
            # Fallback: Try to cut at the last space
            cut_at = part.rfind(" ")
        if cut_at <= 0:
            # Last resort: Hard cut at chunk_size
            cut_at = chunk_size
            
        parts.append(text[:cut_at].strip())
        text = text[cut_at:].strip()
        
    if text:
        parts.append(text)
        
    return parts

def clean_and_format_text(text: str) -> str:
    """
    Cleans up mixed raw text, Markdown, and malformed HTML tags into
    clean, readable HTML for Telegram, focusing on bolding and links.
    """
    if not text:
        return "⚠️ No content to display."

    # 1. Clean up potential malformed structures and unwanted raw tags
    # Remove initial and final raw <b> tags if they surround the whole text
    if text.startswith('<b>') and text.endswith('</b>'):
        text = text[3:-4].strip()

    # 🚨 CRITICAL FIX: Correct malformed mailto anchor tag (e.g., 'mailto:email@.com'email@.com</a>)
    text = re.sub(
        r"href='mailto:([^']+)'\1</a>", 
        r"href='mailto:\1'>\1</a>", 
        text
    )

    # 2. Handle Markdown bold/italic (if any were missed)
    text = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"__(.*?)__", r"<i>\1</i>", text)
    text = re.sub(r"\*(.*?)\*", r"<b>\1</b>", text)
    
    # 3. Handle Headers (###) and general cleanup
    text = re.sub(r"(?m)^\s*#+\s*(.*?)\s*$", r"<b>\1</b>\n\n", text).strip()
    text = re.sub(r"\[(.*?)\]\((.*?)\)", r"<a href='\2'>\1</a>", text)
    text = text.replace("===", "").replace("---", "")

    # 4. Clean Lists: Convert any leading asterisk, dash, or number to a clean bullet (• )
    text = re.sub(r"(?m)^\s*[*•\d-]+\s*", "• ", text)

    # 5. Clean up excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text).strip()

    return text

# -----------------------------------------------------------
# Handlers
# -----------------------------------------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    welcome_text = (
        "🤖 <b>Welcome!</b>\n\n"
        "I'm your <b>AI Chatbot Assistant</b>.\n"
        "Ask me anything — I’ll reply instantly with well-formatted information!"
    )
    await update.message.reply_text(welcome_text, parse_mode="HTML")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_text = update.message.text
    chat_id = update.effective_chat.id
    conversation_id = str(chat_id)

    payload = {"message": user_text, "conversation_id": conversation_id, "role": "user"}

    await context.bot.send_chat_action(chat_id=chat_id, action=constants.ChatAction.TYPING)

    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            resp = await client.post(BACKEND_URL, json=payload)
            if resp.status_code != 200:
                logger.error(f"Backend returned status code {resp.status_code}: {resp.text}")
                await update.message.reply_text(
                    "⚠️ <b>Backend error</b> — please try again later.",
                    parse_mode="HTML",
                )
                return

            data = resp.json()
            answer = data.get("response", "❌ Sorry, I couldn't get an answer.")

    except Exception as e:
        logger.error(f"Error contacting backend: {e}")
        await update.message.reply_text(
            f"❌ <b>Error contacting backend:</b> {e}", parse_mode="HTML"
        )
        return

    # ✅ Clean & format response
    formatted_answer = clean_and_format_text(answer)

    # ✅ Split into safe chunks
    parts = split_text_for_telegram(formatted_answer)

    for part in parts:
        try:
            await update.message.reply_text(
                part.strip(),
                parse_mode="HTML",
                disable_web_page_preview=True,
            )
        except Exception as e:
            logger.warning(f"Failed to send message with HTML parse_mode: {e}")
            await update.message.reply_text(part.strip())

# -----------------------------------------------------------
# Main
# -----------------------------------------------------------
def main():
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("✅ Telegram Bot is running! (polling)\nPress Ctrl+C to stop.")
    app.run_polling()

if __name__ == "__main__":
    main()