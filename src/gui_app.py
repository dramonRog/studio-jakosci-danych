from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure

from src.pipeline import apply_default_cleaning
from src.plots import (
    MAX_CATEGORIES,
    build_figure,
    categorical_columns,
    correlation_columns,
    numeric_columns,
)
from src.report import write_change_report
from src.session import DataSession

NO_GROUP = "(brak)"
NO_CATEGORIES_HINT = (
    f"Brak kolumn z maks. {MAX_CATEGORIES} wartościami — utwórz kolumnę "
    "przedziałów w zakładce „Typy danych” albo uruchom domyślny pipeline."
)
PREVIEW_ROWS = 100
TYPE_LABELS = {
    "liczba (float)": "float",
    "liczba całkowita (Int64)": "int",
    "tekst": "text",
    "kategoria": "category",
    "data / czas": "datetime",
}
MISSING_LABELS = {
    "usuń wiersze (drop)": "drop",
    "średnia (mean)": "mean",
    "mediana (median)": "median",
    "dominanta (mode)": "mode",
}
RANGE_LABELS = {
    "tylko raport": "report",
    "usuń wiersze": "remove",
    "przytnij do zakresu (clip)": "clip",
}
OUTLIER_LABELS = {
    "tylko raport": "report",
    "usuń wiersze": "remove",
    "oznacz kolumną is_outlier_*": "mark",
}


@dataclass
class AppState:
    """Jawny stan aplikacji GUI (bez ukrytych globali)."""

    session: DataSession | None = None
    loaded_path: Path | None = None
    current_figure: Figure | None = None


class DataQualityApp(ttk.Frame):
    def __init__(self, master: tk.Tk) -> None:
        super().__init__(master, padding=10)
        self.master = master
        self.app_state = AppState()
        self._preview_window: tk.Toplevel | None = None
        self._canvas: FigureCanvasTkAgg | None = None
        self._toolbar: NavigationToolbar2Tk | None = None

        self.master.title("Studio jakości danych - GUI")
        self.master.geometry("1360x760")
        self.master.minsize(1150, 680)

        self._build_layout()
        self._set_initial_text()
        self._set_controls_state(loaded=False)

    # ------------------------------------------------------------------ layout

    def _build_layout(self) -> None:
        self.pack(fill="both", expand=True)

        self._build_toolbar()

        panes = ttk.Panedwindow(self, orient="horizontal")
        panes.pack(fill="both", expand=True)

        left = ttk.Labelframe(panes, text="1. Dane i profil", padding=8)
        mid = ttk.Frame(panes)
        right = ttk.Frame(panes)
        panes.add(left, weight=3)
        panes.add(mid, weight=3)
        panes.add(right, weight=2)

        self._build_profile_panel(left)
        self._build_cleaning_panel(mid)
        self._build_chart_panel(right)
        self.after_idle(lambda: self._place_sashes(panes))

        self.status_label = ttk.Label(
            self,
            text="Stan: gotowy",
            anchor="w",
            relief="sunken",
            padding=(6, 2),
        )
        self.status_label.pack(fill="x", pady=(8, 0))

    def _place_sashes(self, panes: ttk.Panedwindow) -> None:
        width = panes.winfo_width()
        if width < 100:
            # okno nie jest jeszcze wyświetlone — rozmiar nieznany
            self.after(50, lambda: self._place_sashes(panes))
            return
        panes.sashpos(0, int(width * 0.38))
        panes.sashpos(1, int(width * 0.73))

    def _build_toolbar(self) -> None:
        top = ttk.Frame(self)
        top.pack(fill="x", pady=(0, 8))

        self.load_button = ttk.Button(
            top,
            text="Wczytaj CSV…",
            command=self._on_load_csv_clicked,
        )
        self.load_button.pack(side="left")

        self.export_csv_button = ttk.Button(
            top,
            text="Zapisz dane do CSV…",
            command=self._on_export_csv_clicked,
        )
        self.export_csv_button.pack(side="left", padx=(6, 0))

        self.export_report_button = ttk.Button(
            top,
            text="Zapisz raport zmian…",
            command=self._on_export_report_clicked,
        )
        self.export_report_button.pack(side="left", padx=(6, 0))

        self.clear_button = ttk.Button(
            top,
            text="Zamknij zbiór",
            command=self._on_clear_session_clicked,
        )
        self.clear_button.pack(side="left", padx=(6, 0))

        ttk.Separator(top, orient="vertical").pack(side="left", fill="y", padx=10)

        self.file_label = ttk.Label(top, text="Brak wczytanego pliku")
        self.file_label.pack(side="left")

    def _build_profile_panel(self, parent: ttk.Labelframe) -> None:
        self.summary_text = tk.Text(
            parent, height=4, width=40, wrap="word", font="TkDefaultFont"
        )
        self.summary_text.pack(fill="x", pady=(0, 8))

        self.data_notebook = ttk.Notebook(parent)
        self.data_notebook.pack(fill="both", expand=True)
        container = ttk.Frame(self.data_notebook, padding=4)
        stats_tab = ttk.Frame(self.data_notebook, padding=4)
        preview_tab = ttk.Frame(self.data_notebook, padding=4)
        self.data_notebook.add(container, text="Kolumny")
        self.data_notebook.add(stats_tab, text="Statystyki")
        self.data_notebook.add(preview_tab, text="Podgląd danych")
        self._build_stats_tab(stats_tab)
        self._build_preview_tab(preview_tab)

        columns = ("column", "dtype", "rola", "missing", "missing_pct", "unique")
        widths = (110, 65, 80, 60, 85, 60)
        self.profile_tree = ttk.Treeview(
            container,
            columns=columns,
            show="headings",
            selectmode="browse",
        )
        for name, width in zip(columns, widths):
            self.profile_tree.heading(name, text=name)
            anchor = "w" if name in ("column", "dtype", "rola") else "center"
            self.profile_tree.column(name, width=width, anchor=anchor)
        self.profile_tree.bind("<<TreeviewSelect>>", self._on_profile_selected)

        y_scroll = ttk.Scrollbar(
            container,
            orient="vertical",
            command=self.profile_tree.yview,
        )
        self.profile_tree.configure(yscrollcommand=y_scroll.set)
        self.profile_tree.pack(side="left", fill="both", expand=True)
        y_scroll.pack(side="right", fill="y")

        ttk.Label(
            parent,
            text="Kliknięcie kolumny w zakładce „Kolumny” wybiera ją w operacjach czyszczenia.",
            foreground="gray",
            wraplength=400,
        ).pack(fill="x", pady=(0, 6), before=self.data_notebook)

    def _scrolled(self, parent: ttk.Frame, widget: tk.Widget) -> None:
        y_scroll = ttk.Scrollbar(parent, orient="vertical", command=widget.yview)
        x_scroll = ttk.Scrollbar(parent, orient="horizontal", command=widget.xview)
        widget.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)
        widget.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        parent.grid_rowconfigure(0, weight=1)
        parent.grid_columnconfigure(0, weight=1)

    def _build_stats_tab(self, tab: ttk.Frame) -> None:
        self.stats_text = tk.Text(
            tab, wrap="none", width=40, state="disabled", font="TkFixedFont"
        )
        self._scrolled(tab, self.stats_text)

    def _build_preview_tab(self, tab: ttk.Frame) -> None:
        self.preview_info = ttk.Label(tab, text="", foreground="gray")
        self.preview_info.pack(fill="x", pady=(0, 4))
        frame = ttk.Frame(tab)
        frame.pack(fill="both", expand=True)
        self.preview_tree = ttk.Treeview(frame, show="headings")
        self._scrolled(frame, self.preview_tree)

    def _build_cleaning_panel(self, parent: ttk.Frame) -> None:
        ops = ttk.Labelframe(parent, text="2. Czyszczenie danych", padding=8)
        ops.pack(fill="x")

        self.ops_notebook = ttk.Notebook(ops)
        self.ops_notebook.pack(fill="x")

        types_tab = ttk.Frame(self.ops_notebook, padding=8)
        missing_tab = ttk.Frame(self.ops_notebook, padding=8)
        range_tab = ttk.Frame(self.ops_notebook, padding=8)
        outlier_tab = ttk.Frame(self.ops_notebook, padding=8)
        self.ops_notebook.add(types_tab, text="Typy danych")
        self.ops_notebook.add(missing_tab, text="Braki i duplikaty")
        self.ops_notebook.add(range_tab, text="Zakres wartości")
        self.ops_notebook.add(outlier_tab, text="Outliery (IQR)")

        self._build_types_tab(types_tab)
        self._build_missing_tab(missing_tab)
        self._build_range_tab(range_tab)
        self._build_outlier_tab(outlier_tab)

        session_row = ttk.Frame(ops)
        session_row.pack(fill="x", pady=(8, 0))
        self.reset_raw_button = ttk.Button(
            session_row,
            text="Przywróć dane surowe",
            command=self._on_reset_raw,
        )
        self.reset_raw_button.pack(side="left", fill="x", expand=True)
        self.run_pipeline_button = ttk.Button(
            session_row,
            text="Uruchom domyślny pipeline",
            command=self._on_run_default_pipeline,
        )
        self.run_pipeline_button.pack(side="left", fill="x", expand=True, padx=(6, 0))

        audit = ttk.Labelframe(parent, text="Audit log (historia zmian)", padding=8)
        audit.pack(fill="both", expand=True, pady=(8, 0))
        self.audit_text = tk.Text(
            audit, height=8, width=40, wrap="word", state="disabled", font="TkDefaultFont"
        )
        audit_scroll = ttk.Scrollbar(
            audit,
            orient="vertical",
            command=self.audit_text.yview,
        )
        self.audit_text.configure(yscrollcommand=audit_scroll.set)
        self.audit_text.pack(side="left", fill="both", expand=True)
        audit_scroll.pack(side="right", fill="y")

    def _form_combo(
        self,
        parent: ttk.Frame,
        row: int,
        label: str,
        values: tuple[str, ...] = (),
    ) -> ttk.Combobox:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
        combo = ttk.Combobox(parent, state="disabled", values=values)
        combo.grid(row=row, column=1, sticky="ew", pady=3)
        combo.bind("<<ComboboxSelected>>", self._update_operation_info)
        return combo

    def _form_entry(self, parent: ttk.Frame, row: int, label: str) -> ttk.Entry:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
        entry = ttk.Entry(parent, state="disabled")
        entry.grid(row=row, column=1, sticky="ew", pady=3)
        return entry

    def _info_label(self, parent: ttk.Frame, row: int) -> ttk.Label:
        label = ttk.Label(parent, text="", foreground="gray", wraplength=380)
        label.grid(row=row, column=0, columnspan=2, sticky="w", pady=(0, 4))
        return label

    def _action_button(
        self,
        parent: ttk.Frame,
        row: int,
        text: str,
        command,
    ) -> ttk.Button:
        button = ttk.Button(parent, text=text, command=command)
        button.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        return button

    def _build_types_tab(self, tab: ttk.Frame) -> None:
        tab.grid_columnconfigure(1, weight=1)
        self.type_column = self._form_combo(tab, 0, "Kolumna:")
        self.type_info = self._info_label(tab, 1)
        self.type_target = self._form_combo(tab, 2, "Nowy typ:", tuple(TYPE_LABELS))
        self.type_target.set("liczba (float)")
        ttk.Label(
            tab,
            text="Wartości, których nie da się skonwertować, stają się brakami "
            "(przed zmianą pojawi się ostrzeżenie). Liczby z przecinkiem "
            "dziesiętnym („3,5”) są rozpoznawane.",
            foreground="gray",
            wraplength=380,
        ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self.convert_type_button = self._action_button(
            tab, 4, "Zmień typ kolumny", self._on_convert_type
        )

        ttk.Separator(tab, orient="horizontal").grid(
            row=5, column=0, columnspan=2, sticky="ew", pady=8
        )
        ttk.Label(
            tab,
            text="Przedziały: nowa kolumna kategoryczna z kolumny liczbowej "
            "(np. do wykresu słupkowego).",
            foreground="gray",
            wraplength=380,
        ).grid(row=6, column=0, columnspan=2, sticky="w")
        self.bin_column = self._form_combo(tab, 7, "Kolumna liczbowa:")
        self.bin_count = self._form_entry(tab, 8, "Liczba przedziałów:")
        self.bin_button = self._action_button(
            tab, 9, "Utwórz kolumnę przedziałów", self._on_bin_column
        )

    def _build_missing_tab(self, tab: ttk.Frame) -> None:
        tab.grid_columnconfigure(1, weight=1)
        self.dupes_info = self._info_label(tab, 0)
        self.drop_dupes_button = self._action_button(
            tab, 1, "Usuń pełne duplikaty", self._on_drop_duplicates
        )
        ttk.Separator(tab, orient="horizontal").grid(
            row=2, column=0, columnspan=2, sticky="ew", pady=8
        )
        self.missing_column = self._form_combo(tab, 3, "Kolumna:")
        self.missing_info = self._info_label(tab, 4)
        self.missing_strategy = self._form_combo(
            tab, 5, "Strategia:", tuple(MISSING_LABELS)
        )
        self.missing_strategy.set("mediana (median)")
        self.apply_missing_button = self._action_button(
            tab, 6, "Uzupełnij / usuń braki", self._on_apply_missing
        )

    def _build_range_tab(self, tab: ttk.Frame) -> None:
        tab.grid_columnconfigure(1, weight=1)
        self.range_column = self._form_combo(tab, 0, "Kolumna:")
        self.range_info = self._info_label(tab, 1)
        self.range_min = self._form_entry(tab, 2, "Min:")
        self.range_max = self._form_entry(tab, 3, "Max:")
        self.range_action = self._form_combo(tab, 4, "Akcja:", tuple(RANGE_LABELS))
        self.range_action.set("tylko raport")
        self.apply_range_button = self._action_button(
            tab, 5, "Zastosuj regułę zakresu", self._on_apply_range
        )

    def _build_outlier_tab(self, tab: ttk.Frame) -> None:
        tab.grid_columnconfigure(1, weight=1)
        self.outlier_column = self._form_combo(tab, 0, "Kolumna:")
        self.outlier_info = self._info_label(tab, 1)
        self.outlier_factor = self._form_entry(tab, 2, "Współczynnik IQR:")
        self.outlier_factor.bind("<FocusOut>", self._update_operation_info)
        self.outlier_factor.bind("<Return>", self._update_operation_info)
        self.outlier_action = self._form_combo(tab, 3, "Akcja:", tuple(OUTLIER_LABELS))
        self.outlier_action.set("tylko raport")
        self.apply_outlier_button = self._action_button(
            tab, 4, "Zastosuj metodę IQR", self._on_apply_outliers
        )

    def _build_chart_panel(self, parent: ttk.Frame) -> None:
        chart = ttk.Labelframe(parent, text="3. Wykres", padding=8)
        chart.pack(fill="x")
        chart.grid_columnconfigure(1, weight=1)

        ttk.Label(chart, text="Typ wykresu:").grid(row=0, column=0, sticky="w", pady=3)
        self.chart_type = ttk.Combobox(
            chart,
            state="disabled",
            values=("histogram", "scatter", "box", "bar", "correlation"),
        )
        self.chart_type.set("histogram")
        self.chart_type.bind("<<ComboboxSelected>>", self._on_chart_type_changed)
        self.chart_type.grid(row=0, column=1, sticky="ew", pady=3)

        self._chart_rows: dict[str, tuple[ttk.Label, ttk.Combobox]] = {}
        for row, key in enumerate(("column", "x", "y", "by"), start=1):
            label = ttk.Label(chart)
            label.grid(row=row, column=0, sticky="w", pady=3)
            combo = ttk.Combobox(chart, state="disabled")
            combo.grid(row=row, column=1, sticky="ew", pady=3)
            self._chart_rows[key] = (label, combo)
        self.column_combo = self._chart_rows["column"][1]
        self.x_combo = self._chart_rows["x"][1]
        self.y_combo = self._chart_rows["y"][1]
        self.by_combo = self._chart_rows["by"][1]
        self._show_chart_fields(column="Kolumna:")

        self.hint_label = ttk.Label(
            chart,
            text="Wybierz typ wykresu, aby zobaczyć dozwolone kolumny.",
            foreground="gray",
            wraplength=280,
        )
        self.hint_label.grid(row=5, column=0, columnspan=2, sticky="w", pady=(6, 0))

        buttons = ttk.Frame(chart)
        buttons.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        self.validate_button = ttk.Button(
            buttons,
            text="Sprawdź parametry",
            command=self._on_validate_params_clicked,
        )
        self.validate_button.pack(side="left", fill="x", expand=True)
        self.plot_button = ttk.Button(
            buttons,
            text="Rysuj wykres",
            command=self._on_draw_plot_clicked,
        )
        self.plot_button.pack(side="left", fill="x", expand=True, padx=(6, 0))

        ttk.Label(
            chart,
            text="Wykres otwiera się w osobnym oknie; zapis do PNG/PDF/SVG — "
            "ikona dyskietki na pasku narzędzi okna. Zmiana danych zamyka "
            "podgląd, bo wykres przestaje im odpowiadać.",
            foreground="gray",
            wraplength=280,
        ).grid(row=7, column=0, columnspan=2, sticky="w", pady=(8, 0))

    # ------------------------------------------------------------ text helpers

    def _set_initial_text(self) -> None:
        self._replace_text(
            self.summary_text,
            "Wczytaj plik CSV, aby zobaczyć podsumowanie zbioru.",
        )
        self._clear_profile_tree()
        self._render_statistics()
        self._render_preview()
        self._render_audit_log()

    def _clear_profile_tree(self) -> None:
        for item in self.profile_tree.get_children():
            self.profile_tree.delete(item)

    def _replace_text(self, widget: tk.Text, content: str) -> None:
        widget.config(state="normal")
        widget.delete("1.0", tk.END)
        widget.insert("1.0", content)
        widget.config(state="disabled")

    def _render_audit_log(self) -> None:
        session = self.app_state.session
        if session is None or not session.audit_log:
            content = "(brak operacji)"
        else:
            content = "\n".join(
                f"{index}. {line}" for index, line in enumerate(session.audit_log, 1)
            )
        self._replace_text(self.audit_text, content)
        self.audit_text.see(tk.END)

    # ---------------------------------------------------------- chart preview

    def _destroy_current_canvas(self) -> None:
        """Usuwa poprzedni canvas i pasek narzędzi, zwalnia referencję do Figure."""
        if self._toolbar is not None:
            self._toolbar.destroy()
            self._toolbar = None
        if self._canvas is not None:
            self._canvas.get_tk_widget().destroy()
            self._canvas = None
        self.app_state.current_figure = None

    def _clear_plot(self) -> None:
        """Zamyka okno podglądu (wykres nie odpowiada już danym lub sesji)."""
        self._destroy_current_canvas()
        if self._preview_window is not None:
            if self._preview_window.winfo_exists():
                self._preview_window.destroy()
            self._preview_window = None

    def _on_preview_closed(self) -> None:
        self._clear_plot()
        self.status_label.config(text="Stan: zamknięto podgląd wykresu")

    def _ensure_preview_window(self) -> tk.Toplevel:
        window = self._preview_window
        if window is not None and window.winfo_exists():
            return window
        window = tk.Toplevel(self.master)
        window.geometry("900x600")
        window.minsize(500, 350)
        window.protocol("WM_DELETE_WINDOW", self._on_preview_closed)
        self._preview_window = window
        return window

    def _show_figure(self, fig: Figure, title: str) -> None:
        self._destroy_current_canvas()
        window = self._ensure_preview_window()
        window.title(f"Podgląd wykresu — {title}")

        self.app_state.current_figure = fig
        self._canvas = FigureCanvasTkAgg(fig, master=window)
        self._toolbar = NavigationToolbar2Tk(self._canvas, window, pack_toolbar=False)
        self._toolbar.update()
        self._toolbar.pack(side="bottom", fill="x")
        self._canvas.draw()
        self._canvas.get_tk_widget().pack(fill="both", expand=True)

        window.deiconify()
        window.lift()
        window.focus_force()

    # ---------------------------------------------------------- column helpers

    def _numeric_columns(self) -> list[str]:
        if self.app_state.session is None:
            return []
        return numeric_columns(self.app_state.session.current)

    def _categorical_columns(self) -> list[str]:
        if self.app_state.session is None:
            return []
        return categorical_columns(self.app_state.session.current)

    def _distinct_count(self, column: str) -> int:
        assert self.app_state.session is not None
        return int(self.app_state.session.current[column].nunique(dropna=True))

    def _all_columns(self) -> list[str]:
        if self.app_state.session is None:
            return []
        return [str(c) for c in self.app_state.session.current.columns]

    def _column_role(self, column: str, numeric: set[str]) -> str:
        assert self.app_state.session is not None
        series = self.app_state.session.current[column]
        if pd.api.types.is_datetime64_any_dtype(series):
            return "data"
        if pd.api.types.is_bool_dtype(series):
            return "logiczna"
        if column in numeric:
            return "liczbowa"
        return "kategoryczna"

    # ---------------------------------------------------------- control state

    def _operation_column_combos(self) -> tuple[ttk.Combobox, ...]:
        return (
            self.type_column,
            self.bin_column,
            self.missing_column,
            self.range_column,
            self.outlier_column,
        )

    def _reset_parameter_selections(self) -> None:
        self.chart_type.set("histogram")
        for combo in (
            self.column_combo,
            self.x_combo,
            self.y_combo,
            self.by_combo,
            *self._operation_column_combos(),
        ):
            combo.configure(values=())
            combo.set("")
        for entry in (self.range_min, self.range_max):
            self._set_entry(entry, "")
        self._set_entry(self.outlier_factor, "1.5")
        self._set_entry(self.bin_count, "5")

    def _set_entry(self, entry: ttk.Entry, value: str) -> None:
        previous = str(entry.cget("state"))
        entry.configure(state="normal")
        entry.delete(0, tk.END)
        entry.insert(0, value)
        entry.configure(state=previous)

    def _set_cleaning_controls_state(self, loaded: bool) -> None:
        combo_state = "readonly" if loaded else "disabled"
        widget_state = "normal" if loaded else "disabled"

        for combo in (
            *self._operation_column_combos(),
            self.type_target,
            self.missing_strategy,
            self.range_action,
            self.outlier_action,
        ):
            combo.configure(state=combo_state)

        for widget in (
            self.range_min,
            self.range_max,
            self.outlier_factor,
            self.bin_count,
            self.bin_button,
            self.convert_type_button,
            self.drop_dupes_button,
            self.apply_missing_button,
            self.apply_range_button,
            self.apply_outlier_button,
            self.reset_raw_button,
            self.run_pipeline_button,
        ):
            widget.configure(state=widget_state)

        if not loaded:
            for combo in self._operation_column_combos():
                combo.configure(values=())
                combo.set("")
            for label in (
                self.type_info,
                self.dupes_info,
                self.missing_info,
                self.range_info,
                self.outlier_info,
            ):
                label.config(text="")

    def _update_cleaning_selectors(self) -> None:
        if self.app_state.session is None:
            self._set_cleaning_controls_state(loaded=False)
            return

        all_cols = self._all_columns()
        numeric = self._numeric_columns()
        self._set_combo(self.type_column, all_cols, enabled=True)
        self._set_combo(self.bin_column, numeric, enabled=True)
        self._set_combo(self.missing_column, all_cols, enabled=True)
        self._set_combo(self.range_column, numeric, enabled=True)
        self._set_combo(self.outlier_column, numeric, enabled=True)
        if not self.outlier_factor.get().strip():
            self._set_entry(self.outlier_factor, "1.5")
        if not self.bin_count.get().strip():
            self._set_entry(self.bin_count, "5")
        self._update_operation_info()

    def _update_operation_info(self, _event=None) -> None:
        session = self.app_state.session
        if session is None:
            return
        frame = session.current

        self.dupes_info.config(
            text=f"Pełne duplikaty w danych: {int(frame.duplicated().sum())}"
        )

        column = self.type_column.get()
        self.type_info.config(
            text=f"Obecny typ: {frame[column].dtype}" if column in frame.columns else ""
        )

        column = self.missing_column.get()
        if column in frame.columns:
            missing = int(frame[column].isna().sum())
            pct = missing / len(frame) * 100 if len(frame) else 0.0
            self.missing_info.config(
                text=f"Braki: {missing} ({pct:.2f}%), typ: {frame[column].dtype}"
            )
        else:
            self.missing_info.config(text="")

        column = self.range_column.get()
        if column in frame.columns:
            values = pd.to_numeric(frame[column], errors="coerce").dropna()
            self.range_info.config(
                text=f"W danych: min={values.min():g}, max={values.max():g}"
                if not values.empty
                else "Brak wartości liczbowych"
            )
        else:
            self.range_info.config(text="")

        self.outlier_info.config(text=self._outlier_bounds_text())

    def _outlier_bounds_text(self) -> str:
        session = self.app_state.session
        column = self.outlier_column.get()
        if session is None or column not in session.current.columns:
            return ""
        try:
            factor = float(self.outlier_factor.get().strip().replace(",", "."))
        except ValueError:
            return "Współczynnik musi być liczbą (np. 1.5)."
        values = pd.to_numeric(session.current[column], errors="coerce").dropna()
        if values.empty:
            return "Brak wartości liczbowych"
        q1, q3 = values.quantile([0.25, 0.75])
        iqr = q3 - q1
        low, high = q1 - factor * iqr, q3 + factor * iqr
        outside = int(((values < low) | (values > high)).sum()) if iqr else 0
        return f"Granice IQR: [{low:g}, {high:g}], poza granicami: {outside}"

    def _set_controls_state(self, loaded: bool) -> None:
        state = "normal" if loaded else "disabled"
        self.chart_type.configure(state="readonly" if loaded else "disabled")
        for button in (
            self.validate_button,
            self.plot_button,
            self.clear_button,
            self.export_csv_button,
            self.export_report_button,
        ):
            button.configure(state=state)
        self._set_cleaning_controls_state(loaded=loaded)
        if not loaded:
            for combo in (self.column_combo, self.x_combo, self.y_combo, self.by_combo):
                combo.configure(state="disabled", values=())
                combo.set("")
            self.hint_label.config(
                text="Wczytaj CSV, aby wybrać poprawne kolumny dla wykresu."
            )

    def _set_combo(
        self,
        combo: ttk.Combobox,
        values: list[str],
        enabled: bool,
        *,
        fallback: str | None = None,
    ) -> None:
        """Ustawia listę wartości, zachowując bieżący wybór, jeśli nadal jest poprawny."""
        if not enabled:
            combo.configure(state="disabled", values=())
            combo.set("")
            return
        current = combo.get().strip()
        combo.configure(state="readonly", values=values)
        if current in values:
            combo.set(current)
        elif fallback is not None and fallback in values:
            combo.set(fallback)
        else:
            combo.set(values[0] if values else "")

    def _show_chart_fields(self, **labels: str) -> None:
        """Pokazuje tylko pola używane przez wybrany typ wykresu, z opisem osi."""
        for key, (label, combo) in self._chart_rows.items():
            if key in labels:
                label.config(text=labels[key])
                label.grid()
                combo.grid()
            else:
                label.grid_remove()
                combo.grid_remove()

    def _update_column_selectors(self) -> None:
        if self.app_state.session is None:
            self._set_controls_state(loaded=False)
            self._show_chart_fields(column="Kolumna:")
            return

        chart = self.chart_type.get().strip().lower() or "histogram"
        numeric = self._numeric_columns()
        categorical = self._categorical_columns()
        all_cols = self._all_columns()
        group_cols = [c for c in all_cols if self._distinct_count(c) <= MAX_CATEGORIES]

        if chart == "histogram":
            self._show_chart_fields(column="Oś X (kolumna):")
            self._set_combo(self.column_combo, numeric, enabled=True)
            self._set_combo(self.x_combo, [], enabled=False)
            self._set_combo(self.y_combo, [], enabled=False)
            self._set_combo(self.by_combo, [], enabled=False)
            self.hint_label.config(
                text="Histogram: kolumna liczbowa na osi X; oś Y to liczba rekordów."
            )
        elif chart == "scatter":
            self._show_chart_fields(x="Oś X:", y="Oś Y:")
            self._set_combo(self.column_combo, [], enabled=False)
            self._set_combo(self.x_combo, numeric, enabled=True)
            self._set_combo(
                self.y_combo,
                numeric,
                enabled=True,
                fallback=numeric[1] if len(numeric) >= 2 else None,
            )
            self._set_combo(self.by_combo, [], enabled=False)
            self.hint_label.config(text="Scatter: obie osie muszą być liczbowe.")
        elif chart == "box":
            self._show_chart_fields(column="Oś Y (kolumna):", by="Oś X (grupy):")
            self._set_combo(self.column_combo, numeric, enabled=True)
            self._set_combo(self.x_combo, [], enabled=False)
            self._set_combo(self.y_combo, [], enabled=False)
            self._set_combo(self.by_combo, [NO_GROUP, *group_cols], enabled=True)
            hint = (
                "Box: kolumna liczbowa; grupowanie opcjonalne "
                f"(maks. {MAX_CATEGORIES} grup)."
            )
            if not group_cols:
                hint += " " + NO_CATEGORIES_HINT
            self.hint_label.config(text=hint)
        elif chart == "bar":
            self._show_chart_fields(column="Oś X (kolumna):")
            bar_cols = [c for c in categorical if c in group_cols] or group_cols
            self._set_combo(self.column_combo, bar_cols, enabled=bool(bar_cols))
            self._set_combo(self.x_combo, [], enabled=False)
            self._set_combo(self.y_combo, [], enabled=False)
            self._set_combo(self.by_combo, [], enabled=False)
            hint = (
                f"Bar: kolumna kategoryczna (maks. {MAX_CATEGORIES} kategorii) "
                "na osi X; oś Y to liczba rekordów."
            )
            if not bar_cols:
                hint += " " + NO_CATEGORIES_HINT
            self.hint_label.config(text=hint)
        elif chart == "correlation":
            self._show_chart_fields()
            for combo in (self.column_combo, self.x_combo, self.y_combo, self.by_combo):
                self._set_combo(combo, [], enabled=False)
            self.hint_label.config(
                text="Korelacja Pearsona dla wszystkich kolumn liczbowych. "
                "Korelacja ≠ przyczynowość."
            )
        else:
            self.hint_label.config(text="Nieznany typ wykresu.")

    def _after_data_changed(self, status: str) -> None:
        """Po operacji czyszczenia: profil, selektory, audit, czyść wykres."""
        self._update_cleaning_selectors()
        self._update_column_selectors()
        self._render_profile()
        self._render_audit_log()
        self._clear_plot()
        self.status_label.config(text=status)

    def refresh_controls(self, *, reset_params: bool = False) -> None:
        loaded = self.app_state.session is not None

        if self.app_state.loaded_path is not None:
            self.file_label.config(text=f"Plik: {self.app_state.loaded_path}")
        else:
            self.file_label.config(text="Brak wczytanego pliku")

        self._set_controls_state(loaded=loaded)

        if not loaded:
            self._set_initial_text()
            self._reset_parameter_selections()
            self.chart_type.configure(state="disabled")
            self._clear_plot()
            return

        if reset_params:
            self._reset_parameter_selections()
            self._clear_plot()

        self._update_cleaning_selectors()
        self._update_column_selectors()
        self._render_profile()
        self._render_audit_log()

    # --------------------------------------------------------------- handlers

    def _on_profile_selected(self, _event=None) -> None:
        selection = self.profile_tree.selection()
        if not selection or self.app_state.session is None:
            return
        column = str(self.profile_tree.item(selection[0], "values")[0])
        for combo in self._operation_column_combos():
            if column in combo.cget("values"):
                combo.set(column)
        self._update_operation_info()
        self.status_label.config(text=f"Stan: wybrano kolumnę '{column}'")

    def _on_chart_type_changed(self, _event=None) -> None:
        if self.app_state.session is None:
            return
        self._update_column_selectors()
        self.status_label.config(
            text=f"Stan: typ wykresu = {self.chart_type.get()}"
        )

    def _on_clear_session_clicked(self) -> None:
        self.app_state.session = None
        self.app_state.loaded_path = None
        self.refresh_controls(reset_params=True)
        self.status_label.config(text="Stan: sesja wyczyszczona")

    def _require_session(self) -> DataSession | None:
        if self.app_state.session is None:
            messagebox.showwarning("Brak danych", "Najpierw wczytaj plik CSV.")
            return None
        return self.app_state.session

    def _on_convert_type(self) -> None:
        session = self._require_session()
        if session is None:
            return
        column = self.type_column.get().strip()
        label = self.type_target.get().strip()
        target = TYPE_LABELS.get(label)
        if not column or target is None:
            messagebox.showwarning("Brak parametrów", "Wybierz kolumnę i nowy typ.")
            return
        try:
            failed = session.count_conversion_failures(column, target)
        except ValueError as exc:
            messagebox.showwarning("Nie można zmienić typu", str(exc))
            return
        if failed and not messagebox.askyesno(
            "Utrata danych",
            f"{failed} wartości w kolumnie '{column}' nie da się zamienić na "
            f"„{label}” — staną się brakami.\n\nKontynuować?",
        ):
            self.status_label.config(text="Stan: anulowano zmianę typu")
            return
        session.convert_type(column, target)
        self._after_data_changed(
            f"Stan: zmieniono typ '{column}' na {label} (nieudane→brak: {failed})"
        )

    def _on_bin_column(self) -> None:
        session = self._require_session()
        if session is None:
            return
        column = self.bin_column.get().strip()
        if not column:
            messagebox.showwarning("Brak kolumny", "Wybierz kolumnę liczbową.")
            return
        try:
            count = int(self.bin_count.get().strip())
        except ValueError:
            messagebox.showwarning(
                "Błędna liczba", "Liczba przedziałów musi być liczbą całkowitą (2–30)."
            )
            return
        try:
            assigned = session.bin_column(column, count)
        except ValueError as exc:
            messagebox.showwarning("Nie można utworzyć przedziałów", str(exc))
            return
        self._after_data_changed(
            f"Stan: utworzono '{column}_group' ({count} przedziałów, przypisano {assigned})"
        )

    def _on_drop_duplicates(self) -> None:
        session = self._require_session()
        if session is None:
            return
        removed = session.drop_exact_duplicates()
        self._after_data_changed(f"Stan: usunięto duplikaty ({removed})")

    def _on_apply_missing(self) -> None:
        session = self._require_session()
        if session is None:
            return
        column = self.missing_column.get().strip()
        strategy = MISSING_LABELS.get(self.missing_strategy.get().strip(), "")
        if not column:
            messagebox.showwarning("Brak kolumny", "Wybierz kolumnę dla braków.")
            return
        try:
            handled = session.handle_missing(column, strategy=strategy)
        except ValueError as exc:
            messagebox.showwarning("Błąd braków", str(exc))
            return
        effect = "usunięto wierszy" if strategy == "drop" else "uzupełniono wartości"
        self._after_data_changed(
            f"Stan: braki '{column}' strategią '{strategy}' ({effect}: {handled})"
        )

    def _on_apply_range(self) -> None:
        session = self._require_session()
        if session is None:
            return
        column = self.range_column.get().strip()
        action = RANGE_LABELS.get(self.range_action.get().strip(), "")
        if not column:
            messagebox.showwarning("Brak kolumny", "Wybierz kolumnę zakresu.")
            return
        try:
            min_value = float(self.range_min.get().strip().replace(",", "."))
            max_value = float(self.range_max.get().strip().replace(",", "."))
        except ValueError:
            messagebox.showwarning(
                "Błędne wartości",
                "Min i Max muszą być liczbami.",
            )
            return
        if min_value > max_value:
            messagebox.showwarning("Błędny zakres", "Min nie może być większe od Max.")
            return
        try:
            count = session.apply_range_rule(
                column,
                min_value=min_value,
                max_value=max_value,
                action=action,
            )
        except ValueError as exc:
            messagebox.showwarning("Błąd zakresu", str(exc))
            return
        self._after_data_changed(
            f"Stan: zakres '{column}' action={action} (rekordów={count})"
        )

    def _on_apply_outliers(self) -> None:
        session = self._require_session()
        if session is None:
            return
        column = self.outlier_column.get().strip()
        action = OUTLIER_LABELS.get(self.outlier_action.get().strip(), "")
        if not column:
            messagebox.showwarning("Brak kolumny", "Wybierz kolumnę outlierów.")
            return
        try:
            factor = float(self.outlier_factor.get().strip().replace(",", "."))
        except ValueError:
            factor = -1.0
        if factor <= 0:
            messagebox.showwarning(
                "Błędny współczynnik",
                "Współczynnik IQR musi być liczbą dodatnią (np. 1.5).",
            )
            return
        try:
            count = session.handle_outliers(column, factor=factor, action=action)
        except ValueError as exc:
            messagebox.showwarning("Błąd IQR", str(exc))
            return
        self._after_data_changed(
            f"Stan: IQR '{column}' action={action} (wykryto={count})"
        )

    def _on_reset_raw(self) -> None:
        session = self._require_session()
        if session is None:
            return
        session.reset()
        self._after_data_changed("Stan: przywrócono dane surowe")

    def _on_run_default_pipeline(self) -> None:
        session = self._require_session()
        if session is None:
            return
        try:
            profile = apply_default_cleaning(session)
        except ValueError as exc:
            messagebox.showwarning(
                "Pipeline przerwany",
                f"{exc}\n\nWykonane kroki są widoczne w audit logu.",
            )
            self._after_data_changed("Stan: pipeline przerwany")
            return
        self._after_data_changed(f"Stan: wykonano domyślny pipeline — {profile.name}")

    def _validate_selected_params(self) -> tuple[bool, str]:
        if self.app_state.session is None:
            return False, "Najpierw wczytaj plik CSV."

        chart = self.chart_type.get().strip().lower()
        numeric = set(self._numeric_columns())

        if chart == "histogram":
            column = self.column_combo.get().strip()
            if not column:
                return False, "Histogram wymaga wybranej kolumny."
            if column not in numeric:
                return False, f"Kolumna '{column}' nie jest liczbowa."
            if self._distinct_count(column) < 2:
                return False, f"Kolumna '{column}' jest stała — wykres nic nie pokaże."
            return True, f"OK: histogram({column})"

        if chart == "scatter":
            x = self.x_combo.get().strip()
            y = self.y_combo.get().strip()
            if not x or not y:
                return False, "Scatter wymaga kolumn X oraz Y."
            if x not in numeric or y not in numeric:
                return False, "Scatter wymaga liczbowych X i Y."
            for axis in (x, y):
                if self._distinct_count(axis) < 2:
                    return False, f"Kolumna '{axis}' jest stała — wykres nic nie pokaże."
            return True, f"OK: scatter(x={x}, y={y})"

        if chart == "box":
            column = self.column_combo.get().strip()
            by = self._selected_group()
            if not column:
                return False, "Box wymaga kolumny liczbowej."
            if column not in numeric:
                return False, f"Kolumna '{column}' nie jest liczbowa."
            if self._distinct_count(column) < 2:
                return False, f"Kolumna '{column}' jest stała — wykres nic nie pokaże."
            if by:
                if by not in self.app_state.session.current.columns:
                    return False, f"Kolumna grupująca '{by}' nie istnieje."
                if self._distinct_count(by) > MAX_CATEGORIES:
                    return (
                        False,
                        f"Kolumna grupująca '{by}' ma za dużo grup "
                        f"(limit {MAX_CATEGORIES}).",
                    )
            suffix = f", by={by}" if by else ""
            return True, f"OK: box({column}{suffix})"

        if chart == "bar":
            column = self.column_combo.get().strip()
            if not column:
                return False, f"Bar wymaga kolumny kategorycznej. {NO_CATEGORIES_HINT}"
            if column not in self.app_state.session.current.columns:
                return False, f"Kolumna '{column}' nie istnieje."
            nunique = self._distinct_count(column)
            if nunique > MAX_CATEGORIES:
                kind = "ciągłą" if column in numeric else "zbyt różnorodną"
                return (
                    False,
                    f"Kolumna '{column}' wygląda na {kind} ({nunique} unikalnych). "
                    "Wybierz kolumnę kategoryczną.",
                )
            return True, f"OK: bar({column})"

        if chart == "correlation":
            if len(correlation_columns(self.app_state.session.current)) < 2:
                return False, "Korelacja wymaga co najmniej 2 niestałych kolumn liczbowych."
            return True, "OK: correlation (Pearson)"

        return False, f"Nieobsługiwany typ wykresu: {chart!r}"

    def _selected_group(self) -> str:
        by = self.by_combo.get().strip()
        return "" if by == NO_GROUP else by

    def _plot_params_from_controls(self) -> dict:
        chart = self.chart_type.get().strip().lower()
        if chart == "histogram":
            return {"column": self.column_combo.get().strip()}
        if chart == "scatter":
            return {
                "x": self.x_combo.get().strip(),
                "y": self.y_combo.get().strip(),
            }
        if chart == "box":
            by = self._selected_group()
            params: dict = {"column": self.column_combo.get().strip()}
            if by:
                params["by"] = by
            return params
        if chart == "bar":
            return {"column": self.column_combo.get().strip()}
        return {}

    def _on_validate_params_clicked(self) -> None:
        ok, message = self._validate_selected_params()
        if ok:
            messagebox.showinfo("Parametry poprawne", message)
            self.status_label.config(text=f"Stan: {message}")
        else:
            messagebox.showwarning("Niepoprawne parametry", message)
            self.status_label.config(text="Stan: niepoprawne parametry wykresu")

    def _on_draw_plot_clicked(self) -> None:
        ok, message = self._validate_selected_params()
        if not ok:
            messagebox.showwarning("Niepoprawne parametry", message)
            self.status_label.config(text="Stan: niepoprawne parametry wykresu")
            return

        assert self.app_state.session is not None
        chart = self.chart_type.get().strip().lower()
        params = self._plot_params_from_controls()

        try:
            fig = build_figure(self.app_state.session, chart, **params)
            self._show_figure(fig, title=message.removeprefix("OK: "))
        except ValueError as exc:
            messagebox.showwarning("Nie można narysować wykresu", str(exc))
            self.status_label.config(text="Stan: błąd budowy wykresu")
            return
        except Exception as exc:
            messagebox.showerror(
                "Błąd wykresu",
                f"Wystąpił nieoczekiwany problem:\n{exc}",
            )
            self.status_label.config(text="Stan: błąd wykresu")
            return

        self.status_label.config(text=f"Stan: narysowano {message}")

    def _on_export_csv_clicked(self) -> None:
        if self.app_state.session is None:
            messagebox.showwarning("Brak danych", "Najpierw wczytaj plik CSV.")
            return

        path_str = filedialog.asksaveasfilename(
            title="Zapisz dane do CSV",
            defaultextension=".csv",
            initialfile="cleaned.csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not path_str:
            self.status_label.config(text="Stan: anulowano zapis CSV")
            return

        path = Path(path_str)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            self.app_state.session.current.to_csv(path, index=False)
        except OSError as exc:
            messagebox.showerror(
                "Błąd zapisu",
                f"Nie udało się zapisać CSV:\n{exc}",
            )
            self.status_label.config(text="Stan: błąd zapisu CSV")
            return

        self.status_label.config(text=f"Stan: zapisano CSV → {path.name}")
        messagebox.showinfo("Zapisano", f"Zapisano dane:\n{path}")

    def _render_profile(self) -> None:
        if self.app_state.session is None:
            self._set_initial_text()
            return

        summary = self.app_state.session.summary()
        profile = self.app_state.session.profile()
        numeric = set(self._numeric_columns())

        summary_lines = [
            f"Plik: {self.app_state.loaded_path.name if self.app_state.loaded_path else '-'}",
            f"Wiersze: {summary['rows']}    Kolumny: {summary['columns']}",
            f"Pełne duplikaty: {summary['duplicate_rows']}",
            f"Braki łącznie: {int(profile['missing'].sum())}",
        ]
        self._replace_text(self.summary_text, "\n".join(summary_lines))

        self._clear_profile_tree()
        for index, row in profile.iterrows():
            column = str(index)
            self.profile_tree.insert(
                "",
                "end",
                values=(
                    column,
                    row["dtype"],
                    self._column_role(column, numeric),
                    int(row["missing"]),
                    float(row["missing_pct"]),
                    int(row["unique"]),
                ),
            )
        self._render_statistics()
        self._render_preview()

    def _render_statistics(self) -> None:
        session = self.app_state.session
        content = (
            session.statistics().to_string()
            if session is not None and len(session.current)
            else "(brak danych)"
        )
        self._replace_text(self.stats_text, content)

    def _render_preview(self) -> None:
        self.preview_tree.delete(*self.preview_tree.get_children())
        session = self.app_state.session
        if session is None:
            self.preview_tree.configure(columns=())
            self.preview_info.config(text="")
            return

        frame = session.current
        columns = [str(c) for c in frame.columns]
        self.preview_tree.configure(columns=columns)
        for column in columns:
            self.preview_tree.heading(column, text=column)
            self.preview_tree.column(column, width=100, minwidth=60, stretch=False)
        head = frame.head(PREVIEW_ROWS)
        for values in head.itertuples(index=False):
            self.preview_tree.insert(
                "",
                "end",
                values=["NaN" if pd.isna(v) else str(v) for v in values],
            )
        self.preview_info.config(
            text=f"Pierwsze {len(head)} z {len(frame)} wierszy (dane bieżące)"
        )

    def _on_export_report_clicked(self) -> None:
        session = self._require_session()
        if session is None:
            return
        path_str = filedialog.asksaveasfilename(
            title="Zapisz raport zmian",
            defaultextension=".txt",
            initialfile="report.txt",
            filetypes=[("Plik tekstowy", "*.txt"), ("All files", "*.*")],
        )
        if not path_str:
            self.status_label.config(text="Stan: anulowano zapis raportu")
            return
        path = Path(path_str)
        try:
            write_change_report(path, session, self.app_state.loaded_path)
        except OSError as exc:
            messagebox.showerror(
                "Błąd zapisu",
                f"Nie udało się zapisać raportu:\n{exc}\n\n"
                "Wybierz inny folder albo zamknij plik, jeśli jest otwarty w innym programie.",
            )
            self.status_label.config(text="Stan: błąd zapisu raportu")
            return
        self.status_label.config(text=f"Stan: zapisano raport → {path.name}")
        messagebox.showinfo("Zapisano", f"Zapisano raport zmian:\n{path}")

    def _load_session_from_path(self, path: Path) -> DataSession:
        return DataSession.from_csv(path)

    def _on_load_csv_clicked(self) -> None:
        path_str = filedialog.askopenfilename(
            title="Wybierz plik CSV",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not path_str:
            self.status_label.config(text="Stan: anulowano wybór pliku")
            return

        path = Path(path_str)
        previous_path = self.app_state.loaded_path
        try:
            session = self._load_session_from_path(path)
        except UnicodeDecodeError:
            messagebox.showerror(
                "Błąd wczytywania",
                "Nie udało się odczytać pliku (problem z kodowaniem znaków).\n\n"
                "Zapisz plik w kodowaniu UTF-8 (np. w Excelu: „CSV UTF-8”) "
                "i wczytaj go ponownie.",
            )
            self.status_label.config(text="Stan: błąd kodowania pliku")
            return
        except ValueError as exc:
            messagebox.showerror(
                "Błąd danych",
                f"Plik nie mógł zostać wczytany:\n{exc}\n\n"
                "Sprawdź, czy to plik CSV z wierszem nagłówka, separatorem „,” "
                "lub „;” i taką samą liczbą pól w każdym wierszu.",
            )
            self.status_label.config(text="Stan: niepoprawny plik CSV")
            return
        except Exception as exc:
            messagebox.showerror(
                "Nieoczekiwany błąd",
                f"Wystąpił nieoczekiwany problem:\n{exc}",
            )
            self.status_label.config(text="Stan: błąd wczytywania")
            return

        self.app_state.session = session
        self.app_state.loaded_path = path
        self.refresh_controls(reset_params=True)

        if previous_path is not None and previous_path != path:
            self.status_label.config(
                text=f"Stan: zmieniono zbiór ({previous_path.name} → {path.name})"
            )
        else:
            self.status_label.config(text="Stan: plik wczytany poprawnie")


def run_gui() -> None:
    root = tk.Tk()
    app = DataQualityApp(root)
    app.focus_set()
    root.mainloop()
