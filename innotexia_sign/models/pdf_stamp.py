"""Pure-Python PDF helpers: stamp field values on a PDF, append pages, hash.

Works with the PDF layer Odoo ships (PyPDF2 1.x/2.x in 17-19, pypdf in 20) through
``odoo.tools.pdf``; drawing is done with reportlab.
"""
import base64
import hashlib
import io

from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from odoo.tools.pdf import PdfFileReader, PdfFileWriter

PNG_PREFIX = "data:image/png;base64,"
MAX_IMAGE_BYTES = 2 * 1024 * 1024


def sha256(data):
    return hashlib.sha256(data or b"").hexdigest()


def _pages(reader):
    if hasattr(reader, "pages"):
        return list(reader.pages)
    return [reader.getPage(i) for i in range(reader.getNumPages())]


def _box(page):
    box = getattr(page, "mediabox", None) or page.mediaBox
    left = float(box[0])
    bottom = float(box[1])
    width = float(box[2]) - left
    height = float(box[3]) - bottom
    return left, bottom, width, height


def _merge(page, overlay):
    if hasattr(page, "merge_page"):
        page.merge_page(overlay)
    else:
        page.mergePage(overlay)


def _add(writer, page):
    if hasattr(writer, "add_page"):
        writer.add_page(page)
    else:
        writer.addPage(page)


def page_sizes(pdf_bytes):
    """[(width, height)] in points for each page."""
    if not pdf_bytes or b"%PDF-" not in pdf_bytes[:1024]:
        raise ValueError("not a PDF file")
    reader = PdfFileReader(io.BytesIO(pdf_bytes), strict=False)
    return [_box(p)[2:] for p in _pages(reader)]


def decode_png(data_url):
    """Return PNG bytes from a canvas data URL, or raise ValueError."""
    if not data_url or not data_url.startswith(PNG_PREFIX):
        raise ValueError("not a PNG data URL")
    raw = base64.b64decode(data_url[len(PNG_PREFIX):], validate=True)
    if len(raw) > MAX_IMAGE_BYTES or raw[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("invalid PNG")
    return raw


def _draw(c, item, left, bottom, width, height):
    """item: dict(x, y, w, h relative to the page, top-left origin; kind; text; image png bytes)."""
    x = left + item["x"] * width
    w = item["w"] * width
    h = item["h"] * height
    y = bottom + height - item["y"] * height - h
    if item.get("image"):
        img = ImageReader(io.BytesIO(item["image"]))
        c.drawImage(img, x, y, w, h, mask="auto", preserveAspectRatio=True, anchor="sw")
    elif item.get("kind") == "checkbox":
        if item.get("text"):
            c.setLineWidth(max(1, h / 10))
            c.line(x + w * 0.2, y + h * 0.5, x + w * 0.42, y + h * 0.22)
            c.line(x + w * 0.42, y + h * 0.22, x + w * 0.82, y + h * 0.82)
    elif item.get("text"):
        size = max(6, min(14, h * 0.7))
        c.setFont("Helvetica", size)
        c.drawString(x + 1, y + (h - size) / 2 + size * 0.2, item["text"])


def stamp(pdf_bytes, items, extra_pdfs=()):
    """Draw ``items`` (see _draw, plus 'page' 1-based) on the PDF and append ``extra_pdfs``."""
    reader = PdfFileReader(io.BytesIO(pdf_bytes), strict=False)
    writer = PdfFileWriter()
    for index, page in enumerate(_pages(reader), start=1):
        on_page = [i for i in items if i["page"] == index]
        if on_page:
            left, bottom, width, height = _box(page)
            buf = io.BytesIO()
            c = canvas.Canvas(buf, pagesize=(left + width, bottom + height))
            for item in on_page:
                _draw(c, item, left, bottom, width, height)
            c.save()
            overlay = _pages(PdfFileReader(io.BytesIO(buf.getvalue()), strict=False))[0]
            _merge(page, overlay)
        _add(writer, page)
    for extra in extra_pdfs:
        for page in _pages(PdfFileReader(io.BytesIO(extra), strict=False)):
            _add(writer, page)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def simple_pdf(lines, title=None):
    """A plain A4 PDF (fallback audit page, test documents). Latin-1 text only."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(595, 842))
    y = 800
    if title:
        c.setFont("Helvetica-Bold", 15)
        c.drawString(50, y, title)
        y -= 30
    c.setFont("Helvetica", 9)
    for line in lines:
        if y < 50:
            c.showPage()
            c.setFont("Helvetica", 9)
            y = 800
        c.drawString(50, y, str(line).encode("latin-1", "replace").decode("latin-1")[:120])
        y -= 14
    c.save()
    return buf.getvalue()


def signature_page(title, blocks, sig_h, line_h, block_w):
    """A4 page with a light frame for each block (x, y, label) given in page fractions (top-left origin).

    Labels are drawn only when they are Latin-1 (role names are shown to signers in their language anyway).
    """
    width, height = 595.0, 842.0
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(width, height))
    c.setFont("Helvetica-Bold", 13)
    c.drawString(0.08 * width, height - 0.08 * height, _latin(title)[:90])
    c.setStrokeColorRGB(0.6, 0.6, 0.6)
    c.setFillColorRGB(0.35, 0.35, 0.35)
    for x, y, label in blocks:
        left = x * width
        top = height - y * height
        c.setFont("Helvetica", 9)
        if _is_latin(label):
            c.drawString(left, top + 6, label)
        c.rect(left, top - sig_h * height, block_w * width, sig_h * height, stroke=1, fill=0)
        base = top - (sig_h + 0.012 + line_h) * height
        c.line(left, base, left + block_w * width, base)
        base_date = top - (sig_h + line_h + 0.02 + line_h) * height
        c.line(left, base_date, left + block_w * 0.5 * width, base_date)
    c.save()
    return buf.getvalue()


def _is_latin(text):
    try:
        (text or "").encode("latin-1")
        return True
    except UnicodeEncodeError:
        return False


def _latin(text):
    return (text or "").encode("latin-1", "replace").decode("latin-1")
