"""Automatyczny test dymny GUI (Tkinter).

Okna dialogowe (wybór pliku, komunikaty) są podmieniane przez monkeypatch,
więc test nie wymaga klikania. Bez środowiska graficznego (np. serwer CI bez
DISPLAY) testy są pomijane — wtedy obowiązuje checklista
reports/gui_manual_tests.md.
"""

from __future__ import annotations

from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")

from tkinter import filedialog, messagebox  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "raw" / "california_housing_dirty.csv"
BAD_ROW = ROOT / "data" / "test" / "bad_row.csv"


@pytest.fixture
def dialogs(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    """Zapisuje komunikaty zamiast wyświetlać okna modalne."""
    shown: list[tuple[str, str]] = []
    for name in ("showinfo", "showwarning", "showerror"):
        monkeypatch.setattr(
            messagebox,
            name,
            lambda title, message="", _kind=name, **_: shown.append((_kind, title)),
        )
    monkeypatch.setattr(messagebox, "askyesno", lambda *a, **k: True)
    return shown


@pytest.fixture
def app(dialogs):
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("Brak środowiska graficznego (DISPLAY)")
    root.withdraw()
    from src.gui_app import DataQualityApp

    application = DataQualityApp(root)
    yield application
    root.destroy()


def _load(app, monkeypatch: pytest.MonkeyPatch, path: Path) -> None:
    monkeypatch.setattr(filedialog, "askopenfilename", lambda **_: str(path))
    app._on_load_csv_clicked()


def test_starts_without_data(app) -> None:
    assert app.app_state.session is None
    assert str(app.plot_button.cget("state")) == "disabled"
    assert str(app.export_chart_button.cget("state")) == "disabled"


def test_load_csv_enables_controls(app, monkeypatch) -> None:
    _load(app, monkeypatch, SAMPLE)
    assert app.app_state.session is not None
    assert app.app_state.session.current.shape == (30, 10)
    assert str(app.plot_button.cget("state")) == "normal"
    assert "median_income" in app.column_combo.cget("values")


def test_bad_file_keeps_app_and_previous_data(app, monkeypatch, dialogs) -> None:
    _load(app, monkeypatch, SAMPLE)
    _load(app, monkeypatch, BAD_ROW)
    assert dialogs[-1][0] == "showerror"
    assert app.app_state.loaded_path == SAMPLE
    assert len(app.app_state.session.current) == 30


def test_cleaning_then_reset(app, monkeypatch) -> None:
    _load(app, monkeypatch, SAMPLE)
    app._on_drop_duplicates()
    assert len(app.app_state.session.current) == 27
    app._on_reset_raw()
    assert len(app.app_state.session.current) == 30
    assert "Przywrócono dane surowe" in app.app_state.session.audit_log[-1]


def test_draw_and_export_chart(app, monkeypatch, tmp_path, dialogs) -> None:
    _load(app, monkeypatch, SAMPLE)
    app.chart_type.set("Histogram")
    app._on_chart_type_changed()
    app.column_combo.set("median_income")
    app._on_draw_plot_clicked()
    assert app.app_state.current_figure is not None
    # wykres osadzony w panelu głównego okna, a nie w osobnym oknie
    assert app._canvas.get_tk_widget().master is app.chart_area

    for suffix in (".png", ".pdf", ".svg"):
        out = tmp_path / f"wykres{suffix}"
        monkeypatch.setattr(filedialog, "asksaveasfilename", lambda _o=out, **_: str(_o))
        app._on_export_chart_clicked()
        assert out.is_file() and out.stat().st_size > 0
    app._clear_plot()


def test_export_chart_without_figure_warns(app, monkeypatch, dialogs) -> None:
    _load(app, monkeypatch, SAMPLE)
    app._on_export_chart_clicked()
    assert dialogs[-1] == ("showwarning", "Brak wykresu")


def test_chart_redraws_after_cleaning(app, monkeypatch) -> None:
    _load(app, monkeypatch, SAMPLE)
    app.chart_type.set("Punktowy (scatter)")
    app._on_chart_type_changed()
    app.x_combo.set("median_income")
    app.y_combo.set("median_house_value")
    app._on_draw_plot_clicked()
    before = app.app_state.current_figure
    assert before is not None

    app._on_drop_duplicates()
    after = app.app_state.current_figure
    assert after is not None and after is not before


def test_new_file_clears_chart(app, monkeypatch) -> None:
    _load(app, monkeypatch, SAMPLE)
    app.chart_type.set("Macierz korelacji")
    app._on_chart_type_changed()
    app._on_draw_plot_clicked()
    assert app.app_state.current_figure is not None
    _load(app, monkeypatch, ROOT / "data" / "test" / "sample_comma.csv")
    assert app.app_state.current_figure is None
