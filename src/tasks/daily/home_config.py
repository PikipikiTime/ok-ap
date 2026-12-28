"""家园每日界面与任务共用的配置和一次运行的参数快照。"""

from dataclasses import dataclass

from src.data.home_orders import (
    BACKPACK_ITEMS,
    FOOD_PRIORITIES,
    ORDER_DEMANDS,
    ORDINARY_ORDER_ITEMS,
    SELLABLE_RECIPES,
    TERMINAL_RECIPES,
)
from src.data.home_recipe_ids import RECIPE_IDS
from src.data.home_seeds import DEFAULT_CROP_RATIOS, SHOP_SEEDS, SeedKind
from src.home.market import MINUTES_PER_DAY
from src.home.terminal import MAX_QUANTITY


def _high_priority(name: str) -> int:
    return next(
        k for k, p in FOOD_PRIORITIES.items() if p == "high" and TERMINAL_RECIPES[k].recipe_id == RECIPE_IDS[name]
    )


_ORDER_ITEMS_BY_TIER = {
    1: ORDINARY_ORDER_ITEMS,
    **{
        tier: frozenset(
            item for (demand_tier, _), items in ORDER_DEMANDS.items() if demand_tier == tier for item in items
        )
        for tier in (2, 3)
    },
}


HOME_DEFAULTS: dict = {
    "自动买种子": False,
    **dict.fromkeys(SHOP_SEEDS, 1000),
    "调整耕作小屋": False,
    "产物比例": DEFAULT_CROP_RATIOS.copy(),
    "家园订单": False,
    "提交普通订单": False,
    "刷新材料不足订单": False,
    "跳过订单": [
        {"tier": 1, "item": 303007},
        {"tier": 1, "item": 353007},
        {"tier": 1, "item": 353012},
        {"tier": 2, "item": 353005},
        {"tier": 2, "item": 350006},
        {"tier": 3, "item": 1200002},
        {"tier": 3, "item": 1200008},
    ],
    "刷新跳过订单": False,
    "使用元素石炉转换": False,
    "制作与出售": False,
    "制作清单": [{"item": _high_priority(name), "reserve": 0} for name in ("warming_stew", "wheat_and_thigh_layers")],
    "仅涨价时出售": True,
    "定时收菜出售": True,
    "提前出售分钟数": 30,
    "等待回访时关闭游戏": False,
    "关闭游戏等待分钟数": 30,
}


def _quantity(value) -> int:
    if type(value) is not int or not 0 <= value <= MAX_QUANTITY:
        raise ValueError(f"Invalid home quantity: {value!r}")
    return value


def _skip_orders(rows) -> dict[int, frozenset[int]]:
    if type(rows) is not list:
        raise ValueError(f"Invalid skipped orders: {rows!r}")
    grouped: dict[int, set[int]] = {}
    for row in rows:
        if type(row) is not dict:
            raise ValueError(f"Invalid skipped order: {row!r}")
        tier = row.get("tier")
        item = row.get("item")
        if type(tier) is not int or tier not in _ORDER_ITEMS_BY_TIER:
            raise ValueError(f"Invalid skipped order tier: {tier!r}")
        if type(item) is not int or item not in BACKPACK_ITEMS or item not in _ORDER_ITEMS_BY_TIER[tier]:
            raise ValueError(f"Invalid skipped order item: {item!r}")
        grouped.setdefault(tier, set()).add(item)
    return {tier: frozenset(items) for tier, items in grouped.items()}


@dataclass(frozen=True, slots=True)
class HomeSettings:
    limits: dict[str, int]
    ratios: dict[SeedKind, int]
    orders: bool
    ordinary: bool
    refresh_ordinary: bool
    skip_orders: dict[int, frozenset[int]]
    refresh_skipped: bool
    kiln: bool
    crafts: tuple[tuple[int, int], ...]
    policy: str
    minutes_before_reset: int | None
    close_game_after_minutes: int | None = None

    @classmethod
    def read(cls, config):
        values: dict = {**HOME_DEFAULTS, **(config or {})}
        for key, default in HOME_DEFAULTS.items():
            if type(values[key]) is not type(default):
                raise ValueError(f"Invalid home setting: {key}")

        ratios = {}
        if values["调整耕作小屋"]:
            for name in DEFAULT_CROP_RATIOS:
                if ratio := _quantity(values["产物比例"].get(name, 0)):
                    ratios[SHOP_SEEDS[f"{name}种子"]] = ratio
        limits = {name: _quantity(values[name]) for name in SHOP_SEEDS} if values["自动买种子"] else {}
        crafts = {}
        if values["制作与出售"]:
            for row in values["制作清单"]:
                item = row["item"]
                if type(item) is not int or item not in SELLABLE_RECIPES or item in crafts:
                    raise ValueError(f"Invalid daily craft: {item!r}")
                crafts[item] = _quantity(row["reserve"])
        minutes = None
        if crafts and values["定时收菜出售"]:
            minutes = values["提前出售分钟数"]
            if not 1 <= minutes <= MINUTES_PER_DAY:
                raise ValueError("Invalid daily sale lead time")
        close_minutes = None
        if values["等待回访时关闭游戏"]:
            close_minutes = values["关闭游戏等待分钟数"]
            if not 1 <= close_minutes <= MINUTES_PER_DAY:
                raise ValueError("Invalid close game wait time")
            if not (values["家园订单"] or crafts):
                close_minutes = None
        return cls(
            limits,
            ratios,
            values["家园订单"],
            values["提交普通订单"],
            values["提交普通订单"] and values["刷新材料不足订单"],
            _skip_orders(values["跳过订单"]),
            values["刷新跳过订单"],
            values["使用元素石炉转换"],
            tuple(crafts.items()),
            "increased" if values["仅涨价时出售"] else "always",
            minutes,
            close_minutes,
        )
