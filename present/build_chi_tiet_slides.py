"""Dựng bộ slide cho phần 3–9 của GA_DEMAND_DONG_CHI_TIET.md."""

import slides_c1
import slides_c2
import slides_c3
from slide_kit import Deck

OUT = "ga-slide_chi_tiet.pptx"


def main():
    deck = Deck(OUT)
    slides_c1.build(deck)
    slides_c2.build(deck)
    slides_c3.build(deck)
    deck.save()
    print(f"{deck.n} slides -> {OUT}")


if __name__ == "__main__":
    main()
