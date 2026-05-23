from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

@dataclass
class LineItem:
    product_id: str
    name: str
    price: int
    qty: int = 1

    @property
    def total(self) -> int:
        return self.price * self.qty

    def to_dict(self) -> dict:
        return {
            "product_id": self.product_id,
            "name": self.name,
            "price": self.price,
            "qty": self.qty,
            "total": self.total,
        }

@dataclass
class Order:
    order_id: str
    items: list[LineItem] = field(default_factory=list)
    payment_method: Optional[str] = None
    note: str = ""
    created_at: datetime = field(default_factory=datetime.now)
    confirmed: bool = False

    @property
    def total(self) -> int:
        return sum(item.total for item in self.items)

    def to_dict(self) -> dict:
        return {
            "order_id": self.order_id,
            "items": [item.to_dict() for item in self.items],
            "payment_method": self.payment_method,
            "note": self.note,
            "created_at": self.created_at.isoformat(),
            "confirmed": self.confirmed,
            "total": self.total,
        }