import os

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")

# Products
PRODUCTS = {
    "photo": {"name": "📸 合照券", "price": 200},
    "sign": {"name": "✍️ 簽名券", "price": 150},
    "polaroid": {"name": "📷 拍立得", "price": 100},
    "topless": {"name": "🌸 上空拍立得", "price": 150},
    "other": {"name": "➕ 其他", "price": 50},
}

PAYMENT_METHODS = {
    "cash": "💵 現金",
    "card": "💳 卡機",
}

# Storage path
DATA_DIR = os.environ.get("DATA_DIR", os.path.expanduser("~/.hermes/cron/output/pos_bot"))
os.makedirs(DATA_DIR, exist_ok=True)