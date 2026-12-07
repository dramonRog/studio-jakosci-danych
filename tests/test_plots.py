from __future__ import annotations

import pandas as pd
import pytest
from matplotlib.figure import Figure

from src.plots import (
    build_figure,
    categorical_columns,
    correlation_columns,
    histogram_figure,
    numeric_columns,
)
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


def test_constant_column_is_blocked() -> None:
    session = DataSession(pd.DataFrame({"c": [5, 5, 5], "v": [1, 2, 3]}))
    with pytest.raises(ValueError, match="stała"):
        build_figure(session, "histogram", column="c")
    with pytest.raises(ValueError, match="stała"):
        build_figure(session, "scatter", x="c", y="v")


def test_bar_rejects_too_many_categories() -> None:
    session = DataSession(pd.DataFrame({"id": [f"k{i}" for i in range(50)]}))
    with pytest.raises(ValueError, match="unikalnych"):
        build_figure(session, "bar", column="id")


def test_box_by_skips_missing_groups() -> None:
    session = DataSession(
        pd.DataFrame({"v": [1.0, 2.0, 3.0, 4.0], "g": ["a", "b", None, "a"]})
    )
    fig = build_figure(session, "box", column="v", by="g")
    labels = [t.get_text() for t in fig.axes[0].get_xticklabels()]
    assert "nan" not in labels


def test_bar_keeps_interval_order() -> None:
    session = DataSession(pd.DataFrame({"age": [5, 15, 25, 45, 45]}))
    session.bin_column("age", [0, 10, 20, 30, 52])
    fig = build_figure(session, "bar", column="age_group")
    labels = [t.get_text() for t in fig.axes[0].get_xticklabels()]
    assert labels == ["[0, 10]", "(10, 20]", "(20, 30]", "(30, 52]"]


def test_column_type_helpers_skip_flag_columns() -> None:
    frame = pd.DataFrame(
        {"v": [1.0, 2.0], "t": ["a", "b"], "is_outlier_v": [False, True]}
    )
    assert numeric_columns(frame) == ["v"]
    assert categorical_columns(frame) == ["t", "is_outlier_v"]


def test_correlation_uses_numeric_text_and_skips_constant() -> None:
    frame = pd.DataFrame(
        {
            "x": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0],
            "y_text": ["2", "4", "6", "8", "10", "12", "14", "16", "18", "20", "brak"],
            "const": [7.0] * 11,
            "is_outlier_x": [False] * 10 + [True],
        }
    )
    assert correlation_columns(frame) == ["x", "y_text"]
    fig = build_figure(DataSession(frame), "correlation")
    labels = [t.get_text() for t in fig.axes[0].get_xticklabels()]
    assert labels == ["x", "y_text"]
