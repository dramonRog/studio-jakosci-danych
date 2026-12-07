# Studio jakości i wizualizacji danych

Aplikacja do analizy jakości danych CSV: od wczytania pliku, przez diagnozę i czyszczenie, aż do interaktywnej wizualizacji i eksportu wyników. Użytkownik widzi, które operacje zmieniły zbiór (ślad zmian / audit log), a nie tylko końcowy „oczyszczony” plik.

**Stack:** Python 3, pandas, Matplotlib, Seaborn, Tkinter/ttk, pytest  

**Repozytorium:** https://github.com/dramonRog/studio-jakosci-danych

## Autor

- Imię i nazwisko: Roman Buchynskyi
- Przedmiot: Programowanie V

## Opis projektu

1. Wczytanie CSV (separator przecinek lub średnik).
2. Profil danych (rozmiar, typy, braki, duplikaty, unikalność, statystyki).
3. Reguły jakości (zakres wartości, outliery metodą IQR).
4. Czyszczenie z raportem liczby zmian i możliwością powrotu do danych surowych (`reset`).
5. Wykresy before/after oraz analiza korelacji.
6. GUI: wczytanie, profil, wybór parametrów, podgląd wykresu, eksport CSV/PNG/PDF.

Zbiór referencyjny: celowo „brudna” próbka w stylu California Housing  
(`data/raw/california_housing_dirty.csv`) - braki, duplikaty, wartości poza zakresem, outliery.

Dodatkowe pliki testowe separatorów:
- `data/test/sample_comma.csv`
- `data/test/sample_semicolon.csv`

## Struktura

```text
studio-jakosci-danych/
├── src/
│   ├── session.py      # DataSession: profil, czyszczenie, audit, reset
│   ├── plots.py        # histogram/scatter/box/bar + korelacja
│   └── gui_app.py      # Tkinter GUI + canvas + eksport
├── tests/              # pytest
├── data/raw/           # zbiór brudny
├── data/test/          # małe CSV testowe
├── output/             # cleaned.csv, figures/
├── reports/            # report.txt, test_matrix.md, ...
├── main.py             # pipeline batch
├── run_gui.py          # start GUI
└── requirements.txt
```

## Funkcje zrealizowane

- `DataSession` (`raw` / `current` / `audit_log`) bez ukrytych globali
- Wczytywanie CSV z autodetekcją separatora i kontrolą błędów
- Profil: dtype, missing, missing_pct, unique + summary
- Czyszczenie: duplikaty, ≥2 strategie braków, zakres, outliery IQR (oznaczanie)
- Wykresy: histogram, scatter, box, bar + `build_figure(...)`
- Korelacja Pearsona + notatka (korelacja ≠ przyczynowość)
- GUI: profil Treeview, walidacja kolumn, `FigureCanvasTkAgg`, eksport CSV/PNG/PDF
- Testy automatyczne (`pytest`) oraz macierz testów w `reports/`

## Wykresy - dobór kolumn

| Typ | Parametry | Przykład |
|-----|-----------|----------|
| histogram | `column` (numeryczna) | `median_income` |
| scatter | `x`, `y` (numeryczne) | `median_income` vs `median_house_value` |
| box | `column` (+ opcjonalnie `by`) | `median_house_value` wg `ocean_proximity` |
| bar | `column` (kategorie) | `ocean_proximity` |

Niepoprawny dobór kolumn kończy się komunikatem walidacji (GUI / `ValueError` w module plots).

## Instalacja (Windows)

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

## Uruchomienie

### 1) Pipeline batch (czyszczenie + wykresy do plików)

```powershell
python main.py
```

Powstają m.in.:
- `output/cleaned.csv`
- `reports/report.txt`
- `output/figures/*_before.png`, `*_after.png`
- `output/figures/correlation_*.png`
- `reports/correlation_notes.txt`

### 2) GUI

```powershell
python run_gui.py
```

Typowy przepływ:
1. `Wczytaj CSV`
2. Sprawdź profil
3. Wybierz typ wykresu i kolumny → `Rysuj wykres`
4. `Zapisz cleaned CSV` / `Eksportuj wykres (PNG|PDF)`
5. Opcjonalnie wczytaj inny plik - kontrolki odświeżą się
6. `Wyczyść sesję` - powrót do pustego stanu

### 3) Testy automatyczne

```powershell
python -m pytest tests -q
```

Oczekiwane: **16 passed**.

## Dokumentacja testów / oddania

| Plik | Zawartość |
|------|-----------|
| `reports/test_matrix.md` | Macierz testów z instrukcji + dowody |
| `reports/gui_manual_tests.md` | Checklist GUI |
| `reports/report.txt` | Raport before/after + audit |
| `reports/correlation_notes.txt` | Interpretacja korelacji |

## Znane ograniczenia

- Operacje czyszczenia w pełnym pipeline są dostępne przez `main.py`; GUI skupia się na wczytaniu, profilu, wykresie i eksporcie bieżącego `session.current`.
- Eksport wykresu z GUI: PNG oraz PDF (SVG nie jest wymagane, skoro PDF spełnia warunek „PNG + PDF/SVG”).
- Zbiór referencyjny w repo jest próbką demonstracyjną (nie oryginałem od prowadzącej) — logika działa też dla innych poprawnych CSV.

## Decyzje analityczne (skrót)

- Braki: median/mode (zachowanie wierszy) oraz drop - dwie strategie.
- Zakres: najpierw `report`, potem decyzja (`remove`).
- Outliery `median_house_value`: oznaczenie flagą zamiast ślepego usuwania.
- Korelacja opisuje związek liniowy, **nie przyczynowość**.

## Źródła

1. Instrukcja projektowa Programowanie V - *Studio jakości i wizualizacji danych*
2. pandas - https://pandas.pydata.org/docs/
3. Matplotlib (Embed in Tk) - https://matplotlib.org/stable/gallery/user_interfaces/embedding_in_tk_sgskip.html
4. Seaborn - https://seaborn.pydata.org/tutorial.html
5. Repozytorium projektu - https://github.com/dramonRog/studio-jakosci-danych
