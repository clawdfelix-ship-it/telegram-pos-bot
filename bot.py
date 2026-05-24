"""
Telegram POS Bot — 活動現場銷售系統
Fixed: cancel flow, state machine, default prices, qty merge.
"""
import logging
from datetime import datetime, date
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes, ConversationHandler,
)

from config import BOT_TOKEN, PRODUCTS, PAYMENT_METHODS, DATA_DIR
from models import Order, LineItem
from storage import generate_order_id, add_order, delete_order, load_orders
from excel_export import export_to_excel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ── States ──────────────────────────────────────────────
SELECT_PRODUCT, INPUT_PRICE, INPUT_QTY, PAYMENT, NOTE = range(5)

# ── Helpers ─────────────────────────────────────────────
def main_menu_keyboard() -> InlineKeyboardMarkup:
    products = list(PRODUCTS.items())
    keyboard = []
    for i in range(0, len(products), 2):
        row = []
        for pid, p in products[i:i+2]:
            row.append(InlineKeyboardButton(p["name"], callback_data=f"prod_{pid}"))
        keyboard.append(row)

    keyboard += [
        [InlineKeyboardButton("📋 當前訂單", callback_data="review"),
         InlineKeyboardButton("📊 今日總結", callback_data="summary")],
        [InlineKeyboardButton("📥 匯出 Excel", callback_data="export"),
         InlineKeyboardButton("🗑 刪除訂單", callback_data="delete_order")],
    ]
    return InlineKeyboardMarkup(keyboard)

def qty_keyboard() -> InlineKeyboardMarkup:
    """Quantity quick-select after picking a product."""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("+1", callback_data="qty_1"),
         InlineKeyboardButton("+2", callback_data="qty_2"),
         InlineKeyboardButton("+3", callback_data="qty_3"),
         InlineKeyboardButton("+5", callback_data="qty_5"),
         InlineKeyboardButton("+10", callback_data="qty_10")],
        [InlineKeyboardButton("✏️ 自訂數量", callback_data="qty_custom")],
        [InlineKeyboardButton("❌ 取消", callback_data="cancel")],
    ])

def payment_keyboard() -> InlineKeyboardMarkup:
    keyboard = []
    for pid, name in PAYMENT_METHODS.items():
        keyboard.append([InlineKeyboardButton(name, callback_data=f"pay_{pid}")])
    keyboard += [
        [InlineKeyboardButton("💬 加備註", callback_data="add_note")],
        [InlineKeyboardButton("✅ 確認收款", callback_data="pay_confirm"),
         InlineKeyboardButton("❌ 取消", callback_data="cancel")],
    ]
    return InlineKeyboardMarkup(keyboard)

def format_order_summary(order: Order) -> str:
    if not order.items:
        return "🛒 當前訂單：空"
    lines = ["🛒 當前訂單："]
    for item in order.items:
        lines.append(f"  {item.name} x{item.qty} @${item.price} = ${item.total}")
    lines.append(f"\n💰 總計：${order.total}")
    if order.payment_method:
        lines.append(f"💳 付款：{PAYMENT_METHODS.get(order.payment_method, order.payment_method)}")
    if order.note:
        lines.append(f"📝 備註：{order.note}")
    return "\n".join(lines)

def ensure_order(ctx) -> Order:
    if "order" not in ctx.user_data:
        ctx.user_data["order"] = Order(order_id=generate_order_id())
    return ctx.user_data["order"]

# ── Cancel helper ───────────────────────────────────────
async def cancel_flow(update: Update, ctx: ContextTypes.DEFAULT_TYPE, text="已取消。請選擇商品："):
    # Only clear temp selection — preserve the order
    ctx.user_data.pop("current_product", None)
    ctx.user_data.pop("current_price", None)
    if update.message:
        await update.message.reply_text(text, reply_markup=main_menu_keyboard())
    elif update.callback_query:
        await update.callback_query.message.edit_text(text, reply_markup=main_menu_keyboard())
    return SELECT_PRODUCT

# ── Commands ────────────────────────────────────────────
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data.clear()
    await update.message.reply_text(
        "📸 POS 系統已啟動\n\n請選擇商品：",
        reply_markup=main_menu_keyboard(),
    )

async def help_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "/start — 開店\n"
        "/export — 匯出 Excel\n"
        "/summary — 今日總結\n"
        "/cancel — 取消當前訂單"
    )

async def cancel_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await cancel_flow(update, ctx)

async def export_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    orders = load_orders()
    if not orders:
        await update.message.reply_text("今日沒有訂單")
        return
    path = export_to_excel()
    await update.message.reply_document(
        document=open(path, "rb"),
        filename=f"pos_orders_{date.today().isoformat()}.xlsx",
        caption=f"📥 今日訂單 ({len(orders)} 單)",
    )

async def summary_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    orders = load_orders()
    if not orders:
        await update.message.reply_text("今日沒有訂單")
        return
    total = sum(o["total"] for o in orders)
    await update.message.reply_text(
        f"📊 今日總結\n\n訂單數：{len(orders)}\n總銷售：${total}"
    )

# ── Callback Handler ────────────────────────────────────
async def button_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data

    # ── Cancel ────────────────────────────────────────────
    if data == "cancel":
        return await cancel_flow(update, ctx)

    # ── Product selected ──────────────────────────────────
    if data.startswith("prod_"):
        pid = data[5:]
        p = PRODUCTS[pid]
        ctx.user_data["current_product"] = pid
        ctx.user_data["current_price"] = p["price"]  # default price

        # Show price confirmation with qty keyboard
        keyboard = qty_keyboard()
        await q.edit_message_text(
            f"📦 {p['name']}\n"
            f"💰 預設價格：${p['price']}\n\n"
            f"選擇數量，或點「自訂數量」輸入其他数量：",
            reply_markup=keyboard,
        )
        return SELECT_PRODUCT  # stay in SELECT_PRODUCT, handle qty via callback

    # ── Quick qty selected ────────────────────────────────
    if data.startswith("qty_"):
        qty = int(data[4:])
        return await add_item_to_order(update, ctx, qty)

    # ── Custom qty requested ─────────────────────────────
    if data == "qty_custom":
        await q.edit_message_text("請輸入數量：")
        return INPUT_QTY

    # ── Review ───────────────────────────────────────────
    if data == "review":
        order = ctx.user_data.get("order")
        if not order or not order.items:
            await q.answer("目前沒有訂單", show_alert=True)
            return SELECT_PRODUCT
        await q.answer()
        await ctx.bot.send_message(
            chat_id=q.message.chat_id,
            text=format_order_summary(order) + "\n\n選擇付款方式：",
            reply_markup=payment_keyboard(),
        )
        return PAYMENT

    # ── Payment ──────────────────────────────────────────
    if data.startswith("pay_"):
        method = data[4:]
        order = ctx.user_data.get("order")
        if order and order.items:
            order.payment_method = method
            await q.answer(f"已選擇：{PAYMENT_METHODS.get(method, method)}", show_alert=True)
            await ctx.bot.send_message(
                chat_id=q.message.chat_id,
                text=format_order_summary(order) + "\n\n✅ 確認收款？",
                reply_markup=payment_keyboard(),
            )
        return PAYMENT

    if data == "add_note":
        await q.edit_message_text("請輸入備註內容：")
        return NOTE

    if data == "pay_confirm":
        order = ctx.user_data.get("order")
        if not order or not order.items:
            await q.answer("沒有訂單", show_alert=True)
            return SELECT_PRODUCT
        order.confirmed = True
        add_order(order.to_dict())
        await q.answer("✅ 訂單完成！", show_alert=True)
        await ctx.bot.send_message(
            chat_id=q.message.chat_id,
            text=f"✅ 訂單完成！\n\n🧾 {order.order_id}\n💰 ${order.total}\n💳 {PAYMENT_METHODS.get(order.payment_method, order.payment_method)}",
            reply_markup=main_menu_keyboard(),
        )
        # Clear everything after confirmed order
        ctx.user_data.clear()
        return SELECT_PRODUCT

    # ── Summary ───────────────────────────────────────────
    if data == "summary":
        orders = load_orders()
        if not orders:
            await q.answer("今日沒有訂單", show_alert=True)
        else:
            total = sum(o["total"] for o in orders)
            await q.edit_message_text(
                f"📊 今日總結\n\n訂單數：{len(orders)}\n總銷售：${total}",
                reply_markup=main_menu_keyboard(),
            )
        return SELECT_PRODUCT

    # ── Export ───────────────────────────────────────────
    if data == "export":
        orders = load_orders()
        if not orders:
            await q.answer("今日沒有訂單", show_alert=True)
        else:
            path = export_to_excel()
            await q.message.reply_document(
                document=open(path, "rb"),
                filename=f"pos_orders_{date.today().isoformat()}.xlsx",
                caption=f"📥 今日訂單 ({len(orders)} 單)",
            )
        return SELECT_PRODUCT

    # ── Delete order ─────────────────────────────────────
    if data == "delete_order":
        orders = load_orders()
        if not orders:
            await q.answer("沒有訂單可刪", show_alert=True)
            return SELECT_PRODUCT
        keyboard = []
        for o in orders:
            keyboard.append([InlineKeyboardButton(
                f"🗑 {o['order_id']} ${o['total']}",
                callback_data=f"del_{o['order_id']}"
            )])
        keyboard.append([InlineKeyboardButton("❌ 取消", callback_data="cancel")])
        await q.edit_message_text(
            "選擇要刪除的訂單：",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return SELECT_PRODUCT

    if data.startswith("del_"):
        oid = data[4:]
        delete_order(oid)
        await q.answer("已刪除", show_alert=True)
        await q.edit_message_text("選擇操作：", reply_markup=main_menu_keyboard())
        return SELECT_PRODUCT

    return SELECT_PRODUCT

# ── Add item to order (shared logic) ────────────────────
async def add_item_to_order(update: Update, ctx: ContextTypes.DEFAULT_TYPE, qty: int):
    pid = ctx.user_data.get("current_product")
    price = ctx.user_data.get("current_price")
    # Guard against missing current_product (abnormal flow)
    if not pid or pid not in PRODUCTS:
        await (update.callback_query or update.message).edit_text(
            "❌ 異常：未選擇商品。請重新選擇：",
            reply_markup=main_menu_keyboard(),
        )
        ctx.user_data.pop("current_product", None)
        ctx.user_data.pop("current_price", None)
        return SELECT_PRODUCT
    p = PRODUCTS[pid]
    order = ensure_order(ctx)

    # Merge if same product + same price already in order
    merged = False
    for item in order.items:
        if item.product_id == pid and item.price == price:
            item.qty += qty
            merged = True
            break

    if not merged:
        item = LineItem(product_id=pid, name=p["name"], price=price, qty=qty)
        order.items.append(item)

    await (update.callback_query or update.message).edit_text(
        format_order_summary(order) + "\n\n✅ 已添加！繼續選擇商品：",
        reply_markup=main_menu_keyboard(),
    )
    ctx.user_data.pop("current_product", None)
    ctx.user_data.pop("current_price", None)
    return SELECT_PRODUCT

# ── Custom qty input ────────────────────────────────────
async def qty_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip().lower()
    # Handle cancel via text
    if text == "cancel":
        ctx.user_data.pop("current_product", None)
        ctx.user_data.pop("current_price", None)
        await update.message.reply_text("已取消。請選擇商品：", reply_markup=main_menu_keyboard())
        return SELECT_PRODUCT
    if not text.isdigit() or int(text) <= 0:
        await update.message.reply_text("❌ 請輸入正整數：")
        return INPUT_QTY
    qty = int(text)
    return await add_item_to_order(update, ctx, qty)

# ── Note handler ────────────────────────────────────────
async def note_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    order = ctx.user_data.get("order")
    if order:
        order.note = update.message.text
    await update.message.reply_text(
        format_order_summary(order) + "\n\n選擇付款方式：",
        reply_markup=payment_keyboard(),
    )
    return PAYMENT

# ── Main ────────────────────────────────────────────────
def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN environment variable is not set")
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("cancel", cancel_cmd))
    app.add_handler(CommandHandler("export", export_cmd))
    app.add_handler(CommandHandler("summary", summary_cmd))

    # ConversationHandler — entry_point is ANY button that starts a conversation
    # Using MessageHandler to catch all callback_query buttons, filter in handler
    conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(button_handler)],
        states={
            SELECT_PRODUCT: [
                CallbackQueryHandler(button_handler, pattern=r"^(prod_|review|summary|export|delete_order|cancel|qty_|del_)"),
            ],
            INPUT_QTY: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, qty_handler),
                CallbackQueryHandler(button_handler, pattern=r"^cancel$"),
            ],
            PAYMENT: [
                CallbackQueryHandler(button_handler, pattern=r"^(pay_|add_note|pay_confirm|cancel|review)$"),
            ],
            NOTE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, note_handler),
                CallbackQueryHandler(button_handler, pattern=r"^cancel$"),
            ],
        },
        fallbacks=[
            CallbackQueryHandler(button_handler, pattern=r"^cancel$"),
            CommandHandler("cancel", cancel_cmd),
        ],
        per_message=False,
    )
    app.add_handler(conv)

    logger.info("POS Bot starting...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()