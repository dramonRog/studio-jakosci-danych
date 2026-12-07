from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.session import DataSession

ROOT = Path(__file__).resolve().parents[1]
DATA_TEST = ROOT / "data" / "test"


@pytest.fixture
def dirty_frame() -> pd.DataFrame:
    """Mały kontrolowany zbiór z brakami, duplikatem i wartością poza zakresem."""
    return pd.DataFrame(
        {
            "x": [1.0, 1.0, 2.0, 50.0, None],
            "y": [10.0, 10.0, None, 20.0, 30.0],
            "group": ["A", "A", "B", "B", "A"],
        }
    )


@pytest.fixture
def session_from_dirty(dirty_frame: pd.DataFrame) -> DataSession:
    return DataSession(dirty_frame)


@pytest.fixture
def comma_csv() -> Path:
    return DATA_TEST / "sample_comma.csv"


@pytest.fixture
def semicolon_csv() -> Path:
    return DATA_TEST / "sample_semicolon.csv"
