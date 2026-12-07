import csv
import io
import warnings
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd

MISSING_STRATEGIES = ("drop", "mean", "median", "mode")
RANGE_ACTIONS = ("report", "remove", "clip")
OUTLIER_ACTIONS = ("report", "remove", "mark")
TYPE_TARGETS = ("float", "int", "text", "category", "datetime")


def _is_numeric_dtype(series: pd.Series) -> bool:
    return pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(
        series
    )


def _is_special_dtype(series: pd.Series) -> bool:
    """Kategorie i daty nie są traktowane jako liczby, nawet jeśli dałoby się je skonwertować."""
    return isinstance(series.dtype, pd.CategoricalDtype) or (
        pd.api.types.is_datetime64_any_dtype(series)
    )


def _as_text(series: pd.Series) -> pd.Series:
    return series.astype(str).where(series.notna())


def convert_series(series: pd.Series, target: str) -> pd.Series:
    """Konwersja typu; wartości, których nie da się skonwertować, stają się brakami."""
    if target not in TYPE_TARGETS:
        raise ValueError(f"Nieobsługiwany typ docelowy: {target!r}")

    if target in ("float", "int"):
        if pd.api.types.is_bool_dtype(series) or _is_numeric_dtype(series):
            numbers = pd.to_numeric(series, errors="coerce").astype(float)
        else:
            # obsługa przecinka dziesiętnego (np. "3,5") i spacji
            cleaned = _as_text(series).str.strip().str.replace(",", ".", regex=False)
            numbers = pd.to_numeric(cleaned, errors="coerce")
        if target == "float":
            return numbers.astype(float)
        fractional = int((numbers.notna() & (numbers % 1 != 0)).sum())
        if fractional:
            raise ValueError(
                f"{fractional} wartości ma część ułamkową — wybierz 'float' "
                "albo najpierw popraw dane"
            )
        return numbers.astype("Int64")

    if target == "text":
        return _as_text(series)

    if target == "category":
        return series.astype("category")

    if _is_numeric_dtype(series):
        raise ValueError("Konwersja liczb na datę nie jest obsługiwana")
    return pd.to_datetime(
        _as_text(series), errors="coerce", format="mixed", dayfirst=True
    )


def _format_value(value) -> str:
    if isinstance(value, float):
        return f"{value:.4g}"
    return str(value)


@dataclass
class DataSession:
    raw: pd.DataFrame
    current: pd.DataFrame = field(init=False)
    audit_log: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.current = self.raw.copy(deep=True)

    @classmethod
    def from_csv(cls, path: Path) -> "DataSession":
        # sep=None korzysta z mechanizmu wykrywania separatora silnika Python.
        # utf-8-sig usuwa BOM (Excel „CSV UTF-8”), którego silnik "python" z sep=None
        # nie usuwa — pierwsza kolumna miałaby nazwę "\ufeff...".
        # Plik spoza UTF-8 kończy się UnicodeDecodeError.
        text = Path(path).read_bytes().decode("utf-8-sig")
        # index_col=False: wiersz z nadmiarowymi polami ma dać błąd, a nie ciche
        # przesunięcie pierwszych kolumn do indeksu.
        # pandas 2.x przy index_col=False zgłasza nadmiarowe pola tylko jako
        # ParserWarning i obcina wiersz; pandas 3.x rzuca ParserError.
        # Ostrzeżenie zamieniamy na błąd, żeby zachowanie nie zależało od wersji.
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", pd.errors.ParserWarning)
                frame = pd.read_csv(
                    io.StringIO(text), sep=None, engine="python", index_col=False
                )
        except pd.errors.ParserWarning as exc:
            raise ValueError(f"Wadliwy wiersz w pliku: {exc}") from exc
        except csv.Error as exc:
            raise ValueError(f"Nie udało się rozpoznać separatora CSV: {exc}") from exc
        except pd.errors.ParserError as exc:
            raise ValueError(f"Wadliwy wiersz w pliku: {exc}") from exc
        if frame.empty:
            raise ValueError("Plik nie zawiera rekordów")
        return cls(frame)

    def profile(self) -> pd.DataFrame:
        return pd.DataFrame({
            "dtype": self.current.dtypes.astype(str),
            "missing": self.current.isna().sum(),
            "missing_pct": self.current.isna().mean().mul(100).round(2),
            "unique": self.current.nunique(dropna=True),
        })

    def summary(self) -> dict:
        """Krótki przegląd zbioru: rozmiar, duplikaty, statystyki opisowe."""
        return {
            "rows": int(self.current.shape[0]),
            "columns": int(self.current.shape[1]),
            "duplicate_rows": int(self.current.duplicated().sum()),
            "dtypes": self.current.dtypes.astype(str).to_dict(),
            "describe": self.current.describe(include="all").to_string(),
        }

    def statistics(self) -> pd.DataFrame:
        """Statystyki opisowe: jeden wiersz na kolumnę zbioru."""
        return self.current.describe(include="all").T

    def _append(self, message: str) -> None:
        self.audit_log.append(f"[{datetime.now():%H:%M:%S}] {message}")

    def _log(
        self,
        message: str,
        *,
        rows_before: int,
        rows_after: int,
        values_changed: int = 0,
    ) -> None:
        self._append(
            f"{message} | wiersze: przed={rows_before}, po={rows_after}, "
            f"usunięto={rows_before - rows_after}; "
            f"zmienione wartości={values_changed}"
        )

    def _require_column(self, column: str) -> pd.Series:
        if column not in self.current.columns:
            raise ValueError(f"Brak kolumny: {column}")
        return self.current[column]

    def _numeric_values(self, column: str) -> pd.Series:
        series = self._require_column(column)
        if _is_special_dtype(series):
            raise ValueError(
                f"Kolumna '{column}' ma typ {series.dtype} — najpierw zmień typ na liczbowy"
            )
        values = pd.to_numeric(series, errors="coerce")
        if values.notna().sum() == 0:
            raise ValueError(f"Kolumna '{column}' nie zawiera wartości liczbowych")
        return values

    def count_conversion_failures(self, column: str, target: str) -> int:
        """Ile niepustych wartości zostałoby zamienionych na braki (bez zmiany danych)."""
        series = self._require_column(column)
        converted = convert_series(series, target)
        return int((converted.isna() & series.notna()).sum())

    def convert_type(self, column: str, target: str) -> int:
        """Zmienia typ kolumny. Zwraca liczbę wartości, których nie udało się skonwertować."""
        series = self._require_column(column)
        converted = convert_series(series, target)
        failed = int((converted.isna() & series.notna()).sum())
        converted_ok = int(converted.notna().sum())
        before = len(self.current)
        self.current[column] = converted
        self._append(
            f"Zmieniono typ '{column}': {series.dtype} → {converted.dtype} "
            f"(skonwertowano={converted_ok}, nieudane→brak={failed}) "
            f"| wiersze: przed={before}, po={len(self.current)}, usunięto=0"
        )
        return failed

    def drop_exact_duplicates(self) -> int:
        before = len(self.current)
        self.current = self.current.drop_duplicates().copy()
        removed = before - len(self.current)
        self._log(
            "Usunięto pełne duplikaty",
            rows_before=before,
            rows_after=len(self.current),
        )
        return removed

    def handle_missing(
        self,
        column: str,
        strategy: str = "drop",
    ) -> int:
        """
        Strategie braków:
        - drop: usuń wiersze z brakiem w kolumnie
        - mean / median / mode: imputacja (tylko wskazana kolumna)

        Zwraca liczbę obsłużonych braków (usuniętych wierszy lub uzupełnionych wartości).
        """
        series = self._require_column(column)
        if strategy not in MISSING_STRATEGIES:
            raise ValueError("strategy musi być: drop, mean, median albo mode")

        before = len(self.current)
        missing_before = int(series.isna().sum())

        if strategy == "drop":
            self.current = self.current.dropna(subset=[column]).copy()
            self._log(
                f"Braki w '{column}' strategią 'drop' (braków={missing_before})",
                rows_before=before,
                rows_after=len(self.current),
            )
            return before - len(self.current)

        if strategy in ("mean", "median"):
            if not _is_numeric_dtype(series):
                raise ValueError(
                    f"Strategia '{strategy}' wymaga kolumny liczbowej, "
                    f"a '{column}' ma typ {series.dtype}. Użyj 'mode' albo 'drop'."
                )
            value = series.mean() if strategy == "mean" else series.median()
        else:
            modes = series.mode(dropna=True)
            value = modes.iloc[0] if not modes.empty else float("nan")

        if pd.isna(value):
            raise ValueError(
                f"Nie można wyliczyć '{strategy}' dla kolumny '{column}' "
                "(brak niepustych wartości)"
            )

        type_note = ""
        if (
            missing_before
            and pd.api.types.is_integer_dtype(series)
            and float(value) % 1 != 0
        ):
            series = series.astype("Float64")
            type_note = ", typ zmieniony na Float64"

        self.current[column] = series.fillna(value)
        filled = missing_before - int(self.current[column].isna().sum())
        self._log(
            f"Braki w '{column}' strategią '{strategy}' "
            f"(braków={missing_before}, wartość={_format_value(value)}{type_note})",
            rows_before=before,
            rows_after=len(self.current),
            values_changed=filled,
        )
        return filled

    def apply_range_rule(
        self,
        column: str,
        min_value: float,
        max_value: float,
        action: str = "report",
    ) -> int:
        """
        Reguła zakresu dla jednej kolumny.
        action:
        - report: tylko zlicz (nie zmienia danych)
        - remove: usuń wiersze poza zakresem
        - clip: przytnij wartości do [min, max]
        """
        if action not in RANGE_ACTIONS:
            raise ValueError("action musi być: report, remove albo clip")
        if min_value > max_value:
            raise ValueError("min_value nie może być większe od max_value")

        values = self._numeric_values(column)
        # NaN (braki i wartości nieliczbowe) nie są traktowane jako naruszenie zakresu
        mask = ((values < min_value) | (values > max_value)).fillna(False)
        count = int(mask.sum())
        non_numeric = int((values.isna() & self.current[column].notna()).sum())
        rule = f"'{column}' [{min_value}, {max_value}]"
        if non_numeric:
            rule += f" (pominięto nieliczbowe={non_numeric})"
        before = len(self.current)

        if action == "report":
            self._append(
                f"Reguła zakresu {rule}: wykryto={count} (bez zmian danych)"
            )
            return count

        if action == "remove":
            self.current = self.current.loc[~mask].copy()
            self._log(
                f"Usunięto rekordy poza zakresem {rule}",
                rows_before=before,
                rows_after=len(self.current),
            )
            return count

        series = self.current[column]
        if not _is_numeric_dtype(series):
            raise ValueError(
                f"Przycinanie wymaga kolumny liczbowej, a '{column}' ma typ {series.dtype}"
            )
        replacement = values[mask].clip(min_value, max_value)
        if pd.api.types.is_integer_dtype(series):
            if (replacement % 1 == 0).all():
                replacement = replacement.astype(series.dtype)
            else:
                series = series.astype(float)
        series = series.copy()
        series.loc[mask] = replacement
        self.current[column] = series
        self._log(
            f"Przycięto wartości poza zakresem {rule}",
            rows_before=before,
            rows_after=len(self.current),
            values_changed=count,
        )
        return count

    def bin_column(
        self,
        column: str,
        bins: int | list[float],
        new_column: str | None = None,
    ) -> int:
        """
        Dodaje kolumnę kategorii (przedziałów) na podstawie kolumny liczbowej.
        bins: liczba przedziałów o równej szerokości albo lista granic.
        Zwraca liczbę wartości przypisanych do przedziałów.
        """
        values = self._numeric_values(column)
        if isinstance(bins, int):
            if not 2 <= bins <= 30:
                raise ValueError("Liczba przedziałów musi być z zakresu 2–30")
            if values.nunique() < 2:
                raise ValueError(f"Kolumna '{column}' jest stała — nie da się jej podzielić")
            _, edges = pd.cut(values.dropna(), bins=bins, retbins=True)
            edges = list(edges)
        else:
            edges = list(bins)
            if len(edges) < 3 or any(b <= a for a, b in zip(edges, edges[1:])):
                raise ValueError("Granice przedziałów muszą być rosnące (co najmniej 3)")

        labels = [
            f"{'[' if i == 0 else '('}{low:.4g}, {high:.4g}]"
            for i, (low, high) in enumerate(zip(edges, edges[1:]))
        ]
        if len(set(labels)) != len(labels):
            raise ValueError("Przedziały są zbyt wąskie — zmniejsz ich liczbę")
        groups = pd.cut(values, bins=edges, labels=labels, include_lowest=True)

        target = new_column or f"{column}_group"
        before = len(self.current)
        self.current[target] = groups
        assigned = int(groups.notna().sum())
        outside = int((groups.isna() & values.notna()).sum())
        self._append(
            f"Utworzono kolumnę przedziałów '{target}' z '{column}' "
            f"(przedziały={len(labels)}): przypisano={assigned}, "
            f"poza przedziałami={outside} | wiersze: przed={before}, "
            f"po={len(self.current)}, usunięto=0"
        )
        return assigned

    def iqr_mask(self, column: str, factor: float = 1.5) -> pd.Series:
        values = pd.to_numeric(self.current[column], errors="coerce")
        q1, q3 = values.quantile([0.25, 0.75])
        iqr = q3 - q1
        if pd.isna(iqr) or iqr == 0:
            return pd.Series(False, index=self.current.index)
        return (values < q1 - factor * iqr) | (values > q3 + factor * iqr)

    def handle_outliers(
        self,
        column: str,
        factor: float = 1.5,
        action: str = "report",
    ) -> int:
        """
        Outliery metodą IQR.
        action: report | remove | mark
        mark dodaje kolumnę is_outlier_<column> (True/False).
        """
        if action not in OUTLIER_ACTIONS:
            raise ValueError("action musi być: report, remove albo mark")
        self._numeric_values(column)

        mask = self.iqr_mask(column, factor=factor).fillna(False)
        count = int(mask.sum())
        before = len(self.current)

        if action == "report":
            self._append(
                f"IQR outliery '{column}' (factor={factor}): "
                f"wykryto={count} (bez zmian danych)"
            )
            return count

        if action == "remove":
            self.current = self.current.loc[~mask].copy()
            self._log(
                f"Usunięto IQR outliery '{column}' (factor={factor})",
                rows_before=before,
                rows_after=len(self.current),
            )
            return count

        flag_col = f"is_outlier_{column}"
        self.current[flag_col] = mask.astype(bool)
        self._append(
            f"Oznaczono IQR outliery '{column}' (factor={factor}) "
            f"kolumną '{flag_col}': oznaczono={count} (wartości w '{column}' bez zmian)"
        )
        return count

    def reset(self) -> None:
        before = len(self.current)
        self.current = self.raw.copy(deep=True)
        self._append(
            "Przywrócono dane surowe — wcześniejsze operacje cofnięte "
            f"| wiersze: przed={before}, po={len(self.current)}"
        )
