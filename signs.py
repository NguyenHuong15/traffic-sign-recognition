from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import os

from PIL import Image, ImageDraw, ImageFont, ImageOps


@dataclass(frozen=True)
class Sign:
    code: str
    name: str
    symbol: str


SIGNS = (
    Sign("P.101", "Đường cấm", "ring"),
    Sign("P.102", "Cấm đi ngược chiều", "bar"),
    *(Sign("P.127", f"Tốc độ tối đa {speed} km/h", str(speed))
      for speed in (30, 40, 50, 60, 70, 80)),
    Sign("P.130", "Cấm dừng xe và đỗ xe", "cross"),
    Sign("R.301a", "Chỉ được đi thẳng", "up"),
    Sign("R.301b", "Chỉ được rẽ phải", "right"),
    Sign("R.301c", "Chỉ được rẽ trái", "left"),
)

RED = "#c42b31"
BLUE = "#205cab"
WHITE = "#f6f5eb"
ARROWS = {"up": 0, "right": 270, "left": 90}


@lru_cache(maxsize=48)
def font(size: int, narrow: bool = False):
    windows_fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    candidates = ["arialbd.ttf", "DejaVuSans-Bold.ttf"]
    if narrow:
        candidates.insert(0, "ARIALNB.TTF")
    for candidate in candidates:
        for path in (windows_fonts / candidate, Path(candidate)):
            try:
                return ImageFont.truetype(str(path), size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


def sign_image(symbol: str, scale=1.0, turn=0, narrow=False) -> Image.Image:
    """Draw an original 160×160 RGBA reference sign."""
    size = 160
    image = Image.new("RGBA", (size, size))
    draw = ImageDraw.Draw(image)
    draw.ellipse((0, 0, 159, 159), fill=BLUE if symbol in ARROWS else RED)
    ink = Image.new("RGBA", image.size)
    pen = ImageDraw.Draw(ink)

    if symbol == "bar":
        pen.rectangle((26, 66, 134, 94), fill=WHITE)
    elif symbol in ARROWS:
        pen.polygon(((80, 26), (112, 66), (92, 66), (92, 133),
                     (68, 133), (68, 66), (48, 66)), fill=WHITE)
        ink = ink.rotate(ARROWS[symbol])
    else:
        draw.ellipse((18, 18, 141, 141), fill=BLUE if symbol == "cross" else WHITE)
        if symbol == "cross":
            pen.line((33, 33, 127, 127), fill=RED, width=17)
            pen.line((127, 33, 33, 127), fill=RED, width=17)
        elif symbol.isdecimal():
            typeface = font(76, narrow)
            if not narrow:
                typeface = font(67)
            left, top, right, bottom = pen.textbbox((0, 0), symbol, font=typeface)
            pen.text(((size - right - left) / 2, (size - bottom - top) / 2),
                     symbol, font=typeface, fill="#1c2227")

    if scale != 1.0:
        side = round(scale * size)
        resized = ink.resize((side, side), Image.Resampling.BICUBIC)
        ink = Image.new("RGBA", image.size)
        offset = (size - side) // 2
        ink.paste(resized, (offset, offset))
    image.alpha_composite(ink)
    return image.rotate(turn, Image.Resampling.BICUBIC)


def sample_image() -> Image.Image:
    """Create a four-sign illustration for a self-contained demo."""
    width, height = 1120, 660
    image = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(image)
    horizon = 360
    for y in range(horizon + 1):
        shade = y / horizon
        sky = (round(129 + 77 * shade), round(188 + 33 * shade), round(207 + 15 * shade))
        draw.line((0, y, width, y), fill=sky)
    draw.ellipse((810, 55, 934, 179), fill="#f4e3b0")
    draw.polygon(((0, 337), (153, 232), (302, 311), (493, 195), (661, 317),
                  (894, 217), (1120, 329), (1120, 441), (0, 441)), fill="#8aaeb0")
    draw.polygon(((0, 338), (171, 286), (311, 375), (474, 299), (597, 357),
                  (801, 296), (1120, 343), (1120, 660), (0, 660)), fill="#5b8775")
    draw.polygon(((0, 447), (328, 396), (583, 393), (1120, 419),
                  (1120, 660), (0, 660)), fill="#abb485")
    draw.polygon(((500, 373), (573, 373), (1120, 660), (0, 660)), fill="#495660")
    draw.line(((500, 383), (19, 660)), fill="#dde0c9", width=5)
    draw.line(((574, 383), (1096, 660)), fill="#dde0c9", width=5)
    for top, bottom, thickness in ((398, 409, 3), (430, 455, 5), (489, 535, 9), (592, 660, 14)):
        draw.line((537, top, 537, bottom), fill="#e4dbac", width=thickness)

    signs = (("bar", 86, 233, 137, 2), ("50", 265, 286, 96, -4),
             ("up", 891, 193, 145, 4), ("cross", 748, 268, 94, -3))
    for symbol, x, y, side, turn in signs:
        pole = x + side // 2
        bottom = y + round(side * 1.72)
        draw.line((pole, y + side // 2, pole, bottom), fill="#697976", width=9)
        draw.line((pole - 2, y + side // 2, pole - 2, bottom), fill="#cbd3c8", width=3)
        sign = sign_image(symbol, 0.97, turn, narrow=True)
        sign.thumbnail((side, side), Image.Resampling.LANCZOS)
        image.paste(sign, (x, y), sign)
    return image
