"""Keep configurable low-value home orders out of the refresh and production plan."""

import unittest
from unittest.mock import Mock, patch

import numpy as np

from src.data.home_order_values import is_avoid_crafted_order, is_avoid_order
from src.data.home_orders import BACKPACK_ITEMS
from src.data.home_tabs import Order
from src.home.orders.board import BoardScan, OrderBoard
from src.image.home_order_board import Card
from src.tasks.daily.home_config import HomeSettings


class OrderValueTests(unittest.TestCase):
    def test_default_skip_list_is_loaded_from_config(self):
        settings = HomeSettings.read({})
        self.assertEqual(
            {BACKPACK_ITEMS[item].name for items in settings.skip_orders.values() for item in items},
            {"空铁矿", "黄玉", "蓝晶", "空铁锭", "木炭", "迷你狼神石俑", "铁艺花园雕塑"},
        )
        self.assertTrue(is_avoid_order(303007, 1, settings.skip_orders))
        self.assertTrue(is_avoid_order(353007, 1, settings.skip_orders))
        self.assertTrue(is_avoid_order(353012, 1, settings.skip_orders))
        self.assertFalse(is_avoid_order(303007, 2, settings.skip_orders))
        self.assertFalse(is_avoid_order(301000, 1, settings.skip_orders))

    def test_advanced_only_item_does_not_block_an_ordinary_order(self):
        settings = HomeSettings.read({})
        # 普通单 1000001 需要 7 个迷你狼神石俑，只有高级单不推荐这个物品。
        self.assertFalse(is_avoid_order(1200002, 1, settings.skip_orders))
        self.assertTrue(is_avoid_order(1200002, 3, settings.skip_orders))
        # 读取后的订单不带档位，按需求表反查：迷你狼神石俑与铁艺花园雕塑只在高级单避让。
        self.assertTrue(is_avoid_crafted_order(1200002, 20, settings.skip_orders))
        self.assertTrue(is_avoid_crafted_order(1200008, 38, settings.skip_orders))
        self.assertFalse(is_avoid_crafted_order(303007, 100, settings.skip_orders))

    def test_skip_list_is_user_configurable(self):
        settings = HomeSettings.read({"跳过订单": [{"tier": 2, "item": 353005}]})
        self.assertEqual(settings.skip_orders, {2: frozenset({353005})})
        self.assertFalse(is_avoid_order(303007, 1, settings.skip_orders))
        self.assertTrue(is_avoid_order(353005, 2, settings.skip_orders))

    def test_skip_list_rejects_an_item_from_another_tier(self):
        with self.assertRaises(ValueError):
            HomeSettings.read({"跳过订单": [{"tier": 3, "item": 303007}]})


class OrdinarySkipTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skip_orders = HomeSettings.read({}).skip_orders

    def test_unrecommended_ordinary_order_is_never_refreshed_or_delivered(self):
        task = Mock()
        frame = np.zeros((1080, 1920, 3), np.uint8)
        cards = [Card(793, 324, 1, False)]
        board = OrderBoard(task, skip_orders=self.skip_orders)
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
        board = OrderBoard(task, skip_orders=self.skip_orders)
        board._read_count = Mock(return_value=1)
        board._row = Mock(return_value=(frame, cards))
        board._submit = Mock(return_value=(True, None))
        with patch("src.home.orders.board.identified_item", return_value=1200002):
            self.assertEqual(board.scan(ordinary=True), BoardScan([], 1))
        board._submit.assert_called_once()
        task.log_info.assert_not_called()

    def test_configured_skip_list_controls_board_behavior(self):
        task = Mock()
        frame = np.zeros((1080, 1920, 3), np.uint8)
        cards = [Card(793, 324, 1, True)]
        board = OrderBoard(task, skip_orders={})
        board._read_count = Mock(return_value=1)
        board._row = Mock(return_value=(frame, cards))
        board._submit = Mock(return_value=(True, None))
        with patch("src.home.orders.board.identified_item", return_value=303007):
            self.assertEqual(board.scan(ordinary=True), BoardScan([], 1))
        board._submit.assert_called_once()

    def test_refreshed_avoided_order_is_neither_submitted_nor_refreshed_again(self):
        task = Mock()
        task.loop = Mock(return_value=iter([np.zeros((1080, 1920, 3), np.uint8)] * 40))
        clock = iter(range(100))
        task.active_time = Mock(side_effect=lambda: next(clock) * 0.5)
        task._ui_page_appear_in_frame = Mock(return_value=True)
        frame = np.zeros((1080, 1920, 3), np.uint8)
        cards = [Card(793, 324, 1, False)]
        board = OrderBoard(task, skip_orders=self.skip_orders)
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
        board = OrderBoard(task, skip_orders=self.skip_orders)
        board._read_count = Mock(return_value=2)
        board._row = Mock(return_value=(frame, cards))
        board._refresh_until_ready = Mock(side_effect=[None, True])
        board._submit = Mock(return_value=(True, None))
        with patch("src.home.orders.board.identified_item", return_value=301000):
            self.assertEqual(board.scan(ordinary=True, refresh_ordinary=True), BoardScan([], 1))
        self.assertEqual(board._refresh_until_ready.call_count, 2)
        board._submit.assert_called_once()

    def test_refresh_skipped_option_replaces_a_skipped_order(self):
        task = Mock()
        frame = np.zeros((1080, 1920, 3), np.uint8)
        cards = [Card(793, 324, 1, False)]
        replaced = [Card(793, 324, 1, True)]
        board = OrderBoard(task, skip_orders=self.skip_orders, refresh_skipped=True)
        board._read_count = Mock(return_value=1)
        board._row = Mock(side_effect=[(frame, cards), (frame, replaced)])
        board._refresh_card_once = Mock(return_value=True)
        board._submit = Mock(return_value=(True, None))
        with patch("src.home.orders.board.identified_item", side_effect=[303007, 301000, 301000]):
            self.assertEqual(board.scan(ordinary=True), BoardScan([], 1))
        board._refresh_card_once.assert_called_once()
        board._submit.assert_called_once()

    def test_refresh_skipped_option_replaces_an_advanced_order(self):
        task = Mock()
        frame = np.zeros((1080, 1920, 3), np.uint8)
        card = Card(793, 324, 3, True)
        replaced = Card(793, 324, 3, True)
        old_order = Order(1200002, 20)
        new_order = Order(1200007, 73)
        board = OrderBoard(task, skip_orders=self.skip_orders, refresh_skipped=True)
        board._read_count = Mock(return_value=1)
        board._row = Mock(side_effect=[(frame, [card]), (frame, [replaced])])
        board._orders_with_cards = Mock(
            side_effect=[[(card, old_order)], [(replaced, new_order)], [(replaced, new_order)]]
        )
        board._refresh_card_once = Mock(return_value=True)
        self.assertEqual(board.scan(), BoardScan([new_order], 0))
        board._refresh_card_once.assert_called_once()

    def test_non_ordinary_scan_does_not_refresh_skipped_ordinary_orders(self):
        task = Mock()
        frame = np.zeros((1080, 1920, 3), np.uint8)
        cards = [Card(793, 324, 1, True)]
        board = OrderBoard(task, skip_orders=self.skip_orders, refresh_skipped=True)
        board._read_count = Mock(return_value=1)
        board._row = Mock(return_value=(frame, cards))
        board._refresh_card_once = Mock()
        with patch("src.home.orders.board.identified_item", return_value=303007):
            self.assertEqual(board.scan(), BoardScan([], 0))
        board._refresh_card_once.assert_not_called()

    def test_refresh_card_retries_a_swallowed_click_then_confirms_count_drop(self):
        task = Mock()
        frame = np.zeros((1080, 1920, 3), np.uint8)
        card = Card(793, 324, 1, True)
        target = Card(793, 324, 1, True)
        board = OrderBoard(task, refresh_skipped=True)
        board._target = Mock(return_value=target)
        board._refresh_count = Mock(side_effect=[5, 5, 5, 4])
        task._ui_page_appear_in_frame = Mock(return_value=True)
        task.active_time = Mock(side_effect=[0.0, 2.0])
        task.loop.return_value = [frame, frame, frame]
        with patch.object(Card, "can_refresh", return_value=True):
            self.assertTrue(board._refresh_card_once(frame, card))
        self.assertEqual(task.click.call_count, 2)

    def test_refresh_card_returns_unknown_when_click_cannot_be_confirmed(self):
        task = Mock()
        frame = np.zeros((1080, 1920, 3), np.uint8)
        card = Card(793, 324, 1, False)
        target = Card(793, 324, 1, False)
        board = OrderBoard(task, refresh_skipped=True)
        board._target = Mock(return_value=target)
        board._refresh_count = Mock(side_effect=[5, *([5] * 30)])
        task._ui_page_appear_in_frame = Mock(return_value=True)
        task.active_time = Mock(return_value=0.0)
        task.loop.return_value = [frame] * 30
        with patch.object(Card, "can_refresh", return_value=True):
            self.assertIsNone(board._refresh_card_once(frame, card))
        self.assertEqual(task.click.call_count, 1)
