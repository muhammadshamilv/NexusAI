"""Read the writing in a photo or scan of a paper statement (an FIR page, for example).

File path in, plain text out. No Django, no database. This uses Tesseract, which reads PRINTED or
TYPED text well and handwriting poorly, so a person always checks the words against the paper.
"""
import re


def tidy(raw: str) -> str:
    """Join the lines of one paragraph into one line; keep a blank line between paragraphs."""
    paragraphs = re.split(r"\n\s*\n", raw.replace("\r", ""))
    cleaned = [" ".join(line.strip() for line in p.split("\n") if line.strip()) for p in paragraphs]
    text = "\n\n".join(p for p in cleaned if p)
    return re.sub(r"(?<![\w|])\|(?![\w|])", "I", text)  # a lone "|" is almost always a capital I


def read_picture_text(image_path: str, language: str = "eng") -> str:
    import pytesseract
    from PIL import Image, ImageOps

    image = ImageOps.exif_transpose(Image.open(image_path)).convert("L")  # upright, grey
    image = ImageOps.autocontrast(image)
    if image.width < 1600:  # small photos read badly; make them bigger
        scale = 1600 / image.width
        image = image.resize((1600, round(image.height * scale)))
    return tidy(pytesseract.image_to_string(image, lang=language))
