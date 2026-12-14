"""Sample domain models."""

from dataclasses import dataclass


@dataclass
class OrderLine:
    sku: str
    quantity: int


@dataclass
class Order:
    customer: str
    lines: list[OrderLine]
