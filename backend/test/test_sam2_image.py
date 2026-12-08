# -*- coding: utf-8 -*-
"""
# --------------------------------------------------------
# @Author : Pan
# @E-mail : 
# @Date   : 2026-06-05 16:27:22
# @Brief  : SAM 交互式分割测试脚本：点击图像点，调用 SAM 并绘制结果
# --------------------------------------------------------
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2
import numpy as np

from services.sam2_engine import get_sam_engine, get_available_models


class SAMTester:
    def __init__(self, image_path: str, model_name: str = "sam2_hiera_large-r20240801"):
        self.image_path = image_path
        self.engine = get_sam_engine()
        self.engine.load_model(model_name)
        print(f"模型已加载: {self.engine.model_name} (类型: {self.engine.model_type})")

        self.orig_img = cv2.imread(image_path)
        if self.orig_img is None:
            raise FileNotFoundError(f"无法读取图片: {image_path}")

        self.display_img = self.orig_img.copy()
        self.click_points = []       # 已点击的点坐标 [(x, y), ...]
        self.mask_overlay = None     # 叠加的 mask 彩色图

    def _draw_points(self):
        """在显示图像上绘制所有点击点"""
        self.display_img = self.orig_img.copy()
        if self.mask_overlay is not None:
            self.display_img = cv2.addWeighted(self.display_img, 0.6, self.mask_overlay, 0.4, 0)

        for i, (x, y) in enumerate(self.click_points):
            color = (0, 255, 0) if i < len(self.click_points) - 1 else (0, 0, 255)
            cv2.circle(self.display_img, (x, y), 5, color, -1)
            cv2.putText(self.display_img, str(i + 1), (x + 10, y - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

    def _mouse_callback(self, event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            self.click_points.append((x, y))
            print(f"点击点 {len(self.click_points)}: ({x}, {y})")

            try:
                self._run_sam()
            except Exception as e:
                print(f"SAM 预测出错: {e}")

            self._draw_points()
            cv2.imshow("SAM Test", self.display_img)

        elif event == cv2.EVENT_RBUTTONDOWN:
            self.click_points.clear()
            self.mask_overlay = None
            self.display_img = self.orig_img.copy()
            print("已清除所有点")
            cv2.imshow("SAM Test", self.display_img)

    def _run_sam(self):
        """调用 SAM 预测并生成叠加图像"""
        points = [{"x": x, "y": y, "label": 1} for x, y in self.click_points]

        result = self.engine.predict(self.image_path, points)

        polygons = result.get("polygons", [])
        timing = result.get("timing", {})

        print(f"  编码: {timing.get('encode_ms', 0)}ms | "
              f"解码: {timing.get('decode_ms', 0)}ms | "
              f"后处理: {timing.get('postprocess_ms', 0)}ms | "
              f"总计: {timing.get('total_ms', 0)}ms")
        print(f"  多边形数量: {len(polygons)}")

        # 用随机颜色绘制多边形 mask
        h, w = self.orig_img.shape[:2]
        self.mask_overlay = np.zeros_like(self.orig_img)
        for poly in polygons:
            pts = np.array([poly], dtype=np.int32)
            color = np.random.randint(0, 255, 3).tolist()
            cv2.fillPoly(self.mask_overlay, pts, color)
            cv2.polylines(self.mask_overlay, pts, True, (255, 255, 255), 2)

    def run(self):
        print("\n操作说明:")
        print("  鼠标左键点击  - 添加分割点并运行 SAM")
        print("  鼠标右键点击  - 清除所有点")
        print("  按 ESC / Q 键 - 退出")
        print("=" * 50)

        cv2.namedWindow("SAM Test", cv2.WINDOW_NORMAL)
        cv2.setMouseCallback("SAM Test", self._mouse_callback)
        cv2.imshow("SAM Test", self.display_img)

        while True:
            key = cv2.waitKey(0) & 0xFF
            if key in (27, ord('q'), ord('Q')):
                break

        cv2.destroyAllWindows()
        self.engine.release()
        print("退出测试")


def main():
    image_path = sys.argv[1] if len(sys.argv) > 1 else None

    if image_path is None:
        # 默认使用 data/image 目录下第一张找到的图片
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        image_dir = os.path.join(base_dir, "data", "dataset")
        for root, _, files in os.walk(image_dir):
            for f in files:
                if f.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp')):
                    image_path = os.path.join(root, f)
                    break
            if image_path:
                break

    if image_path is None:
        print("未找到测试图片，请通过命令行参数指定图片路径")
        print("用法: python test_sam.py <图片路径>")
        return

    print(f"使用图片: {image_path}")

    models = get_available_models()
    if not models:
        print("未找到可用模型，请检查 backend/data/models/ 目录")
        return

    print(f"可用模型: {[m['name'] for m in models]}")

    # 默认使用第一个可用模型
    model_name = models[0]["name"]
    print(f"加载模型: {model_name}")

    tester = SAMTester(image_path, model_name)
    tester.run()


if __name__ == "__main__":
    """
    - 鼠标左键 - 在目标物体上点击，SAM 自动分割并绘制结果
    - 鼠标右键 - 清除所有点和 mask，重新开始
    """
    main()
