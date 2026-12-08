# -*- coding: utf-8 -*-
"""
# --------------------------------------------------------
# @Author : Pan
# @E-mail : 
# @Date   : 2026-06-05
# @Brief  : SAM2 视频目标分割跟踪测试脚本
# --------------------------------------------------------
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2
import numpy as np
from services.sam2_engine import get_sam_engine, get_available_models


class SAM2VideoTracker:
    def __init__(self, video_path: str, model_name: str = "sam2_hiera_large-r20240801"):
        self.video_path = video_path
        self.cap = cv2.VideoCapture(video_path)
        if not self.cap.isOpened():
            raise FileNotFoundError(f"无法打开视频: {video_path}")

        self.fps = self.cap.get(cv2.CAP_PROP_FPS)
        self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.frame_w = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.frame_h = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        print(f"视频: {self.frame_w}x{self.frame_h}, {self.fps:.1f} FPS, {self.total_frames} 帧")

        # SAM 引擎
        self.engine = get_sam_engine()
        self.engine.load_model(model_name)
        print(f"模型: {self.engine.model_name} (类型: {self.engine.model_type})")

        # 读取首帧
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        ret, first_frame = self.cap.read()
        if not ret:
            raise RuntimeError("无法读取视频首帧")
        self.orig_first_frame = first_frame.copy()
        self.display_img = self.orig_first_frame.copy()

        # 状态
        self.state = "prompting"  # prompting | playing | paused
        self.frame_idx = 0

        # 用户标注
        self.draw_start = None  # (x, y) 拖拽起点
        self.draw_end = None  # (x, y) 拖拽终点
        self.drawing = False  # 是否正在拖拽
        self.rect = None  # 已确认的矩形 (x1,y1,x2,y2)
        self.click_points = []  # 已点击的点 [(x, y), ...]
        self.input_mode = None  # "rect" | "point"

        # 分割结果
        self.mask = None  # 当前帧的分割 mask (H, W) float32
        self.mask_overlay = None  # mask 彩色叠加图
        self.prev_mask = None  # 上一帧的 mask，用于传播

        # 当前帧原始图像
        self.curr_frame = self.orig_first_frame.copy()

    # ═══════════════════════════════════════════════════
    #  绘制
    # ═══════════════════════════════════════════════════

    def _build_display(self):
        """构建当前显示图像"""
        img = self.curr_frame.copy()

        # 叠加 mask
        if self.mask_overlay is not None:
            img = cv2.addWeighted(img, 0.6, self.mask_overlay, 0.4, 0)

        # 绘制已确认的矩形
        if self.rect is not None:
            x1, y1, x2, y2 = self.rect
            cv2.rectangle(img, (x1, y1), (x2, y2), (0, 255, 0), 2)

        # 绘制点击点
        for i, (x, y) in enumerate(self.click_points):
            color = (0, 0, 255)
            cv2.circle(img, (x, y), 5, color, -1)
            cv2.putText(img, str(i + 1), (x + 10, y - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

        # 绘制拖拽中的矩形
        if self.drawing and self.draw_start is not None and self.draw_end is not None:
            x1, y1 = self.draw_start
            x2, y2 = self.draw_end
            cv2.rectangle(img, (x1, y1), (x2, y2), (255, 255, 0), 1)

        # 状态信息
        status_text = f"[{self.state.upper()}] 帧: {self.frame_idx}/{self.total_frames}"
        cv2.putText(img, status_text, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)

        if self.state == "prompting":
            hint = "L-click:点/拖拽矩形 | Delete:清除 | Enter:播放"
            cv2.putText(img, hint, (10, self.frame_h - 15),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1)
        elif self.state == "paused":
            hint = "Enter:播放 | Delete:重新标注 | ESC:退出"
            cv2.putText(img, hint, (10, self.frame_h - 15),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1)
        else:
            hint = "Enter:暂停 | ESC:退出"
            cv2.putText(img, hint, (10, self.frame_h - 15),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1)

        self.display_img = img

    # ═══════════════════════════════════════════════════
    #  鼠标回调
    # ═══════════════════════════════════════════════════

    def _mouse_callback(self, event, x, y, flags, param):
        if self.state != "prompting":
            return

        if event == cv2.EVENT_LBUTTONDOWN:
            self.drawing = True
            self.draw_start = (x, y)
            self.draw_end = (x, y)
            self.rect = None
            self.click_points = []
            self.input_mode = None

        elif event == cv2.EVENT_MOUSEMOVE and self.drawing:
            self.draw_end = (x, y)
            self._build_display()
            cv2.imshow("SAM2 Video Tracker", self.display_img)

        elif event == cv2.EVENT_LBUTTONUP:
            self.drawing = False
            self.draw_end = (x, y)
            dx = abs(self.draw_end[0] - self.draw_start[0])
            dy = abs(self.draw_end[1] - self.draw_start[1])

            if dx < 5 and dy < 5:
                # 单点点击
                self.input_mode = "point"
                self.click_points = [(x, y)]
                self.rect = None
                print(f"选择点: ({x}, {y})")
            else:
                # 矩形框
                x1 = min(self.draw_start[0], self.draw_end[0])
                y1 = min(self.draw_start[1], self.draw_end[1])
                x2 = max(self.draw_start[0], self.draw_end[0])
                y2 = max(self.draw_start[1], self.draw_end[1])
                self.input_mode = "rect"
                self.rect = (x1, y1, x2, y2)
                self.click_points = []
                print(f"选择矩形: ({x1}, {y1}) → ({x2}, {y2})")

            self._run_sam_on_first_frame()
            self._build_display()
            cv2.imshow("SAM2 Video Tracker", self.display_img)

    # ═══════════════════════════════════════════════════
    #  SAM 推理
    # ═══════════════════════════════════════════════════

    def _build_prompt_points(self):
        """根据用户输入构建 SAM prompt 点列表"""
        if self.input_mode == "point":
            return [{"x": x, "y": y, "label": 1} for x, y in self.click_points]
        elif self.input_mode == "rect":
            x1, y1, x2, y2 = self.rect
            return [
                {"type": "rectangle", "data": [x1, y1, x2, y2]},
            ]
        return []

    def _run_sam_on_first_frame(self):
        """在首帧上运行 SAM"""
        points = self._build_prompt_points()
        if not points:
            return
        result = self.engine.predict(self.orig_first_frame, points)
        timing = result.get("timing", {})
        polygons = result.get("polygons", [])
        print(f"  首帧分割: {len(polygons)} 个多边形 | "
              f"总耗时 {timing.get('total_ms', 0)}ms")

        self._build_mask_overlay(polygons)
        self.prev_mask = self._polygons_to_mask(
            polygons, self.curr_frame.shape[:2]
        )

    def _run_sam_on_frame(self, frame: np.ndarray, use_mask=True) -> bool:
        """在当前帧上运行 SAM 跟踪。
        核心策略: 将上一帧 mask 作为 decoder 的 mask_input 传入，
        利用 SAM2 原生 mask 传播机制实现稳定跟踪。
        """
        if self.prev_mask is None:
            return False

        try:
            embedding = self.engine.encode(frame)
        except Exception as e:
            print(f"  编码失败: {e}")
            return False
        h, w = self.prev_mask.shape
        # 用上一帧 mask 的质心作为正样本点（mask_input 已经是强先验，点只需辅助定位）
        if use_mask:
            ys, xs = np.where(self.prev_mask > 0.5)
            if len(ys) == 0:
                return False
            cx, cy = float(np.mean(xs)), float(np.mean(ys))
            points = [{"x": cx, "y": cy, "label": 1}]
        else:
            # 从上一帧 mask 采样正负点
            positive_pts, negative_pts = self._sample_points_from_mask(self.prev_mask)
            if len(positive_pts) == 0:
                return False
            points = [{"x": x, "y": y, "label": 1} for x, y in positive_pts]
            points += [{"x": x, "y": y, "label": 0} for x, y in negative_pts]
        try:
            masks = self.engine.decode(embedding, points, pre_mask=self.prev_mask)
            # masks = self.engine.decode(embedding, points)
            polygons = self.engine.mask_to_polygons(masks)
        except Exception as e:
            print(f"  解码失败: {e}")
            return False

        self._build_mask_overlay(polygons)
        self.prev_mask = self._polygons_to_mask(polygons, frame.shape[:2])
        return True

    def _sample_points_from_mask(self, mask: np.ndarray, n_positive: int = 5, n_negative: int = 3):
        """从 mask 中采样正/负样本点"""
        h, w = mask.shape
        binary = (mask > 0.5).astype(np.uint8)

        # 正样本：mask 内部随机采样 + 质心
        ys, xs = np.where(binary > 0)
        if len(ys) == 0:
            return [], []

        # 质心
        cx, cy = int(np.mean(xs)), int(np.mean(ys))
        positive_pts = [(cx, cy)]

        # 在 mask 区域随机采样
        if len(ys) > n_positive:
            idxs = np.random.choice(len(ys), n_positive - 1, replace=False)
            for idx in idxs:
                positive_pts.append((int(xs[idx]), int(ys[idx])))

        # 负样本：在 mask 外接矩形边缘采样
        ys_pos, xs_pos = np.where(binary > 0)
        min_x, max_x = xs_pos.min(), xs_pos.max()
        min_y, max_y = ys_pos.min(), ys_pos.max()

        # 膨胀边界取负样本
        margin = 20
        neg_candidates = []
        for _ in range(n_negative * 3):
            side = np.random.randint(0, 4)
            if side == 0:  # top
                ny = max(0, min_y - np.random.randint(5, margin + 5))
                nx = np.random.randint(min_x, max_x + 1)
            elif side == 1:  # bottom
                ny = min(h - 1, max_y + np.random.randint(5, margin + 5))
                nx = np.random.randint(min_x, max_x + 1)
            elif side == 2:  # left
                ny = np.random.randint(min_y, max_y + 1)
                nx = max(0, min_x - np.random.randint(5, margin + 5))
            else:  # right
                ny = np.random.randint(min_y, max_y + 1)
                nx = min(w - 1, max_x + np.random.randint(5, margin + 5))
            if 0 <= ny < h and 0 <= nx < w and binary[ny, nx] == 0:
                neg_candidates.append((int(nx), int(ny)))
        negative_pts = neg_candidates[:n_negative]

        return positive_pts, negative_pts

    def _polygons_to_mask(self, polygons: list, shape: tuple) -> np.ndarray:
        """多边形列表转二值 mask"""
        h, w = shape
        mask = np.zeros((h, w), dtype=np.float32)
        for poly in polygons:
            pts = np.array([poly], dtype=np.int32)
            cv2.fillPoly(mask, pts, 1.0)
        return mask

    def _build_mask_overlay(self, polygons: list):
        """构建彩色 mask 叠加图"""
        h, w = self.curr_frame.shape[:2]
        self.mask_overlay = np.zeros((h, w, 3), dtype=np.uint8)
        color = (0, 180, 0)  # 绿色半透明
        for poly in polygons:
            pts = np.array([poly], dtype=np.int32)
            cv2.fillPoly(self.mask_overlay, pts, color)

    # ═══════════════════════════════════════════════════
    #  主循环
    # ═══════════════════════════════════════════════════

    def _reset_prompting(self):
        """重置到首帧标注状态"""
        self.state = "prompting"
        self.frame_idx = 0
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        ret, frame = self.cap.read()
        if ret:
            self.curr_frame = frame.copy()
        self.rect = None
        self.click_points = []
        self.input_mode = None
        self.draw_start = None
        self.draw_end = None
        self.drawing = False
        self.mask = None
        self.mask_overlay = None
        self.prev_mask = None
        self._build_display()
        print("已重置，请重新标注目标")
        cv2.imshow("SAM2 Video Tracker", self.display_img)

    def _toggle_play(self):
        """切换播放/暂停"""
        if self.state == "prompting":
            if self.prev_mask is None:
                print("请先标注目标再播放")
                return
            self.state = "playing"
            print(f"开始播放 (帧 {self.frame_idx})")
        elif self.state == "playing":
            self.state = "paused"
            print(f"暂停 (帧 {self.frame_idx})")
        elif self.state == "paused":
            self.state = "playing"
            print(f"继续播放 (帧 {self.frame_idx})")
        self._build_display()
        cv2.imshow("SAM2 Video Tracker", self.display_img)

    def _next_frame(self):
        """读取下一帧"""
        ret, frame = self.cap.read()
        if not ret:
            return False
        self.frame_idx += 1
        self.curr_frame = frame.copy()
        return True

    def run(self):
        print("\n操作说明:")
        print("  首帧标注模式:")
        print("    鼠标左键点击          - 点击一个点指定目标")
        print("    鼠标左键拖拽          - 绘制矩形框指定目标")
        print("    Delete 键             - 清除标注，重新开始")
        print("    Enter 键              - 确认并开始播放跟踪")
        print("  播放/暂停模式:")
        print("    Enter 键              - 切换 播放/暂停")
        print("    Delete 键             - 停止播放，回到首帧重新标注")
        print("    ESC 键                - 退出程序")
        print("=" * 60)

        cv2.namedWindow("SAM2 Video Tracker", cv2.WINDOW_NORMAL)
        cv2.setMouseCallback("SAM2 Video Tracker", self._mouse_callback)
        self._build_display()
        cv2.imshow("SAM2 Video Tracker", self.display_img)

        while True:
            raw_key = cv2.waitKey(30 if self.state == "playing" else 0)
            if raw_key == -1:  # 超时，无按键
                pass
            else:
                key = raw_key & 0xFF
                if key == 27:  # ESC
                    break
                elif key == 255:  # Delete (Linux opencv 返回 255)
                    self._reset_prompting()
                elif key == 13:  # Enter
                    self._toggle_play()

            # 播放状态：自动推进帧
            if self.state == "playing":
                if self._next_frame():
                    t0 = cv2.getTickCount()
                    ok = self._run_sam_on_frame(self.curr_frame)
                    t1 = cv2.getTickCount()
                    if ok:
                        ms = (t1 - t0) / cv2.getTickFrequency() * 1000
                        print(f"  帧 {self.frame_idx}: {ms:.0f}ms")
                    self._build_display()
                    cv2.imshow("SAM2 Video Tracker", self.display_img)
                else:
                    print("视频播放完毕")
                    self.state = "paused"
                    self._build_display()
                    cv2.imshow("SAM2 Video Tracker", self.display_img)

        self.cap.release()
        cv2.destroyAllWindows()
        self.engine.release()
        print("退出")


def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    video_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(base_dir, "data", "dataset", "test.mp4")
    if not os.path.exists(video_path):
        print(f"视频文件不存在: {video_path}")
        return
    print(f"视频: {video_path}")
    models = get_available_models()
    sam2_models = [m for m in models if m.get("type") == "segment_anything_2"]
    if not sam2_models:
        print("未找到 SAM2 模型，请检查 backend/data/models/ 目录")
        return
    model_name = sam2_models[0]["name"]
    print(f"模型: {model_name}")
    tracker = SAM2VideoTracker(video_path, model_name)
    tracker.run()


if __name__ == "__main__":
    main()
