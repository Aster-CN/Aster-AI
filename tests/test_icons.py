# -*- coding: utf-8 -*-
"""徽记（四芒星/六芒星）与窗口图标：文件在不在、ico 是否多尺寸、代码能不能挂上。"""
import os
import struct
import unittest
from unittest import mock

import agent_gui as core

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")


def png_info(path):
    """不依赖 Pillow：直接读 PNG 的 IHDR，拿宽高和颜色类型。"""
    with open(path, "rb") as f:
        head = f.read(26)
    width, height = struct.unpack(">II", head[16:24])
    return width, height, head[25]


class AssetFilesTest(unittest.TestCase):
    def test_logos_exist(self):
        for name in ("AsterAI.png", "Aster-ded.png",
                     "AsterAI-transparent.png", "Aster-ded-transparent.png",
                     "AsterAI-256.png", "AsterAI.ico"):
            path = os.path.join(ASSETS, name)
            self.assertTrue(os.path.exists(path), name)
            self.assertGreater(os.path.getsize(path), 500, name)

    def test_master_and_preview_are_square(self):
        self.assertEqual(png_info(os.path.join(ASSETS, "AsterAI-transparent.png"))[:2], (512, 512))
        self.assertEqual(png_info(os.path.join(ASSETS, "AsterAI-256.png"))[:2], (256, 256))

    def test_transparent_png_really_has_alpha(self):
        color_type = png_info(os.path.join(ASSETS, "AsterAI-transparent.png"))[2]
        self.assertIn(color_type, (4, 6), "透明图必须是带 alpha 的灰度/真彩色 PNG")

    def test_ico_is_multisize(self):
        with open(os.path.join(ASSETS, "AsterAI.ico"), "rb") as f:
            data = f.read(6)
        reserved, kind, count = struct.unpack("<HHH", data)
        self.assertEqual(reserved, 0)
        self.assertEqual(kind, 1)          # 1 = 图标
        self.assertGreaterEqual(count, 5, "至少 5 个尺寸，任务栏/资源管理器才不糊")

    def test_readme_and_authors_show_the_marks(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        self.assertIn("assets/AsterAI.png", readme)
        self.assertIn("assets/Aster-ded-transparent.png", readme)
        with open(os.path.join(ROOT, "AUTHORS.md"), encoding="utf-8") as f:
            authors = f.read()
        self.assertIn("assets/AsterAI-transparent.png", authors)
        self.assertIn("assets/Aster-ded-transparent.png", authors)


class WindowIconTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from agent_gui import _icon_path, _icon_png_path, _set_window_icon
        cls.icon_path = staticmethod(_icon_path)
        cls.png_path = staticmethod(_icon_png_path)
        cls.set_icon = staticmethod(_set_window_icon)

    def test_icon_path_prefers_ico(self):
        """Windows 的标题栏/任务栏只认 ICO，PNG 会被缩成一团糊。"""
        path = self.icon_path()
        self.assertTrue(path and os.path.exists(path))
        self.assertEqual(os.path.basename(path), "AsterAI.ico")

    def test_png_fallback_still_points_at_transparent_star(self):
        path = self.png_path()
        self.assertTrue(path and os.path.exists(path))
        self.assertEqual(os.path.basename(path), "AsterAI-transparent.png")

    def test_small_ico_frames_keep_black_outline(self):
        """16px 帧以前一个黑像素都没有（描边被降采样平均掉了），这里钉住。"""
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("没有 Pillow，跳过像素级检查")
        with Image.open(os.path.join(ASSETS, "AsterAI.ico")) as ico:
            for size in (16, 24, 32):
                ico.size = (size, size)
                frame = ico.convert("RGBA")
                total = dark = yellow = 0
                for y in range(size):
                    for x in range(size):
                        r, g, b, a = frame.getpixel((x, y))
                        if a < 90:
                            continue
                        total += 1
                        if r < 90 and g < 90 and b < 90:
                            dark += 1
                        elif r > 150 and g > 130 and b < 120:
                            yellow += 1
                self.assertGreater(total, 0, f"{size}px 帧全是透明的")
                self.assertGreater(dark, 0, f"{size}px 帧没有黑描边")
                self.assertGreater(yellow, 0, f"{size}px 帧没有黄面")
                self.assertGreater(dark / total, 0.10, f"{size}px 帧描边占比太低 {dark}/{total}")

    def test_set_window_icon_survives_missing_image(self):
        with mock.patch("agent_gui._icon_path", lambda: None):
            self.assertFalse(self.set_icon(object()))

    def test_set_window_icon_survives_broken_tk(self):
        class BadRoot:
            def iconphoto(self, *a, **k):
                raise RuntimeError("no display")
            def iconbitmap(self, *a, **k):
                raise RuntimeError("no display")
        self.assertFalse(self.set_icon(BadRoot()))


if __name__ == "__main__":
    unittest.main()
