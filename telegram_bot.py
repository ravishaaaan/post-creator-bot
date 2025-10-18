import os
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters
)

# Load environment variables from .env file
load_dotenv()

# Get the bot token from environment variable
TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')

if not TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN not found in .env file. Please set it with your bot token from BotFather.")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    keyboard = [[InlineKeyboardButton("Create Post", callback_data="create_post")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        "Welcome! Click 'Create Post' to start making a post.", reply_markup=reply_markup
    )

async def post(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    # Create the keyboard with a button
    keyboard = [
        [InlineKeyboardButton("Forward", callback_data='forward')]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    # Send the message with the button
    await update.message.reply_text('This is a post with a button.', reply_markup=reply_markup)

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    post_data = context.user_data.get("post_data", {})
    post_state = context.user_data.get("post_state")

    if query.data == "create_post":
        # Start post creation flow
        await query.edit_message_text(
            "Please send the text, image, audio, or video for your post."
        )
        context.user_data["post_state"] = "awaiting_input"
        context.user_data["post_data"] = {}
    elif query.data == "create_button":
        # If previous message is not text, send a new message
        if query.message.text:
            await query.edit_message_text("Please send the button name.")
        else:
            await query.message.reply_text("Please send the button name.")
        context.user_data["post_state"] = "awaiting_button_name"
    elif query.data == "change_input":
        if query.message.text:
            await query.edit_message_text("Send new text, image, audio, or video for your post.")
        else:
            await query.message.reply_text("Send new text, image, audio, or video for your post.")
        context.user_data["post_state"] = "awaiting_input"
    elif query.data == "cancel_post":
        if query.message.text:
            await query.edit_message_text("Post creation cancelled.")
        else:
            await query.message.reply_text("Post creation cancelled.")
        context.user_data.clear()
    elif query.data == "confirm_post":
        # Gather all buttons
        buttons = post_data.get("buttons", [])
        # If a button is in progress, add it
        if post_data.get("button_name") and post_data.get("button_link"):
            buttons.append({"name": post_data["button_name"], "link": post_data["button_link"]})
        post_data["buttons"] = buttons
        keyboard = [[InlineKeyboardButton(btn["name"], url=btn["link"])] for btn in buttons]
        reply_markup = InlineKeyboardMarkup(keyboard)
        # Send the post (no extra caption)
        if post_data.get("type") == "text":
            await query.message.reply_text(post_data.get("content", ""), reply_markup=reply_markup)
        elif post_data.get("type") == "photo":
            await query.message.reply_photo(post_data.get("file_id"), reply_markup=reply_markup)
        elif post_data.get("type") == "audio":
            await query.message.reply_audio(post_data.get("file_id"), reply_markup=reply_markup)
        elif post_data.get("type") == "video":
            await query.message.reply_video(post_data.get("file_id"), reply_markup=reply_markup)
        # Send status update
        if query.message.text:
            await query.edit_message_text("Post shared successfully!")
        else:
            await query.message.reply_text("Post shared successfully!")
        context.user_data.clear()
    elif query.data == "add_button":
        # Save previous button and ask for another
        buttons = post_data.get("buttons", [])
        if post_data.get("button_name") and post_data.get("button_link"):
            buttons.append({"name": post_data["button_name"], "link": post_data["button_link"]})
        post_data["buttons"] = buttons
        # Remove current button_name and button_link for next input
        post_data.pop("button_name", None)
        post_data.pop("button_link", None)
        await query.edit_message_text("Please send the next button name.")
        context.user_data["post_state"] = "awaiting_button_name"
        context.user_data["post_data"] = post_data
    elif query.data == 'forward':
        await query.edit_message_text(text="You clicked the 'Forward' button!")

def main() -> None:
    # Create the Application and pass it your bot's token.
    application = Application.builder().token(TOKEN).build()

    # on different commands - answer in Telegram
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("post", post))

    # CallbackQueryHandler for inline buttons
    application.add_handler(CallbackQueryHandler(button))

    # Message handlers for media and text input
    from telegram.ext import MessageHandler, filters
    application.add_handler(MessageHandler(
        filters.TEXT & (~filters.COMMAND), handle_user_input
    ))
    application.add_handler(MessageHandler(
        filters.PHOTO, handle_user_input
    ))
    application.add_handler(MessageHandler(
        filters.AUDIO, handle_user_input
    ))
    application.add_handler(MessageHandler(
        filters.VIDEO, handle_user_input
    ))

    # Start the Bot
    application.run_polling()

async def handle_user_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    post_state = context.user_data.get("post_state")
    post_data = context.user_data.get("post_data", {})
    message = update.message

    if post_state == "awaiting_input":
        preview_caption = "Preview of your input:"
        media_type = None
        if message.text:
            post_data["type"] = "text"
            post_data["content"] = message.text
            preview_caption += f"\n{text_preview(message.text)}"
            media_type = "text"
        elif message.photo:
            post_data["type"] = "photo"
            post_data["file_id"] = message.photo[-1].file_id
            media_type = "photo"
        elif message.audio:
            post_data["type"] = "audio"
            post_data["file_id"] = message.audio.file_id
            media_type = "audio"
        elif message.video:
            post_data["type"] = "video"
            post_data["file_id"] = message.video.file_id
            media_type = "video"
        else:
            await message.reply_text("Please send text, image, audio, or video.")
            return

        # Show preview and options
        keyboard = [
            [InlineKeyboardButton("Create a Button", callback_data="create_button")],
            [InlineKeyboardButton("Change Input", callback_data="change_input")],
            [InlineKeyboardButton("Cancel", callback_data="cancel_post")],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        if media_type == "text":
            await message.reply_text(preview_caption, reply_markup=reply_markup)
        elif media_type == "photo":
            await message.reply_photo(post_data["file_id"], caption=preview_caption, reply_markup=reply_markup)
        elif media_type == "audio":
            await message.reply_audio(post_data["file_id"], caption=preview_caption, reply_markup=reply_markup)
        elif media_type == "video":
            await message.reply_video(post_data["file_id"], caption=preview_caption, reply_markup=reply_markup)

        context.user_data["post_state"] = "preview"
        context.user_data["post_data"] = post_data
    elif post_state == "awaiting_button_name":
        # Save button name and ask for link
        post_data["button_name"] = message.text
        await message.reply_text("Please send the button link.")
        context.user_data["post_state"] = "awaiting_button_link"
        context.user_data["post_data"] = post_data
    elif post_state == "awaiting_button_link":
        # Save button link and show full post preview with button
        post_data["button_link"] = message.text
        # Show post preview with button
        buttons = [[InlineKeyboardButton(post_data["button_name"], url=post_data["button_link"])] ]
        menu = [
            [InlineKeyboardButton("Confirm", callback_data="confirm_post")],
            [InlineKeyboardButton("Add Another Button", callback_data="add_button")],
            [InlineKeyboardButton("Cancel", callback_data="cancel_post")],
        ]
        reply_markup = InlineKeyboardMarkup(buttons + menu)
        preview_caption = "Full post preview with button:"
        if post_data["type"] == "text":
            await message.reply_text(post_data["content"], reply_markup=reply_markup)
        elif post_data["type"] == "photo":
            await message.reply_photo(post_data["file_id"], caption=preview_caption, reply_markup=reply_markup)
        elif post_data["type"] == "audio":
            await message.reply_audio(post_data["file_id"], caption=preview_caption, reply_markup=reply_markup)
        elif post_data["type"] == "video":
            await message.reply_video(post_data["file_id"], caption=preview_caption, reply_markup=reply_markup)
        context.user_data["post_state"] = "final_menu"
        context.user_data["post_data"] = post_data

def text_preview(text):
    return text if len(text) < 100 else text[:97] + "..."

if __name__ == '__main__':
    main()