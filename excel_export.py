import os
from datetime import datetime, date
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter
import storage

def export_to_excel(d: date = None) -> str:
    orders = storage.load_orders(d)
    d = d or date.today()

    wb = Workbook()
    ws = wb.active
    ws.title = f"POS {d.isoformat()}"

    # Header style
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_align = Alignment(horizontal="center", vertical="center")
    thin = Side(style="thin")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    headers = ["時間", "訂單號", "產品", "數量", "單價", "金額", "付款方式", "備註"]
    ws.append(headers)
    for col, _ in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_align
        cell.border = border

    # Data
    for order in orders:
        created = datetime.fromisoformat(order["created_at"]).strftime("%H:%M:%S")
        for item in order.get("items", []):
            row = [
                created,
                order["order_id"],
                item["name"],
                item["qty"],
                item["price"],
                item["total"],
                order.get("payment_method", ""),
                order.get("note", ""),
            ]
            ws.append(row)

    # Totals
    total_row = ws.max_row + 2
    ws.cell(row=total_row, column=5, value="今日總額:")
    ws.cell(row=total_row, column=6, value=sum(o["total"] for o in orders))
    ws.cell(row=total_row, column=5).font = Font(bold=True)
    ws.cell(row=total_row, column=6).font = Font(bold=True)

    # Summary by product
    summary_row = total_row + 2
    ws.cell(row=summary_row, column=1, value="產品分類總結")
    ws.cell(row=summary_row, column=1).font = Font(bold=True)
    summary_row += 1

    product_totals = {}
    for order in orders:
        for item in order.get("items", []):
            key = item["name"]
            product_totals[key] = product_totals.get(key, 0) + item["total"]

    for name, total in sorted(product_totals.items(), key=lambda x: -x[1]):
        ws.append(["", "", name, "", "", total])
        summary_row += 1

    # Auto width
    for col in range(1, 9):
        ws.column_dimensions[get_column_letter(col)].width = 18

    path = os.path.join(
        os.path.expanduser("~/.hermes/cron/output/pos_bot"),
        f"pos_orders_{d.isoformat()}.xlsx",
    )
    os.makedirs(os.path.dirname(path), exist_ok=True)
    wb.save(path)
    return path