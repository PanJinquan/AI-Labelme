# -*- coding: utf-8 -*-
"""
# --------------------------------------------------------
# @Author : Pan
# @E-mail :
# @Date   : 2026-06-08
# @Brief  : SAM3 视频目标分割跟踪测试脚本
# --------------------------------------------------------
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# SAM3 repo path
SAM3_REPO = "/media/PKing/dev1/project/sam3"
if SAM3_REPO not in sys.path:
    sys.path.insert(0, SAM3_REPO)

import cv2
import numpy as np

from sam3.model_builder import build_sam3_video_predictor


class SAM3VideoTracker:
    """基于 SAM3 的视频目标分割跟踪器"""

    def __init__(self, video_file: str, model_path: str = None):
        self.video_file = video_file

        # 打开视频（OpenCV）
        self.cap = cv2.VideoCapture(video_file)
        if not self.cap.isOpened():
            raise FileNotFoundError(f"无法打开视频: {video_file}")

        self.fps = self.cap.get(cv2.CAP_PROP_FPS)
        self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.frame_w = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.frame_h = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        print(f"视频: {self.frame_w}x{self.frame_h}, {self.fps:.1f} FPS, {self.total_frames} 帧")

        # 加载 SAM3 模型
        print("正在加载 SAM3 模型...")
        if model_path is None:
            model_path = "/media/PKing/dev1/project/models/facebook/sam3/sam3.pt"
        self.predictor = build_sam3_video_predictor(checkpoint_path=model_path)
        print("SAM3 模型加载完成")

        # 读取首帧
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        ret, self.first_frame = self.cap.read()
        if not ret:
            raise RuntimeError("无法读取视频首帧")

        self.curr_frame = self.first_frame.copy()
        self.disp_frame = self.first_frame.copy()

        # 状态管理
        self.state = "prompting"  # prompting | waiting_confirm | propagating | playing | paused
        self.frame_idx = 0

        # 用户标注
        self.draw_start = None
        self.draw_end = None
        self.drawing = False
        self.rect = None  # 已确认的矩形 (x1, y1, x2, y2)
        self.click_points = []  # 已点击的点
        self.input_mode = None  # "rect" | "point"

        # 分割结果
        self.mask_overlay = None  # mask 彩色叠加图 (H, W, 3)
        self.first_frame_outputs = None  # 首帧 SAM3 输出

        # 跟踪缓存：frame_idx -> outputs (从 propagate_in_video 获取)
        self.tracking_cache = {}

        # SAM3 session
        print("正在初始化 SAM3 视频会话...")
        response = self.predictor.handle_request(dict(
            type="start_session",
            resource_path=video_file,
        ))
        self.session_id = response["session_id"]
        print(f"SAM3 会话已创建: {self.session_id}")

    # ── 显示构建 ──────────────────────────────────────────────────────

    def draw_display(self):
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
            cv2.circle(img, (x, y), 5, (0, 0, 255), -1)
            cv2.putText(img, str(i + 1), (x + 10, y - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)

        # 绘制拖拽中的矩形
        if self.drawing and self.draw_start is not None and self.draw_end is not None:
            x1, y1 = self.draw_start
            x2, y2 = self.draw_end
            cv2.rectangle(img, (x1, y1), (x2, y2), (255, 255, 0), 1)

        # 状态信息
        status_text = f"[{self.state.upper()}] 帧: {self.frame_idx}/{self.total_frames}"
        cv2.putText(img, status_text, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)

        if self.state == "prompting":
            hint = "L-click:点/拖拽矩形 | Delete:清除 | Enter:确认并播放"
        elif self.state == "waiting_confirm":
            hint = "Enter:确认并播放 | Delete:清除重来"
        elif self.state == "propagating":
            hint = "正在计算跟踪结果，请稍候..."
        elif self.state == "paused":
            hint = "Enter:播放 | Delete:重新标注 | ESC:退出"
        else:
            hint = "Enter:暂停 | ESC:退出"

        cv2.putText(img, hint, (10, self.frame_h - 15),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1)

        self.disp_frame = img

    # ── 鼠标回调 ──────────────────────────────────────────────────────

    def mouse_callback(self, event, x, y, flags, param):
        if self.state != "prompting":
            return

        if event == cv2.EVENT_LBUTTONDOWN:
            self.drawing = True
            self.draw_start = (x, y)
            self.draw_end = (x, y)
            self.rect = None
            self.click_points = []
            self.input_mode = None
            self.mask_overlay = None
            self.first_frame_outputs = None

        elif event == cv2.EVENT_MOUSEMOVE and self.drawing:
            self.draw_end = (x, y)
            self.draw_display()
            cv2.imshow("SAM3 Video Tracker", self.disp_frame)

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
                print(f"选择矩形: ({x1}, {y1}) -> ({x2}, {y2})")

            self._run_sam3_on_first_frame()
            self.draw_display()
            cv2.imshow("SAM3 Video Tracker", self.disp_frame)

    # ── SAM3 推理 ─────────────────────────────────────────────────────

    def _build_normalized_box(self):
        """根据用户输入构建归一化 box (xywh, 0~1)"""
        h, w = self.frame_h, self.frame_w

        if self.input_mode == "rect":
            x1, y1, x2, y2 = self.rect
            # 转为 xywh 并归一化
            bx = x1 / w
            by = y1 / h
            bw = (x2 - x1) / w
            bh = (y2 - y1) / h
        else:
            # 点模式：围绕点击点生成一个小框
            cx, cy = self.click_points[0]
            box_size = 20
            x1 = max(0, cx - box_size)
            y1 = max(0, cy - box_size)
            x2 = min(w, cx + box_size)
            y2 = min(h, cy + box_size)
            bx = x1 / w
            by = y1 / h
            bw = (x2 - x1) / w
            bh = (y2 - y1) / h

        return [[bx, by, bw, bh]]

    def _run_sam3_on_first_frame(self):
        """在首帧上运行 SAM3 检测"""
        boxes = self._build_normalized_box()

        print("正在调用 SAM3 add_prompt ...")
        response = self.predictor.handle_request(dict(
            type="add_prompt",
            session_id=self.session_id,
            frame_index=0,
            bounding_boxes=boxes,
            bounding_box_labels=[1],
            output_prob_thresh=0.3,
        ))

        outputs = response["outputs"]
        self.first_frame_outputs = outputs

        obj_ids = outputs.get("out_obj_ids", [])
        probs = outputs.get("out_probs", [])
        masks = outputs.get("out_binary_masks", [])
        boxes_out = outputs.get("out_boxes_xywh", [])

        print(f"  检测到 {len(obj_ids)} 个目标")
        for i, (oid, prob) in enumerate(zip(obj_ids, probs)):
            print(f"    obj_id={oid}, score={prob:.3f}")

        # 构建 mask overlay
        self._build_mask_overlay(masks)
        self.state = "waiting_confirm"

    def _build_mask_overlay(self, masks: np.ndarray):
        """从 binary masks 构建彩色叠加图"""
        h, w = self.curr_frame.shape[:2]
        self.mask_overlay = np.zeros((h, w, 3), dtype=np.uint8)

        if masks is None or len(masks) == 0:
            return

        colors = [
            (0, 180, 0),     # 绿色
            (0, 0, 180),     # 红色
            (180, 180, 0),   # 青色
            (180, 0, 180),   # 紫色
            (0, 180, 180),   # 黄色
        ]

        for i, mask in enumerate(masks):
            if mask.ndim == 3:
                mask = mask[0]
            color = colors[i % len(colors)]
            binary_mask = (mask > 0).astype(np.uint8) * 255
            contours, _ = cv2.findContours(binary_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for contour in contours:
                cv2.drawContours(self.mask_overlay, [contour], -1, color, -1)
                cv2.drawContours(self.mask_overlay, [contour], -1, (255, 255, 255), 1)

    def _propagate_tracking(self):
        """运行 propagate_in_video 预计算所有帧的跟踪结果"""
        self.state = "propagating"
        self.draw_display()
        cv2.imshow("SAM3 Video Tracker", self.disp_frame)
        cv2.waitKey(1)

        print("正在计算视频跟踪结果...")
        try:
            for result in self.predictor.handle_stream_request(dict(
                type="propagate_in_video",
                session_id=self.session_id,
                propagation_direction="forward",
                start_frame_index=0,
            )):
                frame_idx = result["frame_index"]
                outputs = result["outputs"]
                self.tracking_cache[frame_idx] = outputs
        except Exception as e:
            print(f"propagate_in_video 异常: {e}")
            # 回退：如果 propagate 失败，尝试对每一帧单独 add_prompt
            self._fallback_frame_by_frame()

        print(f"跟踪计算完成，共 {len(self.tracking_cache)} 帧有结果")

    def _fallback_frame_by_frame(self):
        """回退方案：对每一帧单独运行 add_prompt 获取跟踪结果"""
        # 获取首帧的 obj_ids
        if self.first_frame_outputs is None:
            return
        obj_ids = self.first_frame_outputs.get("out_obj_ids", [])
        if len(obj_ids) == 0:
            return

        print("使用逐帧回退方案...")
        # 对首帧之后的每一帧，使用前一帧的 mask 作为先验
        prev_masks = {oid: self.first_frame_outputs["out_binary_masks"][i]
                      for i, oid in enumerate(obj_ids)}

        for fidx in range(1, self.total_frames):
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, fidx)
            ret, frame = self.cap.read()
            if not ret:
                break

            # TODO: 逐帧 add_prompt 需要更复杂的处理
            # 这里暂存空结果
            self.tracking_cache[fidx] = {"out_binary_masks": np.array([])}
            if fidx % 10 == 0:
                print(f"  逐帧处理: {fidx}/{self.total_frames}")
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

    # ── 播放控制 ──────────────────────────────────────────────────────

    def _get_mask_for_frame(self, frame_idx: int):
        """获取指定帧的 mask overlay"""
        h, w = self.curr_frame.shape[:2]

        if frame_idx == 0 and self.first_frame_outputs is not None:
            masks = self.first_frame_outputs.get("out_binary_masks", [])
        elif frame_idx in self.tracking_cache:
            masks = self.tracking_cache[frame_idx].get("out_binary_masks", [])
        else:
            masks = np.array([])

        if len(masks) == 0:
            return np.zeros((h, w, 3), dtype=np.uint8)

        overlay = np.zeros((h, w, 3), dtype=np.uint8)
        colors = [
            (0, 180, 0),
            (0, 0, 180),
            (180, 180, 0),
            (180, 0, 180),
            (0, 180, 180),
        ]

        for i, mask in enumerate(masks):
            if mask.ndim == 3:
                mask = mask[0]
            if mask.shape[:2] != (h, w):
                mask = cv2.resize(mask.astype(np.float32), (w, h))
            color = colors[i % len(colors)]
            binary_mask = (mask > 0).astype(np.uint8) * 255
            contours, _ = cv2.findContours(binary_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for contour in contours:
                cv2.drawContours(overlay, [contour], -1, color, -1)
                cv2.drawContours(overlay, [contour], -1, (255, 255, 255), 1)

        return overlay

    def _toggle_play(self):
        """切换播放/暂停"""
        if self.state == "waiting_confirm":
            # 确认首帧结果，开始传播跟踪
            self._propagate_tracking()
            self.state = "playing"
            self.frame_idx = 0
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ret, self.curr_frame = self.cap.read()
            self.mask_overlay = self._get_mask_for_frame(0)
            self.draw_display()
            cv2.imshow("SAM3 Video Tracker", self.disp_frame)
            print("开始播放")
        elif self.state == "playing":
            self.state = "paused"
            print(f"暂停 (帧 {self.frame_idx})")
            self.draw_display()
            cv2.imshow("SAM3 Video Tracker", self.disp_frame)
        elif self.state == "paused":
            self.state = "playing"
            print(f"继续播放 (帧 {self.frame_idx})")
        elif self.state == "prompting":
            # 在 prompting 状态按 Enter：如果已有首帧结果则直接开始播放
            if self.first_frame_outputs is not None:
                self._propagate_tracking()
                self.state = "playing"
                self.frame_idx = 0
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ret, self.curr_frame = self.cap.read()
                self.mask_overlay = self._get_mask_for_frame(0)
                self.draw_display()
                cv2.imshow("SAM3 Video Tracker", self.disp_frame)
                print("开始播放")
            else:
                print("请先标注目标再播放")

    def _next_frame(self):
        """读取下一帧"""
        ret, self.curr_frame = self.cap.read()
        if not ret:
            return False
        self.frame_idx += 1
        return True

    def _reset_prompting(self):
        """重置到首帧标注状态"""
        self.state = "prompting"
        self.frame_idx = 0
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        ret, self.curr_frame = self.cap.read()
        self.rect = None
        self.click_points = []
        self.input_mode = None
        self.draw_start = None
        self.draw_end = None
        self.drawing = False
        self.mask_overlay = None
        self.first_frame_outputs = None
        self.tracking_cache = {}

        # 重置 SAM3 session
        print("重置 SAM3 会话...")
        self.predictor.handle_request(dict(
            type="reset_session",
            session_id=self.session_id,
        ))

        self.draw_display()
        print("已重置，请重新标注目标")
        cv2.imshow("SAM3 Video Tracker", self.disp_frame)

    # ── 主循环 ────────────────────────────────────────────────────────

    def run(self):
        print("\n" + "=" * 60)
        print("操作说明:")
        print("  首帧标注模式:")
        print("    鼠标左键点击          - 点击一个点指定目标")
        print("    鼠标左键拖拽          - 绘制矩形框指定目标")
        print("    Enter 键              - 确认并开始播放跟踪")
        print("    Delete 键             - 清除标注，重新开始")
        print("  播放/暂停模式:")
        print("    Enter 键              - 切换 播放/暂停")
        print("    Delete 键             - 停止播放，回到首帧重新标注")
        print("    ESC 键                - 退出程序")
        print("=" * 60)

        cv2.namedWindow("SAM3 Video Tracker", cv2.WINDOW_NORMAL)
        cv2.setMouseCallback("SAM3 Video Tracker", self.mouse_callback)
        self.draw_display()
        cv2.imshow("SAM3 Video Tracker", self.disp_frame)

        while True:
            # 播放状态下延迟 30ms 以控制帧率；其他状态无延迟等待按键
            raw_key = cv2.waitKey(30 if self.state == "playing" else 0)

            if raw_key != -1:
                key = raw_key & 0xFF
                if key == 27:  # ESC
                    break
                elif key == 255:  # Delete (Linux opencv 返回 255)
                    if self.state in ("prompting", "waiting_confirm", "playing", "paused"):
                        self._reset_prompting()
                elif key == 13:  # Enter
                    self._toggle_play()

            # 播放状态：自动推进帧
            if self.state == "playing":
                if self._next_frame():
                    t0 = cv2.getTickCount()
                    self.mask_overlay = self._get_mask_for_frame(self.frame_idx)
                    t1 = cv2.getTickCount()
                    ms = (t1 - t0) / cv2.getTickFrequency() * 1000
                    self.draw_display()
                    cv2.imshow("SAM3 Video Tracker", self.disp_frame)
                else:
                    print("视频播放完毕")
                    self.state = "paused"
                    self.draw_display()
                    cv2.imshow("SAM3 Video Tracker", self.disp_frame)

        # 清理
        print("正在关闭 SAM3 会话...")
        self.predictor.handle_request(dict(
            type="close_session",
            session_id=self.session_id,
        ))
        self.cap.release()
        cv2.destroyAllWindows()
        print("退出")


def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    video_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(base_dir, "data", "dataset", "test.mp4")

    if not os.path.exists(video_path):
        print(f"视频文件不存在: {video_path}")
        return

    model_path = "/media/PKing/dev1/project/models/facebook/sam3/sam3.pt"
    if not os.path.exists(model_path):
        print(f"SAM3 模型文件不存在: {model_path}")
        return

    print(f"视频: {video_path}")
    print(f"模型: {model_path}")

    tracker = SAM3VideoTracker(video_path, model_path)
    tracker.run()


if __name__ == "__main__":
    main()
