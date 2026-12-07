import argparse
from pathlib import Path

from src.pipeline import (
    DatasetProfile,
    apply_default_cleaning,
    prepare_raw_for_charts,
)
from src.plots import (
    export_correlation_chart,
    export_standard_charts,
    write_correlation_notes,
)
from src.report import write_change_report
from src.session import DataSession

DEFAULT_INPUT = Path("data/raw/california_housing_projekt2.csv")


def run_cleaning_report(
    session: DataSession,
    profile: DatasetProfile,
    input_path: Path,
    cleaned_path: Path,
    report_path: Path,
) -> None:
    cleaned_path.parent.mkdir(parents=True, exist_ok=True)
    session.current.to_csv(cleaned_path, index=False)
    write_change_report(
        report_path,
        session,
        input_path,
        [f"Profil zbioru: {profile.name}", *profile.decisions],
    )

    print(f"Zapisano: {cleaned_path}")
    print(f"Zapisano: {report_path}")
    print(f"Wiersze: {len(session.raw)} → {len(session.current)}")


def run_visualization(
    before_session: DataSession,
    after_session: DataSession,
    profile: DatasetProfile,
    figures_dir: Path,
    notes_path: Path,
) -> None:
    figures_dir.mkdir(parents=True, exist_ok=True)

    for stage, session in (("before", before_session), ("after", after_session)):
        for path in export_standard_charts(session, figures_dir, stage, profile.charts):
            print(f"Zapisano: {path}")
        print(f"Zapisano: {export_correlation_chart(session, figures_dir, stage)}")

    write_correlation_notes(
        notes_path, before_session, after_session, profile.correlation_pair
    )
    print(f"Zapisano: {notes_path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Czyszczenie zbioru CSV: cleaned.csv, raport zmian i wykresy before/after."
    )
    parser.add_argument(
        "input",
        nargs="?",
        type=Path,
        default=DEFAULT_INPUT,
        help=f"plik CSV (domyślnie {DEFAULT_INPUT})",
    )
    return parser.parse_args()


def main() -> None:
    input_path = parse_args().input
    session = DataSession.from_csv(input_path)
    profile = apply_default_cleaning(session)
    print(f"Rozpoznany zbiór: {profile.name}")

    # Sesja „before”: dane surowe tylko sparsowane do liczb (bez czyszczenia)
    before_session = DataSession(session.raw.copy(deep=True))
    prepare_raw_for_charts(before_session, profile)

    run_cleaning_report(
        session=session,
        profile=profile,
        input_path=input_path,
        cleaned_path=Path("output/cleaned.csv"),
        report_path=Path("reports/report.txt"),
    )
    run_visualization(
        before_session=before_session,
        after_session=session,
        profile=profile,
        figures_dir=Path("output/figures"),
        notes_path=Path("reports/correlation_notes.txt"),
    )


if __name__ == "__main__":
    main()
