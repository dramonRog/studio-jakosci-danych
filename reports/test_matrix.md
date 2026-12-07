# Macierz testów (oddanie)

Data weryfikacji: 2026-12-07  
Automatyczne testy: `python -m pytest tests -q` → **16 passed**

## Macierz minimalna (z instrukcji projektowej)

| Przypadek | Oczekiwany rezultat | Dowód | Wynik |
|-----------|---------------------|-------|-------|
| CSV z przecinkiem i średnikiem | Dane wczytują się do poprawnej liczby kolumn | `data/test/sample_comma.csv`, `sample_semicolon.csv`; `tests/test_session.py` | OK |
| Braki liczbowe i tekstowe | Wybrana strategia działa, raport podaje liczbę zmian | `handle_missing` (median/mode/drop); `reports/report.txt` (AUDIT LOG); pytest | OK |
| Duplikaty | Usuwane są tylko pełne duplikaty | pipeline + pytest `test_drop_exact_duplicates` | OK |
| Wartość poza zakresem | Reguła wykrywa rekord i nie zmienia danych bez decyzji | `action=report` potem `remove`; audit w `report.txt`; pytest | OK |
| Stała / nienumeryczna kolumna | Niepoprawny wykres blokowany z komunikatem | GUI walidacja + `tests/test_plots.py` (`ValueError`) | OK |
| Eksport | CSV można ponownie wczytać; PNG/PDF otworzyć | `output/cleaned.csv`; `tests/test_export.py`; `output/figures/*export_demo.png/.pdf` | OK |

## Artefakty wynikowe

| Plik | Opis |
|------|------|
| `output/cleaned.csv` | Dane po pipeline czyszczenia (`python main.py`) |
| `reports/report.txt` | Raport before/after + audit log |
| `reports/correlation_notes.txt` | Interpretacja korelacji (bez przyczynowości) |
| `output/figures/*_before.png`, `*_after.png` | Zestaw wykresów porównawczych |
| `output/figures/correlation_*.png` | Heatmapy korelacji |
| `output/figures/hist_median_income_export_demo.png` | Przykład eksportu PNG |
| `output/figures/hist_median_income_export_demo.pdf` | Przykład eksportu PDF |
| `reports/gui_manual_tests.md` | Checklist testów GUI |

## Testy automatyczne (pytest)

Uruchomienie:

```powershell
python -m pytest tests -q
```

Zakres:
- wczytywanie `,` / `;`
- profil, duplikaty, braki, zakres, outliery IQR, reset
- budowa 4 typów wykresów + walidacja złych kolumn
- round-trip cleaned CSV oraz zapis PNG/PDF

## GUI (skrót)

Pełna lista: `reports/gui_manual_tests.md`.  
Kluczowe scenariusze oddania: wczytanie CSV, profil, rysowanie wykresu w oknie, eksport CSV/PNG/PDF, błędny plik nie zamyka aplikacji.
