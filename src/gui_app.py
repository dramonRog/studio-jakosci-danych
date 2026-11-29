from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk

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

        self.profile_text = tk.Text(left, wrap="none")
        self.profile_text.pack(fill="both", expand=True)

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

        ttk.Button(right, text="Odśwież profil", state="disabled").grid(
            row=6, column=0, columnspan=2, sticky="ew", pady=(12, 4)
        )
        ttk.Button(right, text="Rysuj wykres", state="disabled").grid(
            row=7, column=0, columnspan=2, sticky="ew", pady=4
        )

    def _set_initial_text(self) -> None:
        self.summary_text.insert("1.0", "Wczytaj plik CSV, aby zobaczyć podsumowanie zbioru.")
        self.profile_text.insert(
            "1.0",
            "Tutaj pojawi się profil kolumn (dtype, missing, missing_pct, unique).",
        )

    def _on_load_csv_clicked(self) -> None:
        """
        Na tym etapie (commit 1) tylko wybór ścieżki + zapis w stanie.
        Obsługa DataSession i błędów zostanie dodana w kolejnym commicie.
        """
        path_str = filedialog.askopenfilename(
            title="Wybierz plik CSV",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not path_str:
            self.status_label.config(text="Stan: anulowano wybór pliku")
            return

        self.state.loaded_path = Path(path_str)
        self.file_label.config(text=f"Wybrano: {self.state.loaded_path}")
        self.status_label.config(text="Stan: plik wybrany (ładowanie w następnym etapie)")


def run_gui() -> None:
    root = tk.Tk()
    app = DataQualityApp(root)
    app.focus_set()
    root.mainloop()
