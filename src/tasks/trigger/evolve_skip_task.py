"""自动跳过奇波进化动画：右上角固定位置的「跳过」按钮出现时自动点击。

按钮是纯图标（双箭头圆形），没有可 OCR 的文字。为了避免在普通画面上
误点右上角，使用两层判断：

1. **场景判断**：进化动画全屏是高饱和紫色（BGR 通道特征），普通世界画面
   与 UI 列表都达不到该占比
2. **按钮判断**：右上角固定区域内存在高亮白色像素（按钮本体）

两层同时满足才点击，并保留冷却，避免动画切换瞬间连点。
"""

import time

import numpy as np
from ok import Logger, TriggerTask

from src.core.base_game_task import BaseGameTask
from src.icons import Icons

logger = Logger.get_logger(__name__)

# 右上角「跳过」按钮的屏幕相对区域（比例，按画面自动缩放）
SKIP_BOX = (0.95, 0.01, 1.00, 0.08)

# 场景：进化动画的紫色背景。帧是 OpenCV 的 BGR。
SAMPLE_STEP = 12                     # 降采样步长，降低计算量
# 实测 1912x1080 进化动画截图紫色占比 0.46，留出余量后取 0.35；
# 普通世界画面与 UI 列表远低于该值，不会进入点击流程。
PURPLE_MIN_RATIO = 0.35
PURPLE_B_MIN, PURPLE_B_MAX = 100, 225
PURPLE_G_MAX = 110
PURPLE_R_MIN, PURPLE_R_MAX = 45, 150

# 按钮：白色像素占比阈值。实测同一截图按钮区域仅 0.009，
# 这里只作为「区域不是全黑」的最低校验，区分场景主要靠上面的紫色判断。
WHITE_RATIO = 0.004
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

    @staticmethod
    def _purple_ratio(frame) -> float:
        sample = frame[::SAMPLE_STEP, ::SAMPLE_STEP, :3].astype(np.int16)
        b = sample[:, :, 0]
        g = sample[:, :, 1]
        r = sample[:, :, 2]
        purple = (
            (b > PURPLE_B_MIN) & (b < PURPLE_B_MAX)
            & (g < PURPLE_G_MAX)
            & (r > PURPLE_R_MIN) & (r < PURPLE_R_MAX)
        )
        return float(purple.mean())

    @staticmethod
    def _white_ratio(frame, box) -> float:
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
        # 先判断场景，普通画面直接跳过，避免误点右上角
        if self._purple_ratio(frame) < PURPLE_MIN_RATIO:
            return
        box = self.box_of_screen(*SKIP_BOX)
        if self._white_ratio(frame, box) < WHITE_RATIO:
            return
        logger.info("检测到进化动画跳过按钮，点击跳过")
        # 传 Box 给 click，内部会点击框中心；不能传 box.center() 元组，
        # click 的第一个参数只接受 int / Box / List[Box]。
        self.click(box)
        self._last_click = now
