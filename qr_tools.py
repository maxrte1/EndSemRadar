"""
qr_tools.py - QR codes for EndSemRadar (optional feature).

The QR *encoding* is done by the third-party `qrcode` package:
        pip install qrcode
Everything else (drawing in the terminal, saving a PNG, shortening the plan text) is plain Python.
If the package is missing the rest of the program works normally and shows a friendly message.
"""
import os
import struct
import zlib

REPO_URL = "https://github.com/maxrte1/EndSemRadar/tree/main"
PLAN_TEXT_LIMIT = 260          # bytes; keeps the QR small enough to scan from a terminal


class QRUnavailable(Exception):
    """Raised when the qrcode package is not installed."""


def _encode_with_qrcode(text):
    """Return the QR as a list of rows of booleans (True = dark module), including a quiet-zone border."""
    try:
        import qrcode
    except ImportError:
        raise QRUnavailable("QR codes need the 'qrcode' package.  Install it with:  pip install qrcode")
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=4)
    qr.add_data(text)
    qr.make(fit=True)
    return qr.get_matrix()


def make_matrix(text):
    return _encode_with_qrcode(text)


# ------------------------------------------------------------------ what goes into the plan QR

def plan_text(plan, limit=PLAN_TEXT_LIMIT):
    """A short plain-text version of today's plan that fits in a small QR code."""
    def build(topics_each):
        lines = [f"EndSemRadar {plan['date'].strftime('%d %b')} - {plan['total_hours']:g}h"]
        for i, p in enumerate(plan["rows"], start=1):
            line = f"{i}. {p['name']} {p['hours']:g}h"
            names = "whole syllabus" if p.get("subject_mode") else ", ".join(t["topic"] for t in p["topics"][:topics_each])
            if names and topics_each:
                line += f": {names}"
            lines.append(line)
        return "\n".join(lines)

    for n in (2, 1, 0):
        text = build(n)
        if len(text.encode("utf-8")) <= limit:
            return text
    return build(0)[:limit]


# ------------------------------------------------------------------ drawing

def terminal_lines(matrix, use_color=True):
    """Lines of text that draw the QR in a terminal (dark modules on a white background).

    With colour, two QR rows share one text row using the half-block character, and the
    colours are set explicitly so it works on dark and light terminals.
    """
    width = len(matrix[0])
    lines = []
    if use_color:
        for r in range(0, len(matrix), 2):
            top = matrix[r]
            bottom = matrix[r + 1] if r + 1 < len(matrix) else [False] * width
            row = "".join(f"\x1b[{'30' if t else '97'};{'40' if b else '107'}m▀" for t, b in zip(top, bottom))
            lines.append("    " + row + "\x1b[0m")
    else:                                   # no colour: assumes a dark terminal
        for row in matrix:
            lines.append("    " + "".join("  " if dark else "██" for dark in row))
    return lines


def save_png(matrix, path, scale=10):
    """Write the QR as a black-and-white PNG using only the standard library."""
    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    raw = bytearray()
    for row in matrix:
        scan = b"\x00" + b"".join((b"\x00" if dark else b"\xff") * scale for dark in row)
        raw += scan * scale
    width, height = len(matrix[0]) * scale, len(matrix) * scale
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return path
