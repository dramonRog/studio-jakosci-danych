# Macierz testów (oddanie)

Data weryfikacji: 2026-12-08  
Automatyczne testy: `python -m pytest tests -q` → **57 passed**

## Dane testowe

| Plik | Zawartość | Oczekiwany wynik |
|------|-----------|------------------|
| `data/raw/california_housing_projekt2.csv` (zbiór prowadzącej) | 20 840 wierszy: tekst w kolumnach liczbowych, 200 duplikatów, braki, wartości niemożliwe, outliery | Po domyślnym pipeline 20 124 wiersze, 0 braków, 3 kolumny flag outlierów, kolumna `HouseAge_group` |
| `data/raw/california_housing_dirty.csv` | 30 wierszy: 3 duplikaty, braki liczbowe i tekstowe, wartości poza zakresem, outliery cen | Po domyślnym pipeline 24 wiersze, 0 braków, kolumna flag outlierów |
| `data/test/sample_comma.csv`, `sample_semicolon.csv` | Te same dane z separatorem `,` i `;` | 2 wiersze × 3 kolumny w obu przypadkach |
| `data/test/types_and_constant.csv` | Stała kolumna, liczby z przecinkiem i wpisami „brak”/„?”, daty, kategorie | Konwersja na float: 2 wartości → braki; histogram kolumny stałej zablokowany |
| `data/test/bad_row.csv` | Wiersz z nadmiarowymi polami | Kontrolowany błąd „Wadliwy wiersz” |
| `data/test/encoding_cp1250.csv` | Polskie znaki w kodowaniu cp1250 | Kontrolowany błąd kodowania z radą zapisu w UTF-8 |

## Macierz minimalna (z instrukcji projektowej)

| Przypadek | Oczekiwany rezultat | Dowód | Wynik |
|-----------|---------------------|-------|-------|
| CSV z przecinkiem i średnikiem | Dane wczytują się do poprawnej liczby kolumn | `data/test/sample_comma.csv`, `sample_semicolon.csv`; `tests/test_session.py` | OK |
| Braki liczbowe i tekstowe | Wybrana strategia działa, raport podaje liczbę zmian | `convert_type` (tekst → brak), `handle_missing` (median/mode/drop); `reports/report.txt` (AUDIT LOG); pytest | OK |
| Duplikaty | Usuwane są tylko pełne duplikaty | `report.txt`: `usunięto=200`; pytest `test_drop_exact_duplicates` | OK |
| Wartość poza zakresem | Reguła wykrywa rekord i nie zmienia danych bez decyzji | `action=report` (`wykryto=N, bez zmian danych`) potem `remove`; audit w `report.txt`; pytest | OK |
| Stała / nienumeryczna kolumna | Niepoprawny wykres blokowany z komunikatem | GUI walidacja + `tests/test_plots.py` (`ValueError`) | OK |
| Eksport | CSV można ponownie wczytać; PNG/PDF/SVG otworzyć | `output/cleaned.csv`; `tests/test_export.py` (round-trip CSV, nagłówki PNG/PDF/SVG); `tests/test_gui_smoke.py`; `output/figures/*.png`, `export_demo_histogram.pdf/.svg` | OK |

## Artefakty wynikowe

| Plik | Opis |
|------|------|
| `output/cleaned.csv` | Dane po pipeline czyszczenia (`python main.py`) |
| `reports/report.txt` | Raport before/after + audit log |
| `reports/correlation_notes.txt` | Interpretacja korelacji (bez przyczynowości) |
| `output/figures/{histogram,scatter,box,bar}_{before,after}.png` | Zestaw wykresów porównawczych (zbiór prowadzącej) |
| `output/figures/correlation_*.png` | Heatmapy korelacji |
| `output/figures/export_demo_histogram.pdf` | Przykład eksportu PDF (histogram MedInc po czyszczeniu) |
| `output/figures/export_demo_histogram.svg` | Przykład eksportu SVG (ten sam wykres) |
| `reports/gui_manual_tests.md` | Checklist testów GUI |

## Testy automatyczne (pytest)

Uruchomienie:

```powershell
python -m pytest tests -q
```

Zakres:
- wczytywanie `,` / `;`, UTF-8 z BOM, błąd kodowania, wadliwy wiersz, pusty plik
- profil, duplikaty, braki (drop/mean/median/mode, także na tekście), zakres (report/remove/clip), outliery IQR, reset
- poprawność audit logu (czas, wiersze przed/po, zmienione wartości)
- konwersja typów (float z przecinkiem, Int64, data, kategoria), kolumna przedziałów
- raport before/after, rozpoznanie profilu zbioru i domyślny pipeline (zbiór prowadzącej i próbka)
- budowa 5 typów wykresów + blokada kolumn stałych, nieliczbowych i o zbyt wielu kategoriach
- round-trip cleaned CSV oraz zapis PNG/PDF/SVG ze sprawdzeniem formatu pliku
- wadliwy wiersz (także nadmiarowe pole w pierwszym wierszu) — kontrolowany błąd niezależnie od wersji pandas
- test dymny GUI (`tests/test_gui_smoke.py`): start bez danych, wczytanie, błędny plik nie zamyka aplikacji, czyszczenie + reset, wykres osadzony w oknie głównym, ponowne rysowanie po czyszczeniu, czyszczenie wykresu po zmianie pliku, zapis wykresu, ostrzeżenie przy zapisie bez wykresu

## GUI (skrót)

Pełna lista: `reports/gui_manual_tests.md`.  
Kluczowe scenariusze oddania: wczytanie CSV, profil, rysowanie wykresu w oknie, eksport CSV/PNG/PDF/SVG, błędny plik nie zamyka aplikacji. Część z nich sprawdza automatycznie `tests/test_gui_smoke.py`.
