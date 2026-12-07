from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from matplotlib.figure import Figure

from src.pipeline import REFERENCE_PROFILE, SAMPLE_PROFILE, apply_default_cleaning
from src.plots import build_figure
from src.report import build_change_report, write_change_report
from src.session import DataSession


def test_report_contains_before_after_and_audit(tmp_path: Path) -> None:
    session = DataSession(pd.DataFrame({"v": [1.0, 1.0, None, 4.0]}))
    session.drop_exact_duplicates()
    session.handle_missing("v", strategy="median")

    text = build_change_report(session, Path("dane.csv"), ["decyzja testowa"])
    assert "BEFORE (dane surowe)" in text
    assert "Wiersze=4" in text
    assert "AFTER (dane bieżące)" in text
    assert "Wiersze=3" in text
    assert "STATYSTYKI OPISOWE" in text
    assert "zmienione wartości=1" in text
    assert "decyzja testowa" in text

    out = tmp_path / "raport" / "report.txt"
    write_change_report(out, session)
    assert out.read_text(encoding="utf-8").startswith("Raport before/after")


def test_default_pipeline_rejects_unknown_dataset(dirty_frame: pd.DataFrame) -> None:
    session = DataSession(dirty_frame)
    with pytest.raises(ValueError, match="Nie rozpoznano zbioru"):
        apply_default_cleaning(session)
    assert session.audit_log == []


def test_default_pipeline_on_sample_file() -> None:
    path = Path(__file__).resolve().parents[1] / "data/raw/california_housing_dirty.csv"
    session = DataSession.from_csv(path)
    profile = apply_default_cleaning(session)
    assert profile is SAMPLE_PROFILE
    assert len(session.current) == 24
    assert session.current["total_bedrooms"].isna().sum() == 0
    assert "is_outlier_median_house_value" in session.current.columns


def _reference_frame() -> pd.DataFrame:
    rows = [
        ["1.5", "10", 5.0, 1.0, "100", 2.0, 34.0, -118.0, "1.2"],
        ["2.5", "25", 6.0, 1.1, "200", 2.5, 35.0, -119.0, "2.2"],
        ["2.5", "25", 6.0, 1.1, "200", 2.5, 35.0, -119.0, "2.2"],
        ["brak", "45", 4.0, 0.9, "300", 3.0, 36.0, -120.0, "3.2"],
        ["3.5", "-5", 7.0, 1.2, "400", 3.5, 37.0, -121.0, "4.2"],
        ["4.5", "30", 8.0, 1.3, "500", 4.0, 95.0, -122.0, "1.7"],
        ["5.5", "50", 9.0, 1.4, "600", 4.5, 38.0, -122.5, None],
    ]
    columns = [
        "MedInc", "HouseAge", "AveRooms", "AveBedrms", "Population",
        "AveOccup", "Latitude", "Longitude", "MedHouseVal",
    ]
    return pd.DataFrame(rows, columns=columns)


def test_reference_pipeline_on_controlled_frame() -> None:
    session = DataSession(_reference_frame())
    profile = apply_default_cleaning(session)
    current = session.current

    assert profile is REFERENCE_PROFILE
    # 7 wierszy: −1 duplikat, −1 HouseAge=-5, −1 Latitude=95, −1 brak MedHouseVal
    assert len(current) == 3
    assert current["MedInc"].dtype == float
    assert current.isna().sum().sum() == 0
    assert "brak" not in current["MedInc"].astype(str).tolist()
    assert str(current["HouseAge_group"].dtype) == "category"
    assert {"is_outlier_MedInc", "is_outlier_AveRooms", "is_outlier_AveOccup"} <= set(current.columns)
    assert any("nieudane→brak=1" in line for line in session.audit_log)


def test_correlation_chart_from_build_figure() -> None:
    session = DataSession(
        pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [2.0, 4.0, 7.0], "t": ["x", "y", "z"]})
    )
    assert isinstance(build_figure(session, "correlation"), Figure)
