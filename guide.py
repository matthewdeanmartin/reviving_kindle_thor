"""Generate a small offline book to test a fresh KOReader installation."""

from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
import sys


def build(path):
    pages = [
        (
            "Your Fire, offline",
            "This book is stored on your Fire. You can read it with Wi-Fi turned off. No Amazon sign-in is needed.",
            "Tap the right side of the page to go forward. Tap the left side to go back.",
        ),
        (
            "Find your books",
            "Tap the top edge to open the reading menu. Use the file browser to choose another book. If you see only this guide, go up one folder to internal storage.",
            "Try Books, Documents and Download. KOReader opens ordinary EPUBs and PDFs. Protected purchases may still need the original reading app.",
        ),
        (
            "Add a book from Windows",
            "Connect the Fire with a data cable and unlock it. In File Explorer, open This PC, then Fire, then Internal storage. Copy a DRM-free EPUB or PDF into Reading.",
            "Wait for the copy to finish. On the Fire, open KOReader and browse to Reading. You can keep using this folder without a store or a subscription.",
        ),
        (
            "Make it comfortable",
            "In an EPUB, tap near the bottom of the screen to find text settings. Try a larger font and adjust the margins.",
            "To continue later, open KOReader from the Fire’s Apps screen. Recent books are available in History.",
        ),
    ]
    with ZipFile(path, "x", compression=ZIP_DEFLATED) as z:
        z.writestr("mimetype", "application/epub+zip", compress_type=ZIP_STORED)
        z.writestr(
            "META-INF/container.xml",
            '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>',
        )
        items = spine = links = ""
        for i, (title, p1, p2) in enumerate(pages, 1):
            items += (
                f'<item id="p{i}" href="{i}.xhtml" media-type="application/xhtml+xml"/>'
            )
            spine += f'<itemref idref="p{i}"/>'
            links += f'<li><a href="{i}.xhtml">{title}</a></li>'
            z.writestr(
                f"{i}.xhtml",
                f'<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="en"><head><title>{title}</title></head><body><p>FIRE HDX   /   {i} of 4</p><h1>{title}</h1><p>{p1}</p><p>{p2}</p></body></html>',
            )
        z.writestr(
            "nav.xhtml",
            f'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>Contents</title></head><body><nav epub:type="toc"><ol>{links}</ol></nav></body></html>',
        )
        z.writestr(
            "book.opf",
            f'<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">urn:uuid:2bdf22ce-8536-48e4-bd77-c69e3a1ec8ca</dc:identifier><dc:title>Your Fire, offline</dc:title><dc:language>en</dc:language><meta property="dcterms:modified">2026-12-26T00:00:00Z</meta></metadata><manifest><item id="nav" href="nav.xhtml" properties="nav" media-type="application/xhtml+xml"/>{items}</manifest><spine>{spine}</spine></package>',
        )


if __name__ == "__main__":
    build(Path(sys.argv[1]))
