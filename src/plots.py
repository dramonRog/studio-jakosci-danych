"""Budowa wykresów Matplotlib/Seaborn na podstawie DataSession."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.figure import Figure

from src.session import DataSession

SUPPORTED_CHARTS = ("histogram", "scatter", "box", "bar", "correlation")
MAX_CATEGORIES = 30
MAX_HISTOGRAM_BINS = 60
# Kolumna tekstowa jest traktowana jako liczbowa, gdy tyle niepustych wartości to liczby.
NUMERIC_TEXT_RATIO = 0.9


def is_numeric_series(series: pd.Series) -> bool:
    if (
        pd.api.types.is_bool_dtype(series)
        or isinstance(series.dtype, pd.CategoricalDtype)
        or pd.api.types.is_datetime64_any_dtype(series)
    ):
        return False
    non_null = series.dropna()
    if non_null.empty:
        return False
    if pd.api.types.is_numeric_dtype(series):
        return True
    converted = pd.to_numeric(non_null, errors="coerce")
    return bool(converted.notna().mean() >= NUMERIC_TEXT_RATIO)


def numeric_columns(frame: pd.DataFrame) -> list[str]:
    return [str(name) for name in frame.columns if is_numeric_series(frame[name])]


def categorical_columns(frame: pd.DataFrame) -> list[str]:
    numeric = set(numeric_columns(frame))
    return [str(name) for name in frame.columns if str(name) not in numeric]


def _require_column(session: DataSession, column: str) -> None:
    if column not in session.current.columns:
        raise ValueError(f"Brak kolumny: {column}")


def _require_variation(values: pd.Series, column: str) -> None:
    if values.nunique() < 2:
        raise ValueError(
            f"Kolumna '{column}' jest stała — wykres nie niesie informacji"
        )


def _require_category_limit(values: pd.Series, column: str) -> None:
    count = int(values.nunique(dropna=True))
    if count > MAX_CATEGORIES:
        raise ValueError(
            f"Kolumna '{column}' ma {count} unikalnych wartości "
            f"(limit {MAX_CATEGORIES}) — wybierz kolumnę kategoryczną"
        )


def _numeric_series(session: DataSession, column: str) -> pd.Series:
    if not _is_numeric_column(session, column):
        raise ValueError(f"Kolumna '{column}' nie zawiera danych liczbowych")
    values = pd.to_numeric(session.current[column], errors="coerce").dropna()
    _require_variation(values, column)
    return values


def _is_numeric_column(session: DataSession, column: str) -> bool:
    _require_column(session, column)
    return is_numeric_series(session.current[column])


def _categorical_series(session: DataSession, column: str) -> pd.Series:
    _require_column(session, column)
    values = session.current[column].dropna().astype(str)
    if values.empty:
        raise ValueError(f"Kolumna '{column}' nie zawiera danych kategorycznych")
    _require_category_limit(values, column)
    return values


def histogram_figure(session: DataSession, column: str) -> Figure:
    """Histogram rozkładu kolumny liczbowej. Zwraca Figure (do pliku lub GUI)."""
    data = _numeric_series(session, column)

    edges = np.histogram_bin_edges(data, bins="auto")
    bins = edges if len(edges) <= MAX_HISTOGRAM_BINS + 1 else MAX_HISTOGRAM_BINS

    fig = Figure(figsize=(7, 4), dpi=100)
    ax = fig.add_subplot()
    ax.hist(data, bins=bins, edgecolor="white")
    ax.set(
        title=f"Rozkład: {column}",
        xlabel=column,
        ylabel="Liczba rekordów",
    )
    fig.tight_layout()
    return fig


def scatter_figure(session: DataSession, x: str, y: str) -> Figure:
    """Wykres punktowy dwóch kolumn liczbowych."""
    if not _is_numeric_column(session, x):
        raise ValueError(f"Kolumna X '{x}' musi być numeryczna")
    if not _is_numeric_column(session, y):
        raise ValueError(f"Kolumna Y '{y}' musi być numeryczna")

    frame = session.current[[x, y]].copy()
    frame[x] = pd.to_numeric(frame[x], errors="coerce")
    frame[y] = pd.to_numeric(frame[y], errors="coerce")
    frame = frame.dropna()
    if frame.empty:
        raise ValueError(f"Brak wspólnych danych liczbowych dla '{x}' i '{y}'")
    _require_variation(frame[x], x)
    _require_variation(frame[y], y)

    fig = Figure(figsize=(7, 4), dpi=100)
    ax = fig.add_subplot()
    sns.scatterplot(data=frame, x=x, y=y, ax=ax, alpha=0.75)
    ax.set(
        title=f"Zależność: {y} vs {x}",
        xlabel=x,
        ylabel=y,
    )
    fig.tight_layout()
    return fig


def box_figure(session: DataSession, column: str, by: str | None = None) -> Figure:
    """
    Wykres pudełkowy kolumny liczbowej.
    Opcjonalnie grupowanie po kolumnie kategorycznej (`by`).
    """
    if not _is_numeric_column(session, column):
        raise ValueError(f"Kolumna '{column}' musi być numeryczna")

    if by is None:
        data = _numeric_series(session, column)
        frame = pd.DataFrame({column: data})
        fig = Figure(figsize=(7, 4), dpi=100)
        ax = fig.add_subplot()
        sns.boxplot(data=frame, y=column, ax=ax)
        ax.set(title=f"Box plot: {column}", xlabel="", ylabel=column)
    else:
        _require_column(session, by)
        frame = session.current[[column, by]].copy()
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
        frame = frame.dropna()
        frame[by] = frame[by].astype(str)
        if frame.empty:
            raise ValueError(
                f"Brak danych do box plot dla '{column}' grupowanych po '{by}'"
            )
        _require_variation(frame[column], column)
        _require_category_limit(frame[by], by)
        present = set(frame[by])
        order = [c for c in _category_order(session.current[by]) if c in present]
        fig = Figure(figsize=(8, 4), dpi=100)
        ax = fig.add_subplot()
        sns.boxplot(data=frame, x=by, y=column, order=order, ax=ax)
        ax.set(
            title=f"Box plot: {column} wg {by}",
            xlabel=by,
            ylabel=column,
        )
        ax.tick_params(axis="x", rotation=20)

    fig.tight_layout()
    return fig


def _category_order(series: pd.Series) -> list[str]:
    """Kolejność kategorii: zdefiniowana (np. przedziały) albo alfabetyczna."""
    if isinstance(series.dtype, pd.CategoricalDtype):
        return [str(c) for c in series.cat.categories]
    return sorted(series.dropna().astype(str).unique())


def bar_figure(session: DataSession, column: str) -> Figure:
    """Wykres słupkowy liczby wystąpień kategorii."""
    values = _categorical_series(session, column)
    order = _category_order(session.current[column])
    counts = values.value_counts().reindex(order, fill_value=0)

    fig = Figure(figsize=(7, 4), dpi=100)
    ax = fig.add_subplot()
    sns.barplot(x=counts.index.astype(str), y=counts.values, ax=ax)
    ax.set(
        title=f"Liczebność kategorii: {column}",
        xlabel=column,
        ylabel="Liczba rekordów",
    )
    ax.tick_params(axis="x", rotation=20)
    fig.tight_layout()
    return fig


def build_figure(session: DataSession, chart_type: str, **params) -> Figure:
    """
    Buduje wykres na podstawie parametrów.

    chart_type: histogram | scatter | box | bar | correlation
    params zależą od typu, np.:
      - histogram: column=
      - scatter: x=, y=
      - box: column=, by= (opcjonalnie)
      - bar: column=
      - correlation: brak parametrów
    """
    kind = chart_type.strip().lower()
    if kind not in SUPPORTED_CHARTS:
        raise ValueError(
            f"Nieobsługiwany typ wykresu: {chart_type!r}. "
            f"Dozwolone: {', '.join(SUPPORTED_CHARTS)}"
        )

    if kind == "histogram":
        column = params.get("column")
        if not column:
            raise ValueError("histogram wymaga parametru column=")
        return histogram_figure(session, column)

    if kind == "scatter":
        x = params.get("x")
        y = params.get("y")
        if not x or not y:
            raise ValueError("scatter wymaga parametrów x= oraz y=")
        return scatter_figure(session, x, y)

    if kind == "box":
        column = params.get("column")
        if not column:
            raise ValueError("box wymaga parametru column=")
        return box_figure(session, column, by=params.get("by"))

    if kind == "correlation":
        return correlation_figure(session)

    # bar
    column = params.get("column")
    if not column:
        raise ValueError("bar wymaga parametru column=")
    return bar_figure(session, column)


def save_figure(fig: Figure, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, bbox_inches="tight")


def correlation_columns(frame: pd.DataFrame) -> list[str]:
    """Te same kolumny co dla histogramu/scatter (liczby, także zapisane jako tekst)."""
    return [c for c in numeric_columns(frame) if frame[c].nunique(dropna=True) >= 2]


def _numeric_frame(session: DataSession) -> pd.DataFrame:
    """Ramka kolumn liczbowych; wpisy nieliczbowe (np. „brak”) stają się NaN."""
    columns = correlation_columns(session.current)
    if len(columns) < 2:
        raise ValueError(
            "Do korelacji potrzebne są co najmniej 2 niestałe kolumny liczbowe"
        )
    return session.current[columns].apply(pd.to_numeric, errors="coerce")


def correlation_figure(session: DataSession, title_suffix: str = "") -> Figure:
    """Heatmapa korelacji Pearsona dla kolumn liczbowych."""
    numeric = _numeric_frame(session)
    corr = numeric.corr(numeric_only=True)

    fig = Figure(figsize=(8, 6), dpi=100)
    ax = fig.add_subplot()
    sns.heatmap(
        corr,
        ax=ax,
        cmap="coolwarm",
        center=0,
        annot=True,
        fmt=".2f",
        square=True,
        cbar_kws={"shrink": 0.8},
    )
    title = "Macierz korelacji (Pearson)"
    if title_suffix:
        title = f"{title} ({title_suffix})"
    ax.set_title(title)
    fig.tight_layout()
    return fig


def export_standard_charts(
    session: DataSession,
    out_dir: Path,
    stage: str,
    specs: Sequence[tuple[str, str, dict]],
) -> list[Path]:
    """
    Zapisuje zestaw wykresów (stem, typ, parametry) dla etapu before/after.
    stage trafia do nazwy pliku i tytułu.
    """
    saved: list[Path] = []
    for stem, chart_type, params in specs:
        fig = build_figure(session, chart_type, **params)
        if fig.axes:
            base_title = fig.axes[0].get_title()
            fig.axes[0].set_title(f"{base_title} ({stage})")
        path = out_dir / f"{stem}_{stage}.png"
        save_figure(fig, path)
        saved.append(path)
    return saved


def export_correlation_chart(
    session: DataSession,
    out_dir: Path,
    stage: str,
) -> Path:
    fig = correlation_figure(session, title_suffix=stage)
    path = out_dir / f"correlation_{stage}.png"
    save_figure(fig, path)
    return path


def write_correlation_notes(
    path: Path,
    before_session: DataSession,
    after_session: DataSession,
    pair: tuple[str, str],
) -> None:
    """Krótka interpretacja korelacji — bez mylenia z przyczynowością."""
    before_corr = _numeric_frame(before_session).corr(numeric_only=True)
    after_corr = _numeric_frame(after_session).corr(numeric_only=True)

    before_val = (
        float(before_corr.loc[pair[0], pair[1]])
        if pair[0] in before_corr.columns and pair[1] in before_corr.columns
        else float("nan")
    )
    after_val = (
        float(after_corr.loc[pair[0], pair[1]])
        if pair[0] in after_corr.columns and pair[1] in after_corr.columns
        else float("nan")
    )

    lines = [
        "Notatki korelacji (Pearson)",
        "",
        f"Para podsumowana: {pair[0]} vs {pair[1]}",
        f"- before: {before_val:.3f}",
        f"- after:  {after_val:.3f}",
        "",
        "Interpretacja:",
        "- Współczynnik korelacji opisuje siłę i kierunek związku liniowego",
        "  między zmiennymi, a nie to, że jedna zmienna powoduje drugą.",
        f"- Nawet wysoka korelacja {pair[0]}–{pair[1]} nie oznacza przyczynowości:",
        "  na cenę wpływają też lokalizacja, wiek zabudowy, podaż itd.",
        "- Porównanie before/after pokazuje, jak czyszczenie danych zmienia",
        "  obraz zależności (np. po usunięciu błędnych zakresów), ale nadal",
        "  nie uprawnia do wniosków przyczynowo-skutkowych.",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
