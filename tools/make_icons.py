"""把 AsterAI 的徽记（四芒星）做成窗口图标与 exe 图标。

输入 assets/AsterAI.png（白底、黄填充黑描边、上面两道弯眉），输出：
  assets/AsterAI-transparent.png   去白底、裁边、补成正方形的 512px 主图（Tk 窗口图标用）
  assets/AsterAI-256.png           网页/文档用的小预览，避免浏览器缩放原图发虚
  assets/AsterAI.ico               16/24/32/48/64/128/256 七帧（PyInstaller 的 exe 图标）
  assets/Aster-ded-transparent.png 同样处理给 Aster 之父的六芒星（署名页用）

小尺寸单独优化（2026-11-25 改）：先在目标尺寸上降采样，把变成 1px 灰线的描边按
亮度压成纯黑、黄面提饱和、虚边清掉——16px 帧也看得出四芒星的形状和黑边。
（旧做法是 8 倍超采样阶段压黑再降采样，16px 时描边被平均成灰，整个图标只剩一团黄。）
ico 的每一帧都是这样单独渲染的 PNG（Vista 起支持 PNG 帧），不走 Pillow 自动缩放。
只依赖 Pillow。用法：python -B tools/make_icons.py
"""
import io
import os
import struct

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)
MASTER = 512          # 透明主图边长
WHITE_CUT = 248       # min(r,g,b) >= 这里，全透明
WHITE_EDGE = 232      # 232~248 之间按比例渐隐，处理抗锯齿边
PAD_RATIO = 0.04      # 裁边后四周留白，占边长的比例（小一点，图标更饱满）
RIM_BLACK = 190       # 「描边优先」渲染：亮度低于它直接压成纯黑（含抗锯齿的灰边）
RIM_ALPHA = 70        # alpha 低于它算没画（去掉发虚的半透明边）
RIM_KEEP = 60         # 降采样后 alpha 低于它的直接清掉
RIM_HARD = 110        # 再硬切一次 alpha：小尺寸不要「半透明的灰晕」，要么实心要么没有
RIM_SAT = 1.25        # 黄面提饱和，小尺寸才不像脏黄
RIM_SIZES = 128       # 这个尺寸及以下走「描边优先」而不是直接缩放（128 也常常被任务栏/开始菜单挑）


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


def _rim_boost(master, size):
    """小尺寸专用：先在目标尺寸上「认」出描边，再把它压成纯黑。

    以前是把 8 倍超采样的图压黑再降采样，16 倍的信息在 LANCZOS 里被平均掉，
    16px 的帧就只剩一团黄、连黑边都没有（Windows 标题栏/任务栏正是挑 16px）。
    现在反过来：先降到目标尺寸（此时笔画变成 1px 灰线），凡是「暗」的像素一律
    压成纯黑、黄面提饱和、透明的虚边清掉——1px 描边能立住，星星形状也就认得出。
    """
    im = master.resize((size, size), Image.LANCZOS).convert("RGBA")
    alpha = im.getchannel("A").point(lambda a: 255 if a > RIM_ALPHA else 0)
    lum = im.convert("L")
    dark = lum.point(lambda v: 255 if v < RIM_BLACK else 0)
    dark = Image.composite(dark, Image.new("L", im.size, 0), alpha)
    out = Image.composite(Image.new("RGBA", im.size, (0, 0, 0, 255)), im, dark)
    px = out.load()
    for y in range(size):
        for x in range(size):
            r, g, b, a = px[x, y]
            if a > RIM_ALPHA and r > 120 and g > 110 and b < 130:      # 黄面
                px[x, y] = (min(255, int(r * RIM_SAT)), min(255, int(g * RIM_SAT)),
                            int(b * RIM_SAT), a)
    out.putalpha(out.getchannel("A").point(lambda v: 0 if v < RIM_KEEP else (255 if v >= RIM_HARD else 0)))
    return out


def _render(master, size):
    """按目标尺寸单独渲染：≤48 走「描边优先」，大尺寸原画降采样。"""
    if size <= RIM_SIZES:
        return _rim_boost(master, size)
    return master.resize((size, size), Image.LANCZOS)


def _bmp_frame(im):
    """把一帧变成 ico 里的「老式」DIB：32bpp XOR 位图 + 1bpp AND 掩码。

    Windows 的资源管理器和任务栏对「PNG 帧」的支持只到 256×256 那一档：
    16/24/32/48 也用 PNG 压缩帧时，shell 取小图标会拿到空白（桌面上就是白图标）。
    所以 ≤128 一律写 DIB，只有 256 仍用 PNG（体积小、Vista 起通用）。
    """
    w, h = im.size
    px = im.convert("RGBA").load()
    xor = bytearray()
    for y in range(h - 1, -1, -1):            # DIB 自下而上
        for x in range(w):
            r, g, b, a = px[x, y]
            xor += bytes((b, g, r, a))
    row_bytes = ((w + 31) // 32) * 4          # 1bpp 每行按 4 字节对齐
    and_mask = bytearray()
    for y in range(h - 1, -1, -1):
        row = bytearray(row_bytes)
        for x in range(w):
            if px[x, y][3] < 128:             # 透明 → 掩码位 1
                row[x // 8] |= 0x80 >> (x % 8)
        and_mask += row
    header = struct.pack("<IiiHHIIiiII", 40, w, h * 2, 1, 32, 0, len(xor) + len(and_mask),
                         0, 0, 0, 0)
    return header + bytes(xor) + bytes(and_mask)


def _write_ico(frames, path):
    """手写 ico：每帧都是独立渲染好的位图，不做二次缩放。

    ≤128 用 DIB（shell 取小图标不会白屏），256 用 PNG（体积小）。
    """
    blobs = []
    for size, im in frames:
        if size >= 256:
            buf = io.BytesIO()
            im.save(buf, format="PNG", optimize=True)
            blobs.append((size, buf.getvalue()))
        else:
            blobs.append((size, _bmp_frame(im)))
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
