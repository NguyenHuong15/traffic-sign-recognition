"""Pixel preparation shared by desktop and server recognition."""

from PIL import Image, ImageOps


def prepare_image(image: Image.Image) -> Image.Image:
    ImageOps.exif_transpose(image, in_place=True)
    if image.has_transparency_data:
        background = Image.new("RGBA", image.size, "#808080")
        background.alpha_composite(image.convert("RGBA"))
        return background.convert("RGB")
    return image.convert("RGB")
