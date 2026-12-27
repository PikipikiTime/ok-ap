"""Home order value: only the orders that are not worth refreshing or crafting.

Data comes from the promilia.wiki home order catalog (553 orders merged into 174
title/tier rows). Ordinary and intermediate orders are judged by the demanded
item. Advanced orders gain or lose their recommendation with the star-sense
level, but which of them are not recommended does not change with the level, so
only those items are kept here.
"""

from src.data.home_orders import BACKPACK_ITEMS

# 不推荐做：普通单的空铁矿，中级单的空铁锭与木炭，高级单的迷你狼神石俑与铁艺花园雕塑。
_NOT_RECOMMENDED = ("空铁矿", "空铁锭", "木炭", "迷你狼神石俑", "铁艺花园雕塑")

AVOID_ORDER_ITEMS: frozenset[int] = frozenset(
    key for key, item in BACKPACK_ITEMS.items() if item.name in _NOT_RECOMMENDED
)


def is_avoid_order(item: int) -> bool:
    """The demanded item makes the order a bad deal: neither refresh nor craft it."""
    return item in AVOID_ORDER_ITEMS
