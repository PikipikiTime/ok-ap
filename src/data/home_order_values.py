"""Order-value skip checks shared by the board and the home daily task."""

from collections.abc import Mapping

from src.data.home_orders import ORDER_DEMANDS

CRAFTED_TIERS = (2, 3)


def is_avoid_order(item: int, tier: int, skip_orders: Mapping[int, frozenset[int]]) -> bool:
    """The configured skip list excludes this demanded item for the order tier."""
    return item in skip_orders.get(tier, frozenset())


def is_avoid_crafted_order(item: int, quantity: int, skip_orders: Mapping[int, frozenset[int]]) -> bool:
    """普通单以外的订单读取后不带档位，用需求表反查物品是否属于该档的避让项。"""
    return any(
        item in skip_orders.get(tier, frozenset()) and item in ORDER_DEMANDS.get((tier, quantity), ())
        for tier in CRAFTED_TIERS
    )
