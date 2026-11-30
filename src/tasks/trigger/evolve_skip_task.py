"""自动跳过奇波进化动画：右上角固定位置的「跳过」按钮出现时自动点击。

按钮是纯图标（双箭头圆形），没有可 OCR 的文字，因此用两项判断：
1. 区域固定（右上角比例坐标）
2. 区域内存在高亮白色像素（按钮本体），避免在普通游戏画面里误点右上角

点击命中后进入冷却，避免动画切换瞬间连续点击。
"""

import time

import numpy as np
from ok import Logger, TriggerTask

from src.core.base_game_task import BaseGameTask
from src.icons import Icons

logger = Logger.get_logger(__name__)

# 右上角「跳过」按钮的屏幕相对区域（比例，按画面自动缩放）
SKIP_BOX = (0.95, 0.01, 1.00, 0.08)
# 白色像素占比阈值：进化动画的按钮是高亮白圆，普通画面很难达到
WHITE_RATIO = 0.03
WHITE_LEVEL = 200
# 点击后的冷却时间（秒），避免动画切换时连点
CLICK_COOLDOWN = 2.0


class EvolveSkipTask(BaseGameTask, TriggerTask):
    """检测到奇波进化动画右上角「跳过」按钮时自动点击。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = self.tr("自动跳过进化动画")
        self.description = self.tr("检测到奇波进化动画右上角的跳过按钮时自动点击。")
        self.icon = Icons.Trigger
        self.trigger_interval = 0.2
        self._last_click = 0.0

    def _white_ratio(self, frame, box) -> float:
        region = frame[box.y:box.y + box.height, box.x:box.x + box.width]
        if region is None or region.size == 0:
            return 0.0
        white = np.all(region[:, :, :3] > WHITE_LEVEL, axis=2)
        return float(white.mean())

    def run(self):
        frame = self.executor.nullable_frame()
        if frame is None:
            return
        now = time.monotonic()
        if now - self._last_click < CLICK_COOLDOWN:
            return
        box = self.box_of_screen(*SKIP_BOX)
        if self._white_ratio(frame, box) < WHITE_RATIO:
            return
        logger.info("检测到进化动画跳过按钮，点击跳过")
        # 传 Box 给 click，内部会点击框中心；不能传 box.center() 元组，
        # click 的第一个参数只接受 int / Box / List[Box]。
        self.click(box)
        self._last_click = now
