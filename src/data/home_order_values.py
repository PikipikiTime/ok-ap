"""Home order value: only the orders that are not worth refreshing or crafting.

Data comes from the promilia.wiki home order catalog (553 orders merged into 174
title/tier rows). Value depends on the demanded item together with the order
tier: 迷你狼神石俑 is only not recommended for advanced orders, so ordinary order
1000001 (7 迷你狼神石俑) must still be submitted. Advanced orders gain or lose
their recommendation with the star-sense level, but which of them are not
recommended does not change with the level, so only those items are kept here.
"""

from src.data.home_orders import BACKPACK_ITEMS, ORDER_DEMANDS

# 不推荐做：普通单的空铁矿，中级单的空铁锭与木炭，高级单的迷你狼神石俑与铁艺花园雕塑。
_NOT_RECOMMENDED = {
    1: ("空铁矿",),
    2: ("空铁锭", "木炭"),
    3: ("迷你狼神石俑", "铁艺花园雕塑"),
}
_CRAFTED_TIERS = (2, 3)


def _items(names):
    return frozenset(key for key, item in BACKPACK_ITEMS.items() if item.name in names)


AVOID_ORDER_ITEMS: dict[int, frozenset[int]] = {tier: _items(names) for tier, names in _NOT_RECOMMENDED.items()}


def is_avoid_order(item: int, tier: int) -> bool:
    """The item makes this tier's order a bad deal: neither refresh nor craft it."""
    return item in AVOID_ORDER_ITEMS.get(tier, frozenset())


def is_avoid_crafted_order(item: int, quantity: int) -> bool:
    """普通单以外的订单读取后不带档位，用需求表反查物品是否属于该档的避让项。"""
    return any(
        item in AVOID_ORDER_ITEMS[tier] and item in ORDER_DEMANDS.get((tier, quantity), ()) for tier in _CRAFTED_TIERS
    )
