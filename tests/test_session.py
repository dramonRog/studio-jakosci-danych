from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.session import DataSession


def test_from_csv_comma(comma_csv: Path) -> None:
    session = DataSession.from_csv(comma_csv)
    assert session.current.shape == (2, 3)
    assert list(session.current.columns) == ["a", "b", "c"]


def test_from_csv_semicolon(semicolon_csv: Path) -> None:
    session = DataSession.from_csv(semicolon_csv)
    assert session.current.shape == (2, 3)
    assert list(session.current.columns) == ["a", "b", "c"]


def test_from_csv_empty_raises(tmp_path: Path) -> None:
    empty = tmp_path / "empty.csv"
    empty.write_text("a,b\n", encoding="utf-8")
    # tylko nagłówek → 0 wierszy
    with pytest.raises(ValueError, match="nie zawiera rekordów"):
        DataSession.from_csv(empty)


def test_profile_and_summary(session_from_dirty: DataSession) -> None:
    profile = session_from_dirty.profile()
    summary = session_from_dirty.summary()
    assert "missing" in profile.columns
    assert summary["rows"] == 5
    assert summary["duplicate_rows"] == 1


def test_drop_exact_duplicates(session_from_dirty: DataSession) -> None:
    removed = session_from_dirty.drop_exact_duplicates()
    assert removed == 1
    assert len(session_from_dirty.current) == 4
    assert session_from_dirty.audit_log
    assert "duplikat" in session_from_dirty.audit_log[0].lower()


def test_handle_missing_drop_and_median(session_from_dirty: DataSession) -> None:
    session_from_dirty.drop_exact_duplicates()
    before_missing = int(session_from_dirty.current["y"].isna().sum())
    assert before_missing >= 1

    session_from_dirty.handle_missing("y", strategy="median")
    assert int(session_from_dirty.current["y"].isna().sum()) == 0

    # druga strategia: drop na x
    missing_x = int(session_from_dirty.current["x"].isna().sum())
    assert missing_x >= 1
    rows_before = len(session_from_dirty.current)
    session_from_dirty.handle_missing("x", strategy="drop")
    assert len(session_from_dirty.current) == rows_before - missing_x


def test_range_rule_report_then_remove(session_from_dirty: DataSession) -> None:
    session_from_dirty.drop_exact_duplicates()
    detected = session_from_dirty.apply_range_rule(
        "x", min_value=0.0, max_value=10.0, action="report"
    )
    assert detected >= 1
    # report nie zmienia danych
    assert any("bez zmian" in line for line in session_from_dirty.audit_log)

    removed = session_from_dirty.apply_range_rule(
        "x", min_value=0.0, max_value=10.0, action="remove"
    )
    assert removed >= 1
    assert session_from_dirty.current["x"].max() <= 10.0


def test_outliers_iqr_mark(session_from_dirty: DataSession) -> None:
    # prostszy zbiór z wyraźnym outlierem
    frame = pd.DataFrame({"v": [1.0, 2.0, 2.0, 3.0, 100.0]})
    session = DataSession(frame)
    count = session.handle_outliers("v", factor=1.5, action="mark")
    assert count >= 1
    assert "is_outlier_v" in session.current.columns
    assert bool(session.current.loc[session.current["v"] == 100.0, "is_outlier_v"].iloc[0])


def test_reset_restores_raw(session_from_dirty: DataSession) -> None:
    original_rows = len(session_from_dirty.raw)
    session_from_dirty.drop_exact_duplicates()
    assert len(session_from_dirty.current) < original_rows
    session_from_dirty.reset()
    assert len(session_from_dirty.current) == original_rows
    assert session_from_dirty.audit_log[-1].startswith("Przywrócono")
