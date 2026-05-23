# Telegram POS Bot — 活動現場銷售系統

## Overview
Event sales Telegram bot for selling photo merchandise. Supports instant Excel export.

## Products & Pricing

| 產品 | 單價 |
|------|------|
| 合照券 | $200 |
| 簽名券 | $150 |
| 拍立得 | $100 |
| 上空拍立得 | $150 |
| 其他 | $50 |

## Features

### 1. 商品按鈕銷售
- Inline keyboard buttons for each product (default price pre-filled)
- Quantity selector (+1, +2, +3, +5, +10) — one tap to add
- "自訂數量" for custom qty input
- "其他" 產品使用預設價格 $50，可自訂

### 2. 訂單確認
- 顯示已選商品列表 + 總金額
- 同一產品 + 同一價格自動合併數量
- ❌ 取消立即返回主菜單（不卡狀態）

### 3. 收錢記錄
- 收取現金 / 卡機
- 備註欄位（可選）

### 4. Excel 匯出
- 按鈕一鍵匯出今日所有訂單
- `.xlsx` 格式，包含：
  - 時間、產品、數量、單價、金額、付款方式、備註

### 5. 訂單管理
- 查看今日訂單列表
- 刪除錯誤訂單
- 重新匯出

## Data Storage
- JSON file: `~/.hermes/cron/output/pos_orders_YYYY-MM-DD.json`
- Excel export: `~/.hermes/cron/output/pos_orders_YYYY-MM-DD.xlsx`

## Keyboard Layout

### Main Menu
```
[📸 合照券 $200] [✍️ 簽名券 $150]
[📷 拍立得 $100] [🌸 上空拍立得 $150]
[➕ 其他 $50]
---
[📋 當前訂單] [📊 今日總結]
[📥 匯出 Excel] [🗑 刪除訂單]
```

### Quantity Selector (after selecting product)
```
[+1] [+2] [+3] [+5] [+10]
[✏️ 自訂數量] [❌ 取消]
```
> Default price shown. Cancel returns to main menu immediately.

### Payment Method
```
[💵 現金] [📱 轉數快] [🚇 八達通]
[💬 備註]
---
[✅ 確認收款] [❌ 取消]
```

## Tech Stack
- Python 3.11+
- python-telegram-bot (polling)
- openpyxl (Excel export)
- No database (JSON file storage)

## File Structure
```
telegram-pos-bot/
├── bot.py              # Main entry point
├── handlers/           # Message/callback handlers
│   ├── __init__.py
│   ├── menu.py        # Main menu
│   ├── order.py       # Order flow
│   └── export.py      # Excel export
├── models/
│   ├── __init__.py
│   ├── product.py    # Product model
│   └── order.py      # Order model
├── utils/
│   ├── __init__.py
│   ├── storage.py    # JSON persistence
│   └── excel.py      # Excel export
└── config.py          # Configuration
```

## Bot Commands
- `/start` — 開店，顯示主菜單
- `/new` — 新訂單
- `/export` — 匯出今日 Excel
- `/summary` — 今日總結
- `/cancel` — 取消當前訂單