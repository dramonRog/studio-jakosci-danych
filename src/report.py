"""Raport zmian before/after z audit logiem (wspólny dla main.py i GUI)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from src.session import DataSession


def _section(title: str, session: DataSession) -> list[str]:
    summary = session.summary()
    profile = session.profile()
    return [
        f"=== {title} ===",
        f"Wiersze={summary['rows']}, kolumny={summary['columns']}, "
        f"duplikaty={summary['duplicate_rows']}, "
        f"braki łącznie={int(profile['missing'].sum())}",
        profile.to_string(),
        "",
    ]


def build_change_report(
    session: DataSession,
    source: Path | None = None,
    decisions: list[str] | None = None,
) -> str:
    before = DataSession(session.raw)
    lines = [
        "Raport before/after — czyszczenie danych",
        f"Wygenerowano: {datetime.now():%Y-%m-%d %H:%M:%S}",
        f"Wejście: {source if source is not None else '(brak ścieżki)'}",
        "",
        *_section("BEFORE (dane surowe)", before),
        *_section("AFTER (dane bieżące)", session),
        "=== STATYSTYKI OPISOWE (AFTER) ===",
        session.statistics().to_string(),
        "",
        "=== AUDIT LOG ===",
        *([f"- {line}" for line in session.audit_log] or ["(brak operacji)"]),
    ]
    if decisions:
        lines += ["", "=== DECYZJE ===", *[f"- {item}" for item in decisions]]
    return "\n".join(lines) + "\n"


def write_change_report(
    path: Path,
    session: DataSession,
    source: Path | None = None,
    decisions: list[str] | None = None,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(build_change_report(session, source, decisions), encoding="utf-8")
