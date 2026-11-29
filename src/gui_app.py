from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from src.session import DataSession


@dataclass
class AppState:
    """Jawny stan aplikacji GUI (bez ukrytych globali)."""

    session: DataSession | None = None
    loaded_path: Path | None = None


class DataQualityApp(ttk.Frame):
    def __init__(self, master: tk.Tk) -> None:
        super().__init__(master, padding=12)
        self.master = master
        self.state = AppState()

        self.master.title("Studio jakości danych - GUI")
        self.master.geometry("980x680")
        self.master.minsize(900, 620)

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

        self.file_label = ttk.Label(top, text="Brak wczytanego pliku")
        self.file_label.pack(side="left", padx=(12, 0))

        self.status_label = ttk.Label(top, text="Stan: gotowy")
        self.status_label.pack(side="right")

        body = ttk.Panedwindow(self, orient="horizontal")
        body.pack(fill="both", expand=True)

        left = ttk.Labelframe(body, text="Profil danych", padding=8)
        right = ttk.Labelframe(body, text="Wybór parametrów", padding=8)
        body.add(left, weight=3)
        body.add(right, weight=2)

        self.summary_text = tk.Text(left, height=8, wrap="word")
        self.summary_text.pack(fill="x", pady=(0, 8))

        profile_container = ttk.Frame(left)
        profile_container.pack(fill="both", expand=True)

        columns = ("column", "dtype", "missing", "missing_pct", "unique")
        self.profile_tree = ttk.Treeview(
            profile_container,
            columns=columns,
            show="headings",
            height=15,
        )
        self.profile_tree.heading("column", text="column")
        self.profile_tree.heading("dtype", text="dtype")
        self.profile_tree.heading("missing", text="missing")
        self.profile_tree.heading("missing_pct", text="missing_pct")
        self.profile_tree.heading("unique", text="unique")
        self.profile_tree.column("column", width=180, anchor="w")
        self.profile_tree.column("dtype", width=120, anchor="w")
        self.profile_tree.column("missing", width=80, anchor="center")
        self.profile_tree.column("missing_pct", width=100, anchor="center")
        self.profile_tree.column("unique", width=80, anchor="center")

        y_scroll = ttk.Scrollbar(
            profile_container,
            orient="vertical",
            command=self.profile_tree.yview,
        )
        self.profile_tree.configure(yscrollcommand=y_scroll.set)

        self.profile_tree.pack(side="left", fill="both", expand=True)
        y_scroll.pack(side="right", fill="y")

        right.grid_columnconfigure(1, weight=1)

        ttk.Label(right, text="Typ wykresu:").grid(row=0, column=0, sticky="w", pady=4)
        self.chart_type = ttk.Combobox(
            right,
            state="readonly",
            values=("histogram", "scatter", "box", "bar"),
        )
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

        self.refresh_button = ttk.Button(
            right,
            text="Odśwież profil",
            state="disabled",
            command=self._on_refresh_profile_clicked,
        )
        self.refresh_button.grid(
            row=6, column=0, columnspan=2, sticky="ew", pady=(12, 4)
        )
        ttk.Button(right, text="Rysuj wykres", state="disabled").grid(
            row=7, column=0, columnspan=2, sticky="ew", pady=4
        )

    def _set_initial_text(self) -> None:
        self.summary_text.insert("1.0", "Wczytaj plik CSV, aby zobaczyć podsumowanie zbioru.")
        self._clear_profile_tree()

    def _clear_profile_tree(self) -> None:
        for item in self.profile_tree.get_children():
            self.profile_tree.delete(item)

    def _replace_text(self, widget: tk.Text, content: str) -> None:
        widget.config(state="normal")
        widget.delete("1.0", tk.END)
        widget.insert("1.0", content)
        widget.config(state="normal")

    def _set_controls_state(self, loaded: bool) -> None:
        state = "readonly" if loaded else "disabled"
        self.column_combo.configure(state=state)
        self.x_combo.configure(state=state)
        self.y_combo.configure(state=state)
        self.by_combo.configure(state=state)
        self.refresh_button.configure(state="normal" if loaded else "disabled")

    def _update_column_selectors(self) -> None:
        if self.state.session is None:
            self.column_combo.configure(values=())
            self.x_combo.configure(values=())
            self.y_combo.configure(values=())
            self.by_combo.configure(values=())
            return

        cols = list(self.state.session.current.columns)
        self.column_combo.configure(values=cols)
        self.x_combo.configure(values=cols)
        self.y_combo.configure(values=cols)
        self.by_combo.configure(values=cols)

        self.column_combo.set(cols[0] if cols else "")
        self.x_combo.set(cols[0] if cols else "")
        self.y_combo.set(cols[1] if len(cols) > 1 else (cols[0] if cols else ""))
        self.by_combo.set("")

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
        self._render_profile()
        self.status_label.config(text="Stan: profil odświeżony")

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
        self.file_label.config(text=f"Wybrano: {path}")
        self.status_label.config(text="Stan: plik wczytany poprawnie")
        self._set_controls_state(loaded=True)
        self._update_column_selectors()
        self._render_profile()


def run_gui() -> None:
    root = tk.Tk()
    app = DataQualityApp(root)
    app.focus_set()
    root.mainloop()
