"""Dựng bài trình bày GA cho bài toán demand động.

    python present/build_dynamic_slides.py

Sinh ra present/ga-slide_dynamic.pptx — bản thay thế cho ga-slide_present.pptx,
đã sửa nội dung từng trang cho đúng với GA cuốn chiếu và bổ sung phần dữ liệu,
vòng lặp thời gian và kết quả.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from slide_kit import Deck  # noqa: E402
import slides_a  # noqa: E402
import slides_b  # noqa: E402


def main():
    out = HERE / "ga-slide_dynamic.pptx"
    deck = Deck(str(out))
    slides_a.build(deck)
    slides_b.build(deck)
    deck.save()
    print(f"{deck.n} slides -> {out}")


if __name__ == "__main__":
    main()
