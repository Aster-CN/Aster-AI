"""把 AsterAI 的徽记（四芒星）转成窗口图标与 exe 图标。

输入 assets/AsterAI.png（白底、黄填充黑描边、上面两道弯眉），输出：
  assets/AsterAI-transparent.png   去白底、裁边、补成正方形的图（Tk 窗口图标用）
  assets/AsterAI.ico               多尺寸 ico（PyInstaller 的 exe 图标用）
  assets/Aster-ded-transparent.png 同一个处理给 Aster 之父的六芒星（署名页用）

白底处理：白像素 alpha=0，靠近白的抗锯齿边按亮度渐隐，黄/黑主体保持不透明。
只依赖 Pillow。用法：python -B tools/make_icons.py
"""
import os
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)
WHITE_CUT = 248      # min(r,g,b) >= 这里，全透明
WHITE_EDGE = 232     # 232~248 之间按比例渐隐，处理抗锯齿边
PAD_RATIO = 0.08     # 裁边后四周留白，占边长的比例


def _alpha_mask(img):
    """按亮度造 alpha：白底透明、主体不透明、边缘柔和过渡。"""
    rgb = img.convert("RGB")
    px = rgb.load()
    w, h = rgb.size
    mask = Image.new("L", (w, h), 255)
    mp = mask.load()
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            m = min(r, g, b)
            if m >= WHITE_CUT:
                mp[x, y] = 0
            elif m > WHITE_EDGE:
                # 越白越透明：232 -> 255，248 -> 0
                mp[x, y] = int(255 * (WHITE_CUT - m) / (WHITE_CUT - WHITE_EDGE))
            else:
                mp[x, y] = 255
    out = img.convert("RGBA")
    out.putalpha(mask)
    return out


def _square(img):
    """裁掉透明边，再补成正方形（留白），避免窗口图标被拉伸。"""
    box = img.getbbox()
    if box:
        img = img.crop(box)
    w, h = img.size
    side = int(max(w, h) * (1 + 2 * PAD_RATIO))
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(img, ((side - w) // 2, (side - h) // 2), img)
    return canvas


def build(name):
    src = os.path.join(ASSETS, name + ".png")
    if not os.path.exists(src):
        raise SystemExit("缺少源图: " + src)
    img = _square(_alpha_mask(Image.open(src)))
    png_out = os.path.join(ASSETS, name + "-transparent.png")
    img.save(png_out)
    print("写出", png_out, img.size)
    return img


def main():
    star = build("AsterAI")
    ico = os.path.join(ASSETS, "AsterAI.ico")
    star.save(ico, format="ICO", sizes=[(s, s) for s in ICO_SIZES])
    print("写出", ico, os.path.getsize(ico), "字节")
    build("Aster-ded")


if __name__ == "__main__":
    main()
