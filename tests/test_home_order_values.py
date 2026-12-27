"""Keep low-value home orders out of both the refresh and the production plan."""

import unittest
from unittest.mock import Mock, patch

import numpy as np

from src.data.home_order_values import AVOID_ORDER_ITEMS, is_avoid_order
from src.data.home_orders import BACKPACK_ITEMS
from src.home.orders.board import BoardScan, OrderBoard
from src.image.home_order_board import Card


class OrderValueTests(unittest.TestCase):
    def test_only_the_catalogued_low_value_items_are_skipped(self):
        self.assertEqual(
            {BACKPACK_ITEMS[item].name for item in AVOID_ORDER_ITEMS},
            {"空铁矿", "空铁锭", "木炭", "迷你狼神石俑", "铁艺花园雕塑"},
        )
        self.assertTrue(is_avoid_order(303007))
        self.assertFalse(is_avoid_order(301000))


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
