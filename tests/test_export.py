from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.plots import build_figure, save_figure
from src.session import DataSession


def test_cleaned_csv_roundtrip(tmp_path: Path) -> None:
    frame = pd.DataFrame(
        {
            "x": [1.0, 1.0, 2.0],
            "y": [3.0, 3.0, 4.0],
        }
    )
    session = DataSession(frame)
    session.drop_exact_duplicates()

    out = tmp_path / "cleaned.csv"
    session.current.to_csv(out, index=False)

    reloaded = DataSession.from_csv(out)
    assert reloaded.current.shape == session.current.shape
    assert list(reloaded.current.columns) == list(session.current.columns)
    pd.testing.assert_frame_equal(
        reloaded.current.reset_index(drop=True),
        session.current.reset_index(drop=True),
    )


def test_save_figure_png_and_pdf(tmp_path: Path) -> None:
    session = DataSession(
        pd.DataFrame({"income": [1.0, 2.0, 3.0, 4.0], "region": ["a", "b", "a", "b"]})
    )
    fig = build_figure(session, "histogram", column="income")

    png_path = tmp_path / "chart.png"
    pdf_path = tmp_path / "chart.pdf"
    save_figure(fig, png_path)
    save_figure(fig, pdf_path)

    assert png_path.is_file() and png_path.stat().st_size > 0
    assert pdf_path.is_file() and pdf_path.stat().st_size > 0


@pytest.mark.parametrize(
    ("suffix", "signature"),
    [(".png", b"\x89PNG"), (".pdf", b"%PDF"), (".svg", b"<svg")],
)
def test_saved_figure_has_valid_format(
    tmp_path: Path, suffix: str, signature: bytes
) -> None:
    """Plik wykresu ma nagłówek właściwego formatu (da się go otworzyć)."""
    session = DataSession(pd.DataFrame({"x": [1.0, 2.0, 3.0], "y": [2.0, 1.0, 3.0]}))
    fig = build_figure(session, "scatter", x="x", y="y")

    path = tmp_path / f"chart{suffix}"
    save_figure(fig, path)

    head = path.read_bytes()[:4096]
    assert signature in head
