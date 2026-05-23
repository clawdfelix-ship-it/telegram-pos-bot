import json, os
from datetime import datetime, date
from config import DATA_DIR

def get_filename(d: date = None) -> str:
    d = d or date.today()
    return os.path.join(DATA_DIR, f"pos_orders_{d.isoformat()}.json")

def load_orders(d: date = None) -> list:
    path = get_filename(d)
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return []

def save_orders(orders: list, d: date = None):
    path = get_filename(d)
    with open(path, "w") as f:
        json.dump(orders, f, ensure_ascii=False, indent=2, default=str)

def add_order(order_dict: dict, d: date = None):
    orders = load_orders(d)
    orders.append(order_dict)
    save_orders(orders, d)

def delete_order(order_id: str, d: date = None) -> bool:
    orders = load_orders(d)
    before = len(orders)
    orders = [o for o in orders if o.get("order_id") != order_id]
    if len(orders) < before:
        save_orders(orders, d)
        return True
    return False

def generate_order_id(d: date = None) -> str:
    orders = load_orders(d)
    today_count = len(orders) + 1
    return f"{d or date.today().isoformat()}-{today_count:04d}"