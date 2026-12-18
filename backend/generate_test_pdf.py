"""Generate a comparison PDF from the bundled reference and two new passages."""
from pathlib import Path

import pymupdf as fitz

root = Path(__file__).resolve().parent
with fitz.open(root / "sample_paper.pdf") as doc:
    source = doc[0].get_text().strip()

texts = [
    source,
    "A new system detects plagiarism by comparing meaning. Conventional lexical tools "
    "can miss rewritten ideas when the author swaps words or changes the sentence structure.",
    "A rover collected volcanic rock samples on Mars. Scientists examined the minerals "
    "to determine whether liquid water once flowed through the crater.",
]

if __name__ == "__main__":
    with fitz.open() as doc:
        for text in texts:
            page = doc.new_page()
            page.insert_textbox((50, 50, 540, 740), text, fontsize=12)
        doc.save(root / "mixed_results_test.pdf")
