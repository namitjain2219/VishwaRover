"""Task 5.1 - make a PRINTABLE calibration board at exact real-world size (A4 PDF).

Run:   python -m calibration.make_board            (uses calibration settings in config.yaml)
Output: calibration/boards/<board>.pdf  (+ a .png preview)

PRINTING (important - calibration is only as good as the board):
  * print at 100% / "Actual size" (NOT "fit to page")
  * glue it completely FLAT on stiff board (foam board, thick cardboard, acrylic, a clipboard)
  * measure one square with a ruler / calipers and write the REAL size into config.yaml -> square_mm
  * keep it clean and unbent; matte paper is best (no shiny reflections)
"""
from __future__ import annotations

import cv2
import matplotlib

matplotlib.use("Agg")                      # no window needed
import matplotlib.pyplot as plt            # noqa: E402

from calibration.boards import Board       # noqa: E402
from common.config import ROOT, load_config  # noqa: E402

A4_MM = (297.0, 210.0)                     # landscape
MM_PER_INCH = 25.4


def make_pdf(board: Board, out_dir=None) -> tuple:
    out_dir = out_dir or ROOT / "calibration" / "boards"
    out_dir.mkdir(parents=True, exist_ok=True)
    name = f"{board.kind}_{board.sx}x{board.sy}_{board.square * 1000:g}mm"
    w_mm, h_mm = board.sx * board.square * 1000, board.sy * board.square * 1000
    if w_mm > A4_MM[0] - 20 or h_mm > A4_MM[1] - 25:
        raise ValueError(f"board is {w_mm:.0f} x {h_mm:.0f} mm - too big for A4 landscape; use smaller squares")

    img = board.render(px_per_mm=12.0, margin_squares=0.0)        # high resolution (~300 dpi)
    fig = plt.figure(figsize=(A4_MM[0] / MM_PER_INCH, A4_MM[1] / MM_PER_INCH))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, A4_MM[0])
    ax.set_ylim(A4_MM[1], 0)                                       # y down, like an image
    ax.axis("off")
    x0, y0 = (A4_MM[0] - w_mm) / 2, (A4_MM[1] - h_mm) / 2 + 5
    # extent in millimetres = exact physical size on paper
    ax.imshow(img, cmap="gray", vmin=0, vmax=255, extent=(x0, x0 + w_mm, y0 + h_mm, y0), interpolation="nearest")
    ax.text(A4_MM[0] / 2, 8, f"Vishwa Rover calibration board - {board.describe()}  - PRINT AT 100% (actual size)",
            ha="center", va="center", fontsize=9)
    ax.text(A4_MM[0] / 2, A4_MM[1] - 6,
            f"Check: this line must measure exactly 100 mm. Measure a square and set square_mm in config.yaml.",
            ha="center", va="center", fontsize=8)
    ax.plot([A4_MM[0] / 2 - 50, A4_MM[0] / 2 + 50], [A4_MM[1] - 11, A4_MM[1] - 11], color="black", lw=1)
    pdf = out_dir / f"{name}.pdf"
    fig.savefig(pdf)
    plt.close(fig)
    png = out_dir / f"{name}_preview.png"
    cv2.imwrite(str(png), board.render(px_per_mm=2.0))
    return pdf, png


def main() -> None:
    board = Board.from_config(load_config())
    pdf, png = make_pdf(board)
    print(f"board: {board.describe()}")
    print(f"printable PDF: {pdf}")
    print(f"preview:       {png}")
    print("Print at 100% (Actual size), check the 100 mm line with a ruler, glue flat on stiff board.")


if __name__ == "__main__":
    main()
