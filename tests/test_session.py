from __future__ import annotations

import re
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


def test_imputation_logs_filled_values() -> None:
    session = DataSession(pd.DataFrame({"v": [1.0, None, 3.0, None]}))
    filled = session.handle_missing("v", strategy="median")
    assert filled == 2
    assert "zmienione wartości=2" in session.audit_log[-1]
    assert "usunięto=0" in session.audit_log[-1]


def test_mean_on_text_column_raises() -> None:
    session = DataSession(pd.DataFrame({"t": ["a", None, "b"]}))
    with pytest.raises(ValueError, match="liczbowej"):
        session.handle_missing("t", strategy="mean")
    assert session.audit_log == []


def test_clip_changes_only_out_of_range_values() -> None:
    session = DataSession(pd.DataFrame({"v": [-5, 3, None, 120], "k": ["a", "b", "c", "d"]}))
    clipped = session.apply_range_rule("v", 0, 100, action="clip")
    assert clipped == 2
    assert session.current["v"].tolist()[:2] == [0, 3]
    assert pd.isna(session.current["v"].iloc[2])
    assert session.current["v"].iloc[3] == 100
    assert "zmienione wartości=2" in session.audit_log[-1]


def test_clip_rejects_text_column() -> None:
    session = DataSession(pd.DataFrame({"v": ["1", "500", "x"]}))
    with pytest.raises(ValueError, match="liczbowej"):
        session.apply_range_rule("v", 0, 100, action="clip")
    assert session.current["v"].tolist() == ["1", "500", "x"]


def test_range_rule_rejects_non_numeric_column() -> None:
    session = DataSession(pd.DataFrame({"t": ["a", "b"]}))
    with pytest.raises(ValueError, match="liczbowych"):
        session.apply_range_rule("t", 0, 1, action="report")


def test_convert_text_to_float_with_decimal_comma() -> None:
    session = DataSession(pd.DataFrame({"v": ["1,5", "2", "abc", None]}))
    assert session.count_conversion_failures("v", "float") == 1
    assert session.audit_log == []

    failed = session.convert_type("v", "float")
    assert failed == 1
    assert session.current["v"].dtype == float
    assert session.current["v"].tolist()[:2] == [1.5, 2.0]
    assert "nieudane→brak=1" in session.audit_log[-1]


def test_convert_to_int_rejects_fractions() -> None:
    session = DataSession(pd.DataFrame({"v": [1.0, 2.5]}))
    with pytest.raises(ValueError, match="ułamkową"):
        session.convert_type("v", "int")
    assert session.current["v"].tolist() == [1.0, 2.5]


def test_convert_to_int_keeps_missing() -> None:
    session = DataSession(pd.DataFrame({"v": [1.0, None, 3.0]}))
    session.convert_type("v", "int")
    assert str(session.current["v"].dtype) == "Int64"
    assert session.current["v"].isna().sum() == 1


def test_convert_to_datetime_day_first() -> None:
    session = DataSession(pd.DataFrame({"d": ["05.01.2024", "2024-02-10", "zła data"]}))
    failed = session.convert_type("d", "datetime")
    assert failed == 1
    assert session.current["d"].iloc[0] == pd.Timestamp("2024-01-05")


def test_category_column_is_not_used_as_number() -> None:
    session = DataSession(pd.DataFrame({"v": [1, 2, 3, 100]}))
    session.convert_type("v", "category")
    with pytest.raises(ValueError, match="category"):
        session.apply_range_rule("v", 0, 10, action="report")


def test_mean_on_nullable_int_switches_to_float() -> None:
    session = DataSession(pd.DataFrame({"v": pd.array([1, None, 2], dtype="Int64")}))
    session.handle_missing("v", strategy="mean")
    assert session.current["v"].tolist() == [1.0, 1.5, 2.0]
    assert "Float64" in session.audit_log[-1]


def test_bin_column_with_edges() -> None:
    session = DataSession(pd.DataFrame({"age": [1, 10, 11, 52, -5, None]}))
    assigned = session.bin_column("age", [0, 10, 52], new_column="age_group")
    groups = session.current["age_group"]
    assert assigned == 4
    assert list(groups.cat.categories) == ["[0, 10]", "(10, 52]"]
    assert groups.tolist()[:4] == ["[0, 10]", "[0, 10]", "(10, 52]", "(10, 52]"]
    assert "poza przedziałami=1" in session.audit_log[-1]


def test_bin_column_equal_width_and_validation() -> None:
    session = DataSession(pd.DataFrame({"v": [0.0, 5.0, 10.0], "c": [1, 1, 1]}))
    assert session.bin_column("v", 2) == 3
    assert "v_group" in session.current.columns
    with pytest.raises(ValueError, match="stała"):
        session.bin_column("c", 3)
    with pytest.raises(ValueError, match="2–30"):
        session.bin_column("v", 1)


def test_reset_restores_raw(session_from_dirty: DataSession) -> None:
    original_rows = len(session_from_dirty.raw)
    session_from_dirty.drop_exact_duplicates()
    assert len(session_from_dirty.current) < original_rows
    session_from_dirty.reset()
    assert len(session_from_dirty.current) == original_rows
    assert "Przywrócono" in session_from_dirty.audit_log[-1]


def test_audit_entries_have_timestamp() -> None:
    session = DataSession(pd.DataFrame({"v": [1, 1]}))
    session.drop_exact_duplicates()
    assert re.match(r"^\[\d{2}:\d{2}:\d{2}\] ", session.audit_log[-1])


def test_mode_fills_text_column() -> None:
    session = DataSession(pd.DataFrame({"k": ["a", "b", "a", None]}))
    filled = session.handle_missing("k", strategy="mode")
    assert filled == 1
    assert session.current["k"].tolist() == ["a", "b", "a", "a"]


def test_from_csv_malformed_row_raises(tmp_path: Path) -> None:
    bad = tmp_path / "bad.csv"
    bad.write_text("a,b\n1,2\n3,4,5,6\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Wadliwy wiersz"):
        DataSession.from_csv(bad)


def test_from_csv_extra_field_in_first_row_raises(tmp_path: Path) -> None:
    """Nadmiarowe pole w pierwszym wierszu nie może po cichu obciąć danych."""
    bad = tmp_path / "bad_first.csv"
    bad.write_text("a,b\n1,2,3\n4,5\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Wadliwy wiersz"):
        DataSession.from_csv(bad)


def test_from_csv_non_utf8_raises(tmp_path: Path) -> None:
    path = tmp_path / "cp1250.csv"
    path.write_bytes("miasto;liczba\nŁódź;1\n".encode("cp1250"))
    with pytest.raises(UnicodeDecodeError):
        DataSession.from_csv(path)


def test_from_csv_utf8_with_bom(tmp_path: Path) -> None:
    path = tmp_path / "bom.csv"
    path.write_text("miasto;liczba\nŁódź;1\n", encoding="utf-8-sig")
    session = DataSession.from_csv(path)
    assert list(session.current.columns) == ["miasto", "liczba"]
    assert session.current["miasto"].iloc[0] == "Łódź"
