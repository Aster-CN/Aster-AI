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

    def test_small_ico_frames_are_dib_not_png(self):
        """小尺寸帧必须是 DIB（BMP）。

        写 PNG 压缩帧时，Windows 的图标解析器根本不认：
        `new Icon(path, 32, 32)` 直接抛「参数 picture 必须是可用作 Icon 的图片」，
        桌面与标题栏就显示成一张白图。256 那一档用 PNG 是通用的，其余必须 DIB。
        """
        with open(os.path.join(ASSETS, "AsterAI.ico"), "rb") as f:
            raw = f.read()
        _reserved, kind, count = struct.unpack("<HHH", raw[:6])
        self.assertEqual(kind, 1, "不是 ico")
        pos = 6
        for _ in range(count):
            w, _h, _cc, _r, _planes, bpp, size, offset = struct.unpack("<BBBBHHII", raw[pos:pos + 16])
            pos += 16
            size_px = w or 256
            payload = raw[offset:offset + 4]
            if size_px >= 256:
                self.assertEqual(payload, b"\x89PNG", "256 帧应为 PNG（体积小、Vista 起通用）")
                continue
            self.assertNotEqual(payload, b"\x89PNG",
                                f"{size_px}px 帧写成了 PNG，Windows 会显示白图标")
            header_size = struct.unpack("<I", payload)[0]
            self.assertEqual(header_size, 40, f"{size_px}px 帧不是 BITMAPINFOHEADER")
            self.assertEqual(bpp, 32, f"{size_px}px 帧位深应为 32")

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

    def test_set_window_icon_sets_this_window_not_just_default(self):
        """iconbitmap(default=...) 只管「以后新建的窗口」，管不到当前窗口。

        以前只写 default=，WM_GETICON 一直是 0，Windows 退回 Tk 的类图标 ——
        用户看到的就是「白图标」。这里钉住「必须给当前窗口设一次」。
        """
        calls = []

        class QuietRoot:
            def iconbitmap(self, *args, **kwargs):
                calls.append((args, kwargs))

        with mock.patch("agent_gui._icon_png_path", lambda: None), \
                mock.patch("agent_gui.tk.PhotoImage") as photo:
            self.assertTrue(self.set_icon(QuietRoot()))
        photo.assert_not_called()
        positional = [c for c in calls if c[0]]
        defaults = [c for c in calls if c[1].get("default")]
        self.assertTrue(positional, "必须调用 iconbitmap(<ico>) 给当前窗口设图标")
        self.assertTrue(defaults, "还要顺手设默认图标，新建的窗口（设置/面板）才一致")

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
