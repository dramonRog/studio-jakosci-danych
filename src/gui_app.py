from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from src.plots import build_figure, save_figure
from src.session import DataSession


@dataclass
class AppState:
    """Jawny stan aplikacji GUI (bez ukrytych globali)."""

    session: DataSession | None = None
    loaded_path: Path | None = None
    current_figure: Figure | None = None


class DataQualityApp(ttk.Frame):
    def __init__(self, master: tk.Tk) -> None:
        super().__init__(master, padding=12)
        self.master = master
        self.state = AppState()
        self._canvas: FigureCanvasTkAgg | None = None

        self.master.title("Studio jakości danych - GUI")
        self.master.geometry("1280x880")
        self.master.minsize(1100, 760)

        self._build_layout()
        self._set_initial_text()
        self._set_controls_state(loaded=False)

    def _build_layout(self) -> None:
        self.pack(fill="both", expand=True)

        top = ttk.Frame(self)
        top.pack(fill="x", pady=(0, 10))

        self.load_button = ttk.Button(
            top,
            text="Wczytaj CSV",
            command=self._on_load_csv_clicked,
        )
        self.load_button.pack(side="left")

        self.clear_button = ttk.Button(
            top,
            text="Wyczyść sesję",
            state="disabled",
            command=self._on_clear_session_clicked,
        )
        self.clear_button.pack(side="left", padx=(8, 0))

        self.file_label = ttk.Label(top, text="Brak wczytanego pliku")
        self.file_label.pack(side="left", padx=(12, 0))

        self.status_label = ttk.Label(top, text="Stan: gotowy")
        self.status_label.pack(side="right")

        upper = ttk.Panedwindow(self, orient="horizontal")
        upper.pack(fill="both", expand=True)

        left = ttk.Labelframe(upper, text="Profil danych", padding=8)
        mid = ttk.Labelframe(upper, text="Czyszczenie / audit", padding=8)
        right = ttk.Labelframe(upper, text="Wykres / eksport", padding=8)
        upper.add(left, weight=3)
        upper.add(mid, weight=2)
        upper.add(right, weight=2)

        self.summary_text = tk.Text(left, height=5, wrap="word")
        self.summary_text.pack(fill="x", pady=(0, 8))

        profile_container = ttk.Frame(left)
        profile_container.pack(fill="both", expand=True)

        columns = ("column", "dtype", "missing", "missing_pct", "unique")
        self.profile_tree = ttk.Treeview(
            profile_container,
            columns=columns,
            show="headings",
            height=12,
        )
        self.profile_tree.heading("column", text="column")
        self.profile_tree.heading("dtype", text="dtype")
        self.profile_tree.heading("missing", text="missing")
        self.profile_tree.heading("missing_pct", text="missing_pct")
        self.profile_tree.heading("unique", text="unique")
        self.profile_tree.column("column", width=150, anchor="w")
        self.profile_tree.column("dtype", width=90, anchor="w")
        self.profile_tree.column("missing", width=70, anchor="center")
        self.profile_tree.column("missing_pct", width=90, anchor="center")
        self.profile_tree.column("unique", width=70, anchor="center")

        y_scroll = ttk.Scrollbar(
            profile_container,
            orient="vertical",
            command=self.profile_tree.yview,
        )
        self.profile_tree.configure(yscrollcommand=y_scroll.set)
        self.profile_tree.pack(side="left", fill="both", expand=True)
        y_scroll.pack(side="right", fill="y")

        # --- Czyszczenie ---
        mid.grid_columnconfigure(1, weight=1)

        self.drop_dupes_button = ttk.Button(
            mid,
            text="Usuń pełne duplikaty",
            state="disabled",
            command=self._on_drop_duplicates,
        )
        self.drop_dupes_button.grid(row=0, column=0, columnspan=2, sticky="ew", pady=4)

        ttk.Label(mid, text="Braki — kolumna:").grid(row=1, column=0, sticky="w", pady=2)
        self.missing_column = ttk.Combobox(mid, state="disabled")
        self.missing_column.grid(row=1, column=1, sticky="ew", pady=2)

        ttk.Label(mid, text="Strategia:").grid(row=2, column=0, sticky="w", pady=2)
        self.missing_strategy = ttk.Combobox(
            mid,
            state="disabled",
            values=("drop", "mean", "median", "mode"),
        )
        self.missing_strategy.set("median")
        self.missing_strategy.grid(row=2, column=1, sticky="ew", pady=2)

        self.apply_missing_button = ttk.Button(
            mid,
            text="Zastosuj strategię braków",
            state="disabled",
            command=self._on_apply_missing,
        )
        self.apply_missing_button.grid(row=3, column=0, columnspan=2, sticky="ew", pady=4)

        ttk.Separator(mid, orient="horizontal").grid(
            row=4, column=0, columnspan=2, sticky="ew", pady=8
        )

        ttk.Label(mid, text="Zakres — kolumna:").grid(row=5, column=0, sticky="w", pady=2)
        self.range_column = ttk.Combobox(mid, state="disabled")
        self.range_column.grid(row=5, column=1, sticky="ew", pady=2)

        ttk.Label(mid, text="Min:").grid(row=6, column=0, sticky="w", pady=2)
        self.range_min = ttk.Entry(mid, state="disabled")
        self.range_min.grid(row=6, column=1, sticky="ew", pady=2)

        ttk.Label(mid, text="Max:").grid(row=7, column=0, sticky="w", pady=2)
        self.range_max = ttk.Entry(mid, state="disabled")
        self.range_max.grid(row=7, column=1, sticky="ew", pady=2)

        ttk.Label(mid, text="Akcja:").grid(row=8, column=0, sticky="w", pady=2)
        self.range_action = ttk.Combobox(
            mid,
            state="disabled",
            values=("report", "remove", "clip"),
        )
        self.range_action.set("report")
        self.range_action.grid(row=8, column=1, sticky="ew", pady=2)

        self.apply_range_button = ttk.Button(
            mid,
            text="Zastosuj regułę zakresu",
            state="disabled",
            command=self._on_apply_range,
        )
        self.apply_range_button.grid(row=9, column=0, columnspan=2, sticky="ew", pady=4)

        ttk.Separator(mid, orient="horizontal").grid(
            row=10, column=0, columnspan=2, sticky="ew", pady=8
        )

        ttk.Label(mid, text="Outlier — kolumna:").grid(row=11, column=0, sticky="w", pady=2)
        self.outlier_column = ttk.Combobox(mid, state="disabled")
        self.outlier_column.grid(row=11, column=1, sticky="ew", pady=2)

        ttk.Label(mid, text="Akcja IQR:").grid(row=12, column=0, sticky="w", pady=2)
        self.outlier_action = ttk.Combobox(
            mid,
            state="disabled",
            values=("report", "remove", "mark"),
        )
        self.outlier_action.set("report")
        self.outlier_action.grid(row=12, column=1, sticky="ew", pady=2)

        self.apply_outlier_button = ttk.Button(
            mid,
            text="Zastosuj IQR",
            state="disabled",
            command=self._on_apply_outliers,
        )
        self.apply_outlier_button.grid(row=13, column=0, columnspan=2, sticky="ew", pady=4)

        self.reset_raw_button = ttk.Button(
            mid,
            text="Reset do danych surowych",
            state="disabled",
            command=self._on_reset_raw,
        )
        self.reset_raw_button.grid(row=14, column=0, columnspan=2, sticky="ew", pady=(10, 4))

        self.run_pipeline_button = ttk.Button(
            mid,
            text="Uruchom domyślny pipeline",
            state="disabled",
            command=self._on_run_default_pipeline,
        )
        self.run_pipeline_button.grid(row=15, column=0, columnspan=2, sticky="ew", pady=4)

        ttk.Label(mid, text="Audit log:").grid(row=16, column=0, columnspan=2, sticky="w", pady=(10, 2))
        self.audit_text = tk.Text(mid, height=10, wrap="word", state="disabled")
        self.audit_text.grid(row=17, column=0, columnspan=2, sticky="nsew", pady=2)
        mid.grid_rowconfigure(17, weight=1)

        # --- Wykres ---
        right.grid_columnconfigure(1, weight=1)

        ttk.Label(right, text="Typ wykresu:").grid(row=0, column=0, sticky="w", pady=4)
        self.chart_type = ttk.Combobox(
            right,
            state="readonly",
            values=("histogram", "scatter", "box", "bar"),
        )
        self.chart_type.set("histogram")
        self.chart_type.bind("<<ComboboxSelected>>", self._on_chart_type_changed)
        self.chart_type.grid(row=0, column=1, sticky="ew", pady=4)

        ttk.Label(right, text="Kolumna:").grid(row=1, column=0, sticky="w", pady=4)
        self.column_combo = ttk.Combobox(right, state="disabled")
        self.column_combo.grid(row=1, column=1, sticky="ew", pady=4)

        ttk.Label(right, text="X:").grid(row=2, column=0, sticky="w", pady=4)
        self.x_combo = ttk.Combobox(right, state="disabled")
        self.x_combo.grid(row=2, column=1, sticky="ew", pady=4)

        ttk.Label(right, text="Y:").grid(row=3, column=0, sticky="w", pady=4)
        self.y_combo = ttk.Combobox(right, state="disabled")
        self.y_combo.grid(row=3, column=1, sticky="ew", pady=4)

        ttk.Label(right, text="By (opcjonalnie):").grid(
            row=4, column=0, sticky="w", pady=4
        )
        self.by_combo = ttk.Combobox(right, state="disabled")
        self.by_combo.grid(row=4, column=1, sticky="ew", pady=4)

        self.hint_label = ttk.Label(
            right,
            text="Wybierz typ wykresu, aby zobaczyć dozwolone kolumny.",
            wraplength=260,
        )
        self.hint_label.grid(row=5, column=0, columnspan=2, sticky="w", pady=(8, 0))

        self.refresh_button = ttk.Button(
            right,
            text="Odśwież profil",
            state="disabled",
            command=self._on_refresh_profile_clicked,
        )
        self.refresh_button.grid(
            row=6, column=0, columnspan=2, sticky="ew", pady=(12, 4)
        )
        self.validate_button = ttk.Button(
            right,
            text="Sprawdź parametry",
            state="disabled",
            command=self._on_validate_params_clicked,
        )
        self.validate_button.grid(row=7, column=0, columnspan=2, sticky="ew", pady=4)

        self.plot_button = ttk.Button(
            right,
            text="Rysuj wykres",
            state="disabled",
            command=self._on_draw_plot_clicked,
        )
        self.plot_button.grid(row=8, column=0, columnspan=2, sticky="ew", pady=4)

        self.export_csv_button = ttk.Button(
            right,
            text="Zapisz cleaned CSV",
            state="disabled",
            command=self._on_export_csv_clicked,
        )
        self.export_csv_button.grid(
            row=9, column=0, columnspan=2, sticky="ew", pady=(12, 4)
        )

        self.export_png_button = ttk.Button(
            right,
            text="Eksportuj wykres (PNG)",
            state="disabled",
            command=self._on_export_png_clicked,
        )
        self.export_png_button.grid(row=10, column=0, columnspan=2, sticky="ew", pady=4)

        self.export_pdf_button = ttk.Button(
            right,
            text="Eksportuj wykres (PDF)",
            state="disabled",
            command=self._on_export_pdf_clicked,
        )
        self.export_pdf_button.grid(row=11, column=0, columnspan=2, sticky="ew", pady=4)

        plot_frame = ttk.Labelframe(self, text="Podgląd wykresu", padding=8)
        plot_frame.pack(fill="both", expand=True, pady=(10, 0))
        self.plot_container = ttk.Frame(plot_frame)
        self.plot_container.pack(fill="both", expand=True)

        self.plot_placeholder = ttk.Label(
            self.plot_container,
            text="Tu pojawi się wykres po kliknięciu „Rysuj wykres”.",
            anchor="center",
        )
        self.plot_placeholder.pack(fill="both", expand=True)

    def _set_initial_text(self) -> None:
        self.summary_text.insert(
            "1.0",
            "Wczytaj plik CSV, aby zobaczyć podsumowanie zbioru.",
        )
        self._clear_profile_tree()
        self._render_audit_log()

    def _clear_profile_tree(self) -> None:
        for item in self.profile_tree.get_children():
            self.profile_tree.delete(item)

    def _replace_text(self, widget: tk.Text, content: str) -> None:
        widget.config(state="normal")
        widget.delete("1.0", tk.END)
        widget.insert("1.0", content)
        widget.config(state="normal")

    def _render_audit_log(self) -> None:
        self.audit_text.config(state="normal")
        self.audit_text.delete("1.0", tk.END)
        if self.state.session is None or not self.state.session.audit_log:
            self.audit_text.insert("1.0", "(brak operacji)")
        else:
            self.audit_text.insert(
                "1.0",
                "\n".join(f"- {line}" for line in self.state.session.audit_log),
            )
        self.audit_text.config(state="disabled")

    def _destroy_current_canvas(self) -> None:
        """Usuwa poprzedni canvas i zamyka Figure (wymóg Lab 9)."""
        if self._canvas is not None:
            self._canvas.get_tk_widget().destroy()
            self._canvas = None

        if self.state.current_figure is not None:
            plt.close(self.state.current_figure)
            self.state.current_figure = None

        for child in self.plot_container.winfo_children():
            child.destroy()

    def _clear_plot(self) -> None:
        self._destroy_current_canvas()
        self.plot_placeholder = ttk.Label(
            self.plot_container,
            text="Tu pojawi się wykres po kliknięciu „Rysuj wykres”.",
            anchor="center",
        )
        self.plot_placeholder.pack(fill="both", expand=True)
        self._set_export_plot_state(enabled=False)

    def _show_figure(self, fig: Figure) -> None:
        self._destroy_current_canvas()
        self.state.current_figure = fig
        self._canvas = FigureCanvasTkAgg(fig, master=self.plot_container)
        self._canvas.draw()
        self._canvas.get_tk_widget().pack(fill="both", expand=True)
        self._set_export_plot_state(enabled=True)

    def _set_export_plot_state(self, *, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        self.export_png_button.configure(state=state)
        self.export_pdf_button.configure(state=state)

    def _numeric_columns(self) -> list[str]:
        if self.state.session is None:
            return []
        cols: list[str] = []
        for name in self.state.session.current.columns:
            series = pd.to_numeric(self.state.session.current[name], errors="coerce")
            if series.notna().any():
                cols.append(str(name))
        return cols

    def _categorical_columns(self) -> list[str]:
        if self.state.session is None:
            return []
        numeric = set(self._numeric_columns())
        return [
            str(name)
            for name in self.state.session.current.columns
            if str(name) not in numeric
            or self.state.session.current[name].dtype == object
            or str(self.state.session.current[name].dtype) == "string"
        ]

    def _all_columns(self) -> list[str]:
        if self.state.session is None:
            return []
        return [str(c) for c in self.state.session.current.columns]

    def _reset_parameter_selections(self) -> None:
        self.chart_type.set("histogram")
        for combo in (self.column_combo, self.x_combo, self.y_combo, self.by_combo):
            combo.configure(values=())
            combo.set("")

    def _set_cleaning_controls_state(self, loaded: bool) -> None:
        state = "readonly" if loaded else "disabled"
        entry_state = "normal" if loaded else "disabled"
        btn = "normal" if loaded else "disabled"

        for combo in (
            self.missing_column,
            self.missing_strategy,
            self.range_column,
            self.range_action,
            self.outlier_column,
            self.outlier_action,
        ):
            combo.configure(state=state)

        self.range_min.configure(state=entry_state)
        self.range_max.configure(state=entry_state)

        for button in (
            self.drop_dupes_button,
            self.apply_missing_button,
            self.apply_range_button,
            self.apply_outlier_button,
            self.reset_raw_button,
            self.run_pipeline_button,
        ):
            button.configure(state=btn)

        if not loaded:
            for combo in (
                self.missing_column,
                self.range_column,
                self.outlier_column,
            ):
                combo.configure(values=())
                combo.set("")
            self.missing_strategy.set("median")
            self.range_action.set("report")
            self.outlier_action.set("report")
            self.range_min.configure(state="normal")
            self.range_max.configure(state="normal")
            self.range_min.delete(0, tk.END)
            self.range_max.delete(0, tk.END)
            self.range_min.configure(state="disabled")
            self.range_max.configure(state="disabled")

    def _update_cleaning_selectors(self) -> None:
        if self.state.session is None:
            self._set_cleaning_controls_state(loaded=False)
            return

        all_cols = self._all_columns()
        numeric = self._numeric_columns()

        self.missing_column.configure(values=all_cols, state="readonly")
        self.missing_column.set(all_cols[0] if all_cols else "")
        self.missing_strategy.configure(state="readonly")

        self.range_column.configure(values=numeric, state="readonly")
        self.range_column.set(numeric[0] if numeric else "")
        self.range_action.configure(state="readonly")
        self.range_min.configure(state="normal")
        self.range_max.configure(state="normal")
        if not self.range_min.get().strip():
            self.range_min.delete(0, tk.END)
            self.range_min.insert(0, "0")
        if not self.range_max.get().strip():
            self.range_max.delete(0, tk.END)
            self.range_max.insert(0, "100")

        self.outlier_column.configure(values=numeric, state="readonly")
        self.outlier_column.set(numeric[0] if numeric else "")
        self.outlier_action.configure(state="readonly")

    def _set_controls_state(self, loaded: bool) -> None:
        self.chart_type.configure(state="readonly" if loaded else "disabled")
        self.refresh_button.configure(state="normal" if loaded else "disabled")
        self.validate_button.configure(state="normal" if loaded else "disabled")
        self.plot_button.configure(state="normal" if loaded else "disabled")
        self.clear_button.configure(state="normal" if loaded else "disabled")
        self.export_csv_button.configure(state="normal" if loaded else "disabled")
        self._set_cleaning_controls_state(loaded=loaded)
        if not loaded:
            for combo in (self.column_combo, self.x_combo, self.y_combo, self.by_combo):
                combo.configure(state="disabled", values=())
                combo.set("")
            self.hint_label.config(
                text="Wczytaj CSV, aby wybrać poprawne kolumny dla wykresu."
            )
            self._set_export_plot_state(enabled=False)

    def _set_combo(self, combo: ttk.Combobox, values: list[str], enabled: bool) -> None:
        if not enabled:
            combo.configure(state="disabled", values=())
            combo.set("")
            return
        combo.configure(state="readonly", values=values)
        combo.set(values[0] if values else "")

    def _update_column_selectors(self) -> None:
        if self.state.session is None:
            self._set_controls_state(loaded=False)
            return

        chart = self.chart_type.get().strip().lower() or "histogram"
        numeric = self._numeric_columns()
        categorical = self._categorical_columns()
        all_cols = self._all_columns()

        if chart == "histogram":
            self._set_combo(self.column_combo, numeric, enabled=True)
            self._set_combo(self.x_combo, [], enabled=False)
            self._set_combo(self.y_combo, [], enabled=False)
            self._set_combo(self.by_combo, [], enabled=False)
            self.hint_label.config(text="Histogram: wybierz kolumnę numeryczną.")
        elif chart == "scatter":
            self._set_combo(self.column_combo, [], enabled=False)
            self._set_combo(self.x_combo, numeric, enabled=True)
            self._set_combo(self.y_combo, numeric, enabled=True)
            self._set_combo(self.by_combo, [], enabled=False)
            if len(numeric) >= 2:
                self.y_combo.set(numeric[1])
            self.hint_label.config(text="Scatter: obie osie muszą być numeryczne.")
        elif chart == "box":
            self._set_combo(self.column_combo, numeric, enabled=True)
            self._set_combo(self.x_combo, [], enabled=False)
            self._set_combo(self.y_combo, [], enabled=False)
            self._set_combo(self.by_combo, all_cols, enabled=True)
            self.by_combo.set("")
            self.hint_label.config(
                text="Box: kolumna numeryczna; By opcjonalnie (grupowanie)."
            )
        elif chart == "bar":
            bar_cols = categorical or all_cols
            self._set_combo(self.column_combo, bar_cols, enabled=True)
            self._set_combo(self.x_combo, [], enabled=False)
            self._set_combo(self.y_combo, [], enabled=False)
            self._set_combo(self.by_combo, [], enabled=False)
            self.hint_label.config(text="Bar: wybierz kolumnę kategoryczną.")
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
        loaded = self.state.session is not None

        if self.state.loaded_path is not None:
            self.file_label.config(text=f"Wybrano: {self.state.loaded_path}")
        else:
            self.file_label.config(text="Brak wczytanego pliku")

        self._set_controls_state(loaded=loaded)

        if not loaded:
            self._replace_text(
                self.summary_text,
                "Wczytaj plik CSV, aby zobaczyć podsumowanie zbioru.",
            )
            self._clear_profile_tree()
            self._reset_parameter_selections()
            self.chart_type.configure(state="disabled")
            self._clear_plot()
            self._render_audit_log()
            return

        if reset_params:
            self._reset_parameter_selections()
            self._clear_plot()

        self._update_cleaning_selectors()
        self._update_column_selectors()
        self._render_profile()
        self._render_audit_log()

    def _on_chart_type_changed(self, _event=None) -> None:
        if self.state.session is None:
            return
        self._update_column_selectors()
        self.status_label.config(
            text=f"Stan: typ wykresu = {self.chart_type.get()}"
        )

    def _on_clear_session_clicked(self) -> None:
        self.state.session = None
        self.state.loaded_path = None
        self.refresh_controls(reset_params=True)
        self.status_label.config(text="Stan: sesja wyczyszczona")

    def _require_session(self) -> DataSession | None:
        if self.state.session is None:
            messagebox.showwarning("Brak danych", "Najpierw wczytaj plik CSV.")
            return None
        return self.state.session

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
        strategy = self.missing_strategy.get().strip()
        if not column:
            messagebox.showwarning("Brak kolumny", "Wybierz kolumnę dla braków.")
            return
        try:
            touched = session.handle_missing(column, strategy=strategy)
        except ValueError as exc:
            messagebox.showwarning("Błąd braków", str(exc))
            return
        self._after_data_changed(
            f"Stan: braki '{column}' strategią '{strategy}' (dotknięto {touched})"
        )

    def _on_apply_range(self) -> None:
        session = self._require_session()
        if session is None:
            return
        column = self.range_column.get().strip()
        action = self.range_action.get().strip()
        if not column:
            messagebox.showwarning("Brak kolumny", "Wybierz kolumnę zakresu.")
            return
        try:
            min_value = float(self.range_min.get().strip())
            max_value = float(self.range_max.get().strip())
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
        action = self.outlier_action.get().strip()
        if not column:
            messagebox.showwarning("Brak kolumny", "Wybierz kolumnę outlierów.")
            return
        try:
            count = session.handle_outliers(column, factor=1.5, action=action)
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
        # Domyślny pipeline jak w main.py (bezpieczne no-op gdy brak kolumn)
        cols = set(session.current.columns)
        session.drop_exact_duplicates()
        if "total_bedrooms" in cols:
            session.handle_missing("total_bedrooms", strategy="median")
        if "ocean_proximity" in cols:
            session.handle_missing("ocean_proximity", strategy="mode")
        if "median_income" in cols:
            session.handle_missing("median_income", strategy="median")
        if "households" in cols:
            session.handle_missing("households", strategy="drop")
        if "longitude" in cols:
            session.apply_range_rule("longitude", -124.5, -114.0, action="report")
            session.apply_range_rule("longitude", -124.5, -114.0, action="remove")
        if "latitude" in cols:
            session.apply_range_rule("latitude", 32.0, 42.5, action="report")
            session.apply_range_rule("latitude", 32.0, 42.5, action="remove")
        if "housing_median_age" in cols:
            session.apply_range_rule("housing_median_age", 0, 100, action="report")
            session.apply_range_rule("housing_median_age", 0, 100, action="remove")
        if "median_house_value" in cols:
            session.handle_outliers("median_house_value", factor=1.5, action="report")
            session.handle_outliers("median_house_value", factor=1.5, action="mark")
        self._after_data_changed("Stan: uruchomiono domyślny pipeline czyszczenia")

    def _validate_selected_params(self) -> tuple[bool, str]:
        if self.state.session is None:
            return False, "Najpierw wczytaj plik CSV."

        chart = self.chart_type.get().strip().lower()
        numeric = set(self._numeric_columns())
        categorical = set(self._categorical_columns())

        if chart == "histogram":
            column = self.column_combo.get().strip()
            if not column:
                return False, "Histogram wymaga wybranej kolumny."
            if column not in numeric:
                return False, f"Kolumna '{column}' nie jest numeryczna."
            return True, f"OK: histogram({column})"

        if chart == "scatter":
            x = self.x_combo.get().strip()
            y = self.y_combo.get().strip()
            if not x or not y:
                return False, "Scatter wymaga kolumn X oraz Y."
            if x not in numeric or y not in numeric:
                return False, "Scatter wymaga numerycznych X i Y."
            return True, f"OK: scatter(x={x}, y={y})"

        if chart == "box":
            column = self.column_combo.get().strip()
            by = self.by_combo.get().strip()
            if not column:
                return False, "Box wymaga kolumny numerycznej."
            if column not in numeric:
                return False, f"Kolumna '{column}' nie jest numeryczna."
            if by and by not in self.state.session.current.columns:
                return False, f"Kolumna grupująca '{by}' nie istnieje."
            suffix = f", by={by}" if by else ""
            return True, f"OK: box({column}{suffix})"

        if chart == "bar":
            column = self.column_combo.get().strip()
            if not column:
                return False, "Bar wymaga kolumny kategorycznej."
            if column not in self.state.session.current.columns:
                return False, f"Kolumna '{column}' nie istnieje."
            if column in numeric and column not in categorical:
                nunique = int(self.state.session.current[column].nunique(dropna=True))
                if nunique > 30:
                    return (
                        False,
                        f"Kolumna '{column}' wygląda na ciągłą ({nunique} unikalnych). "
                        "Wybierz kolumnę kategoryczną.",
                    )
            return True, f"OK: bar({column})"

        return False, f"Nieobsługiwany typ wykresu: {chart!r}"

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
            by = self.by_combo.get().strip()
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

        assert self.state.session is not None
        chart = self.chart_type.get().strip().lower()
        params = self._plot_params_from_controls()

        try:
            fig = build_figure(self.state.session, chart, **params)
            self._show_figure(fig)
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
        if self.state.session is None:
            messagebox.showwarning("Brak danych", "Najpierw wczytaj plik CSV.")
            return

        path_str = filedialog.asksaveasfilename(
            title="Zapisz cleaned CSV",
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
            self.state.session.current.to_csv(path, index=False)
        except OSError as exc:
            messagebox.showerror(
                "Błąd zapisu",
                f"Nie udało się zapisać CSV:\n{exc}",
            )
            self.status_label.config(text="Stan: błąd zapisu CSV")
            return

        self.status_label.config(text=f"Stan: zapisano CSV → {path.name}")
        messagebox.showinfo("Zapisano", f"Zapisano cleaned CSV:\n{path}")

    def _export_current_figure(self, *, fmt: str) -> None:
        if self.state.current_figure is None:
            messagebox.showwarning(
                "Brak wykresu",
                "Najpierw narysuj wykres przyciskiem „Rysuj wykres”.",
            )
            return

        fmt = fmt.lower().strip()
        if fmt == "png":
            filetypes = [("PNG", "*.png"), ("All files", "*.*")]
            initial = "wykres.png"
        elif fmt == "pdf":
            filetypes = [("PDF", "*.pdf"), ("All files", "*.*")]
            initial = "wykres.pdf"
        else:
            messagebox.showerror("Błąd", f"Nieobsługiwany format: {fmt}")
            return

        path_str = filedialog.asksaveasfilename(
            title=f"Eksportuj wykres ({fmt.upper()})",
            defaultextension=f".{fmt}",
            initialfile=initial,
            filetypes=filetypes,
        )
        if not path_str:
            self.status_label.config(text=f"Stan: anulowano eksport {fmt.upper()}")
            return

        path = Path(path_str)
        if path.suffix.lower() != f".{fmt}":
            path = path.with_suffix(f".{fmt}")

        try:
            save_figure(self.state.current_figure, path)
        except OSError as exc:
            messagebox.showerror(
                "Błąd zapisu",
                f"Nie udało się zapisać wykresu:\n{exc}",
            )
            self.status_label.config(text=f"Stan: błąd eksportu {fmt.upper()}")
            return
        except Exception as exc:
            messagebox.showerror(
                "Błąd eksportu",
                f"Wystąpił nieoczekiwany problem:\n{exc}",
            )
            self.status_label.config(text=f"Stan: błąd eksportu {fmt.upper()}")
            return

        self.status_label.config(text=f"Stan: zapisano wykres → {path.name}")
        messagebox.showinfo("Zapisano", f"Zapisano wykres ({fmt.upper()}):\n{path}")

    def _on_export_png_clicked(self) -> None:
        self._export_current_figure(fmt="png")

    def _on_export_pdf_clicked(self) -> None:
        self._export_current_figure(fmt="pdf")

    def _render_profile(self) -> None:
        if self.state.session is None:
            self._set_initial_text()
            return

        summary = self.state.session.summary()
        profile = self.state.session.profile()

        summary_lines = [
            f"Plik: {self.state.loaded_path}",
            f"Wiersze: {summary['rows']}",
            f"Kolumny: {summary['columns']}",
            f"Duplikaty: {summary['duplicate_rows']}",
        ]

        self._replace_text(self.summary_text, "\n".join(summary_lines))
        self._clear_profile_tree()
        for index, row in profile.iterrows():
            self.profile_tree.insert(
                "",
                "end",
                values=(
                    str(index),
                    row["dtype"],
                    int(row["missing"]),
                    float(row["missing_pct"]),
                    int(row["unique"]),
                ),
            )

    def _on_refresh_profile_clicked(self) -> None:
        if self.state.session is None:
            messagebox.showwarning(
                "Brak danych",
                "Najpierw wczytaj plik CSV, aby odświeżyć profil.",
            )
            return
        self.refresh_controls(reset_params=False)
        self.status_label.config(text="Stan: profil i kontrolki odświeżone")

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
        previous_path = self.state.loaded_path
        try:
            session = self._load_session_from_path(path)
        except UnicodeDecodeError:
            messagebox.showerror(
                "Błąd wczytywania",
                "Nie udało się odczytać pliku (problem z kodowaniem znaków).",
            )
            self.status_label.config(text="Stan: błąd kodowania pliku")
            return
        except ValueError as exc:
            messagebox.showerror(
                "Błąd danych",
                f"Plik nie mógł zostać wczytany:\n{exc}",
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

        self.state.session = session
        self.state.loaded_path = path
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
