"""把 AsterAI 的徽记（四芒星）做成窗口图标与 exe 图标。

输入 assets/AsterAI.png（白底、黄填充黑描边、上面两道弯眉），输出：
  assets/AsterAI-transparent.png   去白底、裁边、补成正方形的 512px 主图（Tk 窗口图标用）
  assets/AsterAI-256.png           网页/文档用的小预览，避免浏览器缩放原图发虚
  assets/AsterAI.ico               16/24/32/48/64/128/256 七帧（PyInstaller 的 exe 图标）
  assets/Aster-ded-transparent.png 同样处理给 Aster 之父的六芒星（署名页用）

小尺寸单独优化：先 8 倍超采样，把接近黑的描边/弯眉压成纯黑再降采样，最后裁得更满
（留白 4%）。否则 16px 下只有一条灰线，整个图标糊成一团。大尺寸保持原画降采样。
ico 的每一帧都是这样单独渲染的 PNG（Vista 起支持 PNG 帧），不走 Pillow 自动缩放。
只依赖 Pillow。用法：python -B tools/make_icons.py
"""
import io
import os
import struct

from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)
MASTER = 512          # 透明主图边长
SUPERSAMPLE = 8       # 小尺寸先放大 8 倍再降采样
WHITE_CUT = 248       # min(r,g,b) >= 这里，全透明
WHITE_EDGE = 232      # 232~248 之间按比例渐隐，处理抗锯齿边
PAD_RATIO = 0.04      # 裁边后四周留白，占边长的比例（小一点，图标更饱满）
DARK_LIMIT = 170      # 亮度低于这里算笔画；≤48 时压成纯黑，小图标才立得住
SHARP_SIZES = 48      # 这个尺寸及以下才做锐化/压黑，大图保持原画


def _alpha_mask(img):
    """按亮度造 alpha：白底透明、主体不透明、边缘柔和过渡。"""
    rgb = img.convert("RGB")
    w, h = rgb.size
    mask = Image.new("L", (w, h), 255)
    src, dst = rgb.load(), mask.load()
    for y in range(h):
        for x in range(w):
            r, g, b = src[x, y]
            m = min(r, g, b)
            if m >= WHITE_CUT:
                dst[x, y] = 0
            elif m > WHITE_EDGE:
                dst[x, y] = int(255 * (WHITE_CUT - m) / (WHITE_CUT - WHITE_EDGE))
            else:
                dst[x, y] = 255
    out = img.convert("RGBA")
    out.putalpha(mask)
    return out


def _square(img, side=MASTER):
    """裁掉透明边，按比例补成正方形，再统一缩到 side×side。"""
    box = img.getbbox()
    if box:
        img = img.crop(box)
    w, h = img.size
    canvas_side = int(max(w, h) * (1 + 2 * PAD_RATIO))
    canvas = Image.new("RGBA", (canvas_side, canvas_side), (0, 0, 0, 0))
    canvas.paste(img, ((canvas_side - w) // 2, (canvas_side - h) // 2), img)
    return canvas.resize((side, side), Image.LANCZOS)


def _render(master, size):
    """按目标尺寸单独渲染：超采样 → 小尺寸压黑笔画并锐化 → 降采样。"""
    big = master.resize((size * SUPERSAMPLE, size * SUPERSAMPLE), Image.LANCZOS)
    if size <= SHARP_SIZES:
        lum = big.convert("L")
        solid = big.getchannel("A").point(lambda a: 255 if a > 128 else 0)
        dark = lum.point(lambda v: 255 if v < DARK_LIMIT else 0)
        dark = Image.composite(dark, Image.new("L", big.size, 0), solid)
        big = Image.composite(Image.new("RGBA", big.size, (0, 0, 0, 255)), big, dark)
        big = big.filter(ImageFilter.UnsharpMask(radius=1.2, percent=90, threshold=2))
    return big.resize((size, size), Image.LANCZOS)


def _write_ico(frames, path):
    """手写 ico：每帧都是独立渲染好的 PNG，不做二次缩放。"""
    blobs = []
    for size, im in frames:
        buf = io.BytesIO()
        im.save(buf, format="PNG", optimize=True)
        blobs.append((size, buf.getvalue()))
    offset = 6 + 16 * len(blobs)
    header = struct.pack("<HHH", 0, 1, len(blobs))
    entries, data = b"", b""
    for size, blob in blobs:
        w = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", w, w, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
        data += blob
    with open(path, "wb") as f:
        f.write(header + entries + data)


def build(name, with_ico=True):
    src = os.path.join(ASSETS, name + ".png")
    if not os.path.exists(src):
        raise SystemExit("缺少源图: " + src)
    img = _square(_alpha_mask(Image.open(src)))
    out = os.path.join(ASSETS, name + "-transparent.png")
    img.save(out, optimize=True)
    print("写出", out, img.size, os.path.getsize(out), "字节")
    if with_ico:
        frames = [(s, _render(img, s)) for s in ICO_SIZES]
        ico = os.path.join(ASSETS, "AsterAI.ico")
        _write_ico(frames, ico)
        print("写出", ico, os.path.getsize(ico), "字节 /", len(frames), "帧")
        img.resize((256, 256), Image.LANCZOS).save(
            os.path.join(ASSETS, name + "-256.png"), optimize=True)
    return img


def main():
    star = build("AsterAI")
    build("Aster-ded", with_ico=False)
    ico = Image.open(os.path.join(ASSETS, "AsterAI.ico"))
    got = sorted(s[0] for s in ico.info.get("sizes", ()))
    assert tuple(got) == ICO_SIZES, f"ico 尺寸不对: {got}"
    print("自检通过：ico 帧 =", got, "；主图 =", star.size)


if __name__ == "__main__":
    main()
