from __future__ import annotations

import pandas as pd
import pytest
from matplotlib.figure import Figure

from src.plots import build_figure, histogram_figure
from src.session import DataSession


@pytest.fixture
def plot_session() -> DataSession:
    frame = pd.DataFrame(
        {
            "income": [1.0, 2.0, 3.0, 4.0, 5.0],
            "price": [10.0, 20.0, 30.0, 40.0, 50.0],
            "region": ["N", "S", "N", "E", "S"],
        }
    )
    return DataSession(frame)


def test_histogram_figure_returns_figure(plot_session: DataSession) -> None:
    fig = histogram_figure(plot_session, "income")
    assert isinstance(fig, Figure)
    assert fig.axes
    assert "income" in fig.axes[0].get_xlabel()


def test_build_figure_all_types(plot_session: DataSession) -> None:
    specs = [
        ("histogram", {"column": "income"}),
        ("scatter", {"x": "income", "y": "price"}),
        ("box", {"column": "price", "by": "region"}),
        ("bar", {"column": "region"}),
    ]
    for chart_type, params in specs:
        fig = build_figure(plot_session, chart_type, **params)
        assert isinstance(fig, Figure)


def test_histogram_rejects_non_numeric(plot_session: DataSession) -> None:
    with pytest.raises(ValueError, match="liczbowych|numerycz"):
        build_figure(plot_session, "histogram", column="region")


def test_scatter_rejects_categorical_axis(plot_session: DataSession) -> None:
    with pytest.raises(ValueError, match="numerycz"):
        build_figure(plot_session, "scatter", x="region", y="price")


def test_unknown_chart_type(plot_session: DataSession) -> None:
    with pytest.raises(ValueError, match="Nieobsługiwany"):
        build_figure(plot_session, "pie", column="region")
