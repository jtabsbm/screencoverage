"""Minimal pure-Python PDF writer — no external dependencies.

Supports what a coverage report needs: multi-page letter documents,
Helvetica/Helvetica-Bold/Courier fonts at any size, colored fill rects,
text wrapping, and simple horizontal rules. Produces a valid PDF 1.3 file
with correct xref offsets (verified against macOS Preview and pdftotext).
"""

from __future__ import annotations

import zlib

PAGE_W, PAGE_H = 612, 792  # US Letter, points

HELV = "F1"        # Helvetica
HELV_BOLD = "F2"   # Helvetica-Bold
COURIER = "F3"     # Courier

_EOL = "\r\n"


_CHAR_MAP = {
    "\u2014": "-", "\u2013": "-", "\u2212": "-",
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u2026": "...", "\u2022": "-", "\u00b7": "\u00b7",
    "\u2192": "->", "\u2705": "OK", "\u26a0": "!",
    "\ud83c\udfac": "", "\ud83c\udf9e": "",
}


def _esc(s: str) -> str:
    for k, v in _CHAR_MAP.items():
        s = s.replace(k, v)
    s = (s.replace("\\", r"\\").replace("(", r"\(")
          .replace(")", r"\)").replace("\r", " ").replace("\n", " "))
    return s.encode("latin-1", "replace").decode("latin-1")


def _char_w(font: str, size: float) -> float:
    return size * (0.6 if font != COURIER else 0.6)


def _wrap(text: str, font: str, size: float, max_width: float) -> list[str]:
    """Greedy word wrap using Helvetica AFM widths (approximation)."""
    avg = size * (0.60 if font != COURIER else 0.60)
    if max_width <= 0:
        return [text]
    words = text.split()
    if not words:
        return [""]
    lines, cur = [], ""
    for w in words:
        candidate = f"{cur} {w}".strip()
        if len(candidate) * avg <= max_width or not cur:
            cur = candidate
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


class PDFWriter:
    """Streaming PDF builder. Call text()/rule()/rect() with absolute coords,
    then finish()."""

    def __init__(self, title: str = "Report"):
        self.title = title
        self.pages: list[list[str]] = [[]]
        self._page_break_pending = False

    # ------------------------------------------------------------------ #
    @property
    def _page(self) -> list[str]:
        return self.pages[-1]

    def _new_page(self) -> None:
        self.pages.append([])
        hook = getattr(self, "_on_new_page", None)
        if hook:
            hook()

    # ------------------------------------------------------------------ #
    def text(self, x: float, y: float, s: str, font: str = HELV,
             size: float = 10, color=(0, 0, 0), align: str = "left",
             max_width: float | None = None,
             paginate: bool = True) -> float:
        """Draw text. Returns the y coordinate below the last line drawn.
        If max_width is given, wraps and auto-paginates (unless
        paginate=False, used for headers/footers)."""
        r, g, b = color
        if max_width is not None:
            lines = _wrap(s, font, size, max_width)
        else:
            lines = [s]
        cur = y
        for line in lines:
            if paginate and cur < 40:  # bottom margin -> new page
                self._new_page()
                cur = PAGE_H - 60
            lx = x
            if align == "right":
                lx = x - len(line) * _char_w(font, size)
            elif align == "center":
                lx = x - len(line) * _char_w(font, size) / 2
            op = (f"BT /{font} {size:.1f} Tf {r} {g} {b} rg "
                  f"{lx:.1f} {cur:.1f} Td ({_esc(line)}) Tj ET")
            self._page.append(op)
            cur -= size * 1.35
        return cur

    # ------------------------------------------------------------------ #
    def rule(self, x: float, y: float, w: float, thickness: float = 0.7,
             color=(0.8, 0.8, 0.8)) -> None:
        r, g, b = color
        self._page.append(
            f"{r} {g} {b} RG {thickness:.1f} w {x:.1f} {y:.1f} m "
            f"{x + w:.1f} {y:.1f} l S")

    # ------------------------------------------------------------------ #
    def rect(self, x: float, y: float, w: float, h: float,
             color=(0.95, 0.95, 0.95)) -> None:
        r, g, b = color
        self._page.append(f"{r} {g} {b} rg {x:.1f} {y:.1f} {w:.1f} {h:.1f} re f")

    # ------------------------------------------------------------------ #
    def _objects(self) -> list[bytes]:
        n_pages = len(self.pages)
        # Layout: 1 catalog, 2 page tree, 3..(2+N) pages, then 3 fonts,
        # then N content streams. Compute bases first so page /Contents
        # and /Font refs are exact.
        font_base = 3 + n_pages          # F1, F1+1, F1+2
        content_base = font_base + 3     # contents for page 0..N-1
        objs: list[bytes] = []

        def add(body: str | bytes) -> int:
            objs.append(body.encode() if isinstance(body, str) else body)
            return len(objs)

        # 1: catalog
        add("<< /Type /Catalog /Pages 2 0 R >>")
        # 2: page tree
        kids = " ".join(f"{3 + i} 0 R" for i in range(n_pages))
        add(f"<< /Type /Pages /Kids [{kids}] /Count {n_pages} >>")
        # pages
        for i in range(n_pages):
            add(f"<< /Type /Page /Parent 2 0 R "
                f"/MediaBox [0 0 {PAGE_W} {PAGE_H}] "
                f"/Resources << /Font << /F1 {font_base} 0 R "
                f"/F2 {font_base + 1} 0 R /F3 {font_base + 2} 0 R >> >> "
                f"/Contents {content_base + i} 0 R >>")
        # fonts
        add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
        add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")
        add("<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>")
        # contents
        for page in self.pages:
            stream = _EOL.join(page)
            comp = zlib.compress(stream.encode("latin-1", "replace"))
            add(b"<< /Length " + str(len(comp)).encode() +
                b" /Filter /FlateDecode >>" + _EOL.encode() +
                b"stream" + _EOL.encode() + comp + _EOL.encode() + b"endstream")
        return objs

    # ------------------------------------------------------------------ #
    def finish(self) -> bytes:
        objs = self._objects()
        out = bytearray()
        out += b"%PDF-1.3\n%\xe2\xe3\xcf\xd3\n"
        offsets = [0]
        for i, body in enumerate(objs, 1):
            offsets.append(len(out))
            out += f"{i} 0 obj{_EOL}".encode()
            out += body + _EOL.encode()
            out += b"endobj" + _EOL.encode()
        xref_pos = len(out)
        n = len(objs) + 1
        out += f"xref{_EOL}0 {n}{_EOL}".encode()
        out += b"0000000000 65535 f \n"
        for off in offsets[1:]:
            out += f"{off:010d} 00000 n \n".encode()
        out += (f"trailer{_EOL}<< /Size {n} /Root 1 0 R >>{_EOL}"
                f"startxref{_EOL}{xref_pos}{_EOL}%%EOF").encode()
        return bytes(out)


def save(writer: PDFWriter, path) -> None:
    with open(path, "wb") as f:
        f.write(writer.finish())
