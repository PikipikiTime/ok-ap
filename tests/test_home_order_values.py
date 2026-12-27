"""Keep low-value home orders out of both the refresh and the production plan."""

import unittest
from unittest.mock import Mock, patch

import numpy as np

from src.data.home_order_values import AVOID_ORDER_ITEMS, is_avoid_crafted_order, is_avoid_order
from src.data.home_orders import BACKPACK_ITEMS
from src.home.orders.board import BoardScan, OrderBoard
from src.image.home_order_board import Card


class OrderValueTests(unittest.TestCase):
    def test_only_the_catalogued_low_value_items_are_skipped(self):
        self.assertEqual(
            {BACKPACK_ITEMS[item].name for items in AVOID_ORDER_ITEMS.values() for item in items},
            {"空铁矿", "空铁锭", "木炭", "迷你狼神石俑", "铁艺花园雕塑"},
        )
        self.assertTrue(is_avoid_order(303007, 1))
        self.assertFalse(is_avoid_order(303007, 2))
        self.assertFalse(is_avoid_order(301000, 1))

    def test_advanced_only_item_does_not_block_an_ordinary_order(self):
        # 普通单 1000001 需要 7 个迷你狼神石俑，只有高级单不推荐这个物品。
        self.assertFalse(is_avoid_order(1200002, 1))
        self.assertTrue(is_avoid_order(1200002, 3))
        # 读取后的订单不带档位，按需求表反查：迷你狼神石俑与铁艺花园雕塑只在高级单避让。
        self.assertTrue(is_avoid_crafted_order(1200002, 20))
        self.assertTrue(is_avoid_crafted_order(1200008, 38))
        self.assertFalse(is_avoid_crafted_order(303007, 100))


class OrdinarySkipTests(unittest.TestCase):
    def test_unrecommended_ordinary_order_is_never_refreshed_or_delivered(self):
        task = Mock()
        frame = np.zeros((1080, 1920, 3), np.uint8)
        cards = [Card(793, 324, 1, False)]
        board = OrderBoard(task)
        board._read_count = Mock(return_value=1)
        board._row = Mock(return_value=(frame, cards))
        with patch("src.home.orders.board.identified_item", return_value=303007):
            self.assertEqual(board.scan(ordinary=True, refresh_ordinary=True), BoardScan([], 0))
        task.click.assert_not_called()
        task.log_info.assert_called_once()

    def test_ordinary_order_demanding_an_advanced_item_is_still_submitted(self):
        task = Mock()
        frame = np.zeros((1080, 1920, 3), np.uint8)
        cards = [Card(793, 324, 1, True)]
        board = OrderBoard(task)
        board._read_count = Mock(return_value=1)
        board._row = Mock(return_value=(frame, cards))
        board._submit = Mock(return_value=(True, None))
        with patch("src.home.orders.board.identified_item", return_value=1200002):
            self.assertEqual(board.scan(ordinary=True), BoardScan([], 1))
        board._submit.assert_called_once()
        task.log_info.assert_not_called()

    def test_refreshed_avoided_order_is_neither_submitted_nor_refreshed_again(self):
        task = Mock()
        task.loop = Mock(return_value=iter([np.zeros((1080, 1920, 3), np.uint8)] * 40))
        clock = iter(range(100))
        task.active_time = Mock(side_effect=lambda: next(clock) * 0.5)
        task._ui_page_appear_in_frame = Mock(return_value=True)
        frame = np.zeros((1080, 1920, 3), np.uint8)
        cards = [Card(793, 324, 1, False)]
        board = OrderBoard(task)
        board._read_count = Mock(return_value=1)
        board._row = Mock(return_value=(frame, cards))
        board._count = Mock(return_value=1)
        refreshed = {"done": False}
        board._refresh_count = Mock(side_effect=lambda _: 4 if refreshed["done"] else 5)
        board._submit = Mock(return_value=(True, None))
        board._target = Mock(side_effect=lambda _, card: Card(card.x, card.y, 1, True) if refreshed["done"] else card)
        task.click = Mock(side_effect=lambda *_: refreshed.update(done=True))
        with (
            patch("src.home.orders.board.identified_item", side_effect=[1200002, 303007]),
            patch.object(Card, "can_refresh", return_value=True),
        ):
            self.assertEqual(board.scan(ordinary=True, refresh_ordinary=True), BoardScan([], 0))
        # 只点了一次刷新按钮：刷出空铁矿后不再刷新，也不提交。
        self.assertEqual(task.click.call_count, 1)
        board._submit.assert_not_called()
        task.log_info.assert_called_once()

    def test_skipped_avoided_order_does_not_stop_other_refreshes(self):
        task = Mock()
        frame = np.zeros((1080, 1920, 3), np.uint8)
        cards = [Card(793, 324, 1, False), Card(950, 324, 1, False)]
        board = OrderBoard(task)
        board._read_count = Mock(return_value=2)
        board._row = Mock(return_value=(frame, cards))
        board._refresh_until_ready = Mock(side_effect=[None, True])
        board._submit = Mock(return_value=(True, None))
        with patch("src.home.orders.board.identified_item", return_value=301000):
            self.assertEqual(board.scan(ordinary=True, refresh_ordinary=True), BoardScan([], 1))
        self.assertEqual(board._refresh_until_ready.call_count, 2)
        board._submit.assert_called_once()
