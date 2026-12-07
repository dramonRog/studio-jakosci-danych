"""
Domyślne pipeline'y czyszczenia (wspólne dla main.py i GUI).

Profil zbioru jest rozpoznawany po nazwach kolumn. Kolejność kroków:
typy → duplikaty → reguły zakresu → braki → oznaczenie outlierów → przedziały.
Zakres jest przed brakami, żeby mediany nie były liczone z wartości niemożliwych.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from src.session import DataSession


@dataclass(frozen=True)
class DatasetProfile:
    name: str
    signature: tuple[str, ...]
    numeric_text: tuple[str, ...] = ()
    ranges: tuple[tuple[str, float, float], ...] = ()
    missing: tuple[tuple[str, str], ...] = ()
    outliers_mark: tuple[str, ...] = ()
    bins: tuple[tuple[str, tuple[float, ...], str], ...] = ()
    charts: tuple[tuple[str, str, dict], ...] = ()
    correlation_pair: tuple[str, str] = ("", "")
    decisions: tuple[str, ...] = field(default_factory=tuple)


REFERENCE_PROFILE = DatasetProfile(
    name="California Housing (zbiór prowadzącej)",
    signature=("MedInc", "HouseAge", "AveRooms", "AveOccup", "MedHouseVal"),
    numeric_text=("MedInc", "HouseAge", "Population", "MedHouseVal"),
    ranges=(
        ("MedInc", 0, 15.0001),
        ("HouseAge", 1, 52),
        ("AveRooms", 0, 200),
        ("AveBedrms", 0, 50),
        ("Population", 1, 40000),
        ("AveOccup", 0, 1300),
        ("Latitude", 32.0, 42.5),
        ("Longitude", -124.5, -114.0),
        ("MedHouseVal", 0, 5.00001),
    ),
    missing=(
        ("MedHouseVal", "drop"),
        ("Latitude", "drop"),
        ("Longitude", "drop"),
        ("MedInc", "median"),
        ("HouseAge", "median"),
        ("AveRooms", "median"),
        ("AveBedrms", "median"),
        ("Population", "median"),
        ("AveOccup", "median"),
    ),
    outliers_mark=("MedInc", "AveRooms", "AveOccup"),
    bins=(("HouseAge", (0, 10, 20, 30, 40, 52), "HouseAge_group"),),
    charts=(
        ("histogram", "histogram", {"column": "MedInc"}),
        ("scatter", "scatter", {"x": "MedInc", "y": "MedHouseVal"}),
        ("box", "box", {"column": "MedHouseVal", "by": "HouseAge_group"}),
        ("bar", "bar", {"column": "HouseAge_group"}),
    ),
    correlation_pair=("MedInc", "MedHouseVal"),
    decisions=(
        "Typy: MedInc, HouseAge, Population, MedHouseVal zawierają wpisy tekstowe "
        "(„brak”, „?”, „error”, „--”, „nieznane”, „do sprawdzenia”) — konwersja na float, "
        "wpisy błędne stają się brakami",
        "Duplikaty: usunięcie pełnych duplikatów (identyczne we wszystkich kolumnach)",
        "Zakres: granice fizyczne (wartości ujemne, współrzędne poza Kalifornią, "
        "MedInc > 15.0001 — limit kodowania spisu, AveRooms > 200, AveOccup > 1300) "
        "→ usunięcie rekordów; najpierw raport liczby naruszeń",
        "Braki: drop dla MedHouseVal (zmienna objaśniana — imputacja zafałszowałaby analizę) "
        "i współrzędnych (lokalizacji nie da się sensownie uzupełnić); mediana dla "
        "pozostałych kolumn (rozkłady skośne, mediana odporna na wartości skrajne)",
        "Outliery IQR (1.5): MedInc, AveRooms, AveOccup tylko oznaczone kolumnami "
        "is_outlier_* — IQR wskazuje 3–7% rekordów, to w większości prawdziwe dane",
        "HouseAge_group: przedziały wieku zabudowy jako kolumna kategoryczna do "
        "wykresu słupkowego i grupowania box plot",
    ),
)

SAMPLE_PROFILE = DatasetProfile(
    name="California Housing (próbka demonstracyjna)",
    signature=("median_income", "median_house_value", "ocean_proximity"),
    ranges=(
        ("longitude", -124.5, -114.0),
        ("latitude", 32.0, 42.5),
        ("housing_median_age", 0, 100),
    ),
    missing=(
        ("total_bedrooms", "median"),
        ("ocean_proximity", "mode"),
        ("median_income", "median"),
        ("households", "drop"),
    ),
    outliers_mark=("median_house_value",),
    charts=(
        ("histogram", "histogram", {"column": "median_income"}),
        ("scatter", "scatter", {"x": "median_income", "y": "median_house_value"}),
        ("box", "box", {"column": "median_house_value", "by": "ocean_proximity"}),
        ("bar", "bar", {"column": "ocean_proximity"}),
    ),
    correlation_pair=("median_income", "median_house_value"),
    decisions=(
        "Braki: median/mode dla wybranych kolumn; drop dla households",
        "Zakres: najpierw raport, potem usunięcie rekordów poza sensownym "
        "zakresem geograficznym/wieku",
        "Outliery median_house_value: oznaczenie kolumną flagi (nie usuwanie), "
        "bo ekstremalne ceny mogą być prawdziwe i wymagają decyzji analityka",
    ),
)

PROFILES = (REFERENCE_PROFILE, SAMPLE_PROFILE)


def detect_profile(frame: pd.DataFrame) -> DatasetProfile | None:
    columns = set(frame.columns)
    for profile in PROFILES:
        if set(profile.signature) <= columns:
            return profile
    return None


def require_profile(frame: pd.DataFrame) -> DatasetProfile:
    profile = detect_profile(frame)
    if profile is None:
        known = "; ".join(f"{p.name}: {', '.join(p.signature)}" for p in PROFILES)
        raise ValueError(
            "Nie rozpoznano zbioru — domyślny pipeline zna tylko zbiory z kolumnami "
            f"({known}). Dla innych plików użyj ręcznych operacji czyszczenia."
        )
    return profile


def add_derived_columns(session: DataSession, profile: DatasetProfile) -> None:
    for column, edges, target in profile.bins:
        session.bin_column(column, list(edges), new_column=target)


def prepare_raw_for_charts(session: DataSession, profile: DatasetProfile) -> None:
    """Dane „before” do wykresów: tylko parsowanie liczb i przedziały, bez czyszczenia."""
    for column in profile.numeric_text:
        session.convert_type(column, "float")
    add_derived_columns(session, profile)


def apply_default_cleaning(session: DataSession) -> DatasetProfile:
    profile = require_profile(session.current)

    for column in profile.numeric_text:
        session.convert_type(column, "float")

    session.drop_exact_duplicates()

    for column, low, high in profile.ranges:
        session.apply_range_rule(column, low, high, action="report")
        session.apply_range_rule(column, low, high, action="remove")

    for column, strategy in profile.missing:
        session.handle_missing(column, strategy=strategy)

    for column in profile.outliers_mark:
        session.handle_outliers(column, factor=1.5, action="report")
        session.handle_outliers(column, factor=1.5, action="mark")

    add_derived_columns(session, profile)
    return profile
