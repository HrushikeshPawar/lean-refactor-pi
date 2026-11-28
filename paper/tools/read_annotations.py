# /// script
# dependencies = ["pymupdf"]
# ///
"""Print every annotation in a reviewed PDF: page, type, the text it marks, and the note."""
import sys

import pymupdf as fitz

doc = fitz.open(sys.argv[1])
count = 0
for page in doc:
    for annot in page.annots() or []:
        count += 1
        kind = annot.type[1]
        note = (annot.info.get("content") or "").strip()
        marked = ""
        if kind in ("Highlight", "Underline", "StrikeOut", "Squiggly"):
            quads = annot.vertices or []
            rects = [fitz.Quad(quads[i:i + 4]).rect for i in range(0, len(quads), 4)]
            marked = " ".join(page.get_textbox(r).strip() for r in rects)
        print(f"p{page.number + 1} [{kind}]" + (f' marked: "{marked}"' if marked else ""))
        if note:
            print(f"    note: {note}")
print(f"{count} annotations")
