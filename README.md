# Studio jakości i wizualizacji danych

Aplikacja do analizy jakości danych CSV: od wczytania pliku, przez diagnozę i czyszczenie, aż do interaktywnej wizualizacji i eksportu wyników. Użytkownik widzi, które operacje zmieniły zbiór (ślad zmian / audit log), a nie tylko końcowy „oczyszczony” plik.

**Stack:** Python 3.10+ (testowane na 3.14), pandas, Matplotlib, Seaborn, Tkinter/ttk, pytest  

**Repozytorium:** https://github.com/dramonRog/studio-jakosci-danych

## Autor

- Imię i nazwisko: Roman Buchynskyi
- Przedmiot: Programowanie V

## Opis projektu

1. Wczytanie CSV (separator przecinek lub średnik) z podglądem danych.
2. Profil danych (rozmiar, typy, braki, duplikaty, unikalność, statystyki opisowe).
3. Reguły jakości (zakres wartości, outliery metodą IQR).
4. Czyszczenie (typy danych, braki, duplikaty, zakres, outliery) z raportem liczby zmian i możliwością powrotu do danych surowych (`reset`).
5. Wykresy before/after oraz analiza korelacji.
6. GUI (okno zawsze zmaksymalizowane): wczytanie, profil, operacje czyszczenia, audit log, wykres osadzony w oknie głównym, eksport CSV/PNG/PDF/SVG i raportu zmian.

Zbiór referencyjny (od prowadzącej): `data/raw/california_housing_projekt2.csv`  
— 20 840 wierszy, 9 kolumn (MedInc, HouseAge, AveRooms, AveBedrms, Population, AveOccup, Latitude, Longitude, MedHouseVal). Zawiera wpisy tekstowe w kolumnach liczbowych („brak”, „?”, „error”, „--”…), 200 pełnych duplikatów, braki, wartości niemożliwe (ujemne, współrzędne poza Kalifornią, ekstremalne AveRooms/AveOccup) i outliery.

Dodatkowe dane:
- `data/raw/california_housing_dirty.csv` — mała próbka demonstracyjna (30 wierszy) z inną konwencją nazw kolumn
- `data/test/` — małe pliki do testów: separatory `,`/`;`, typy i kolumna stała, wadliwy wiersz, kodowanie cp1250

## Struktura

```text
studio-jakosci-danych/
├── src/
│   ├── session.py      # DataSession: profil, typy, czyszczenie, audit, reset
│   ├── pipeline.py     # profile zbiorów + domyślny pipeline (main.py i GUI)
│   ├── report.py       # raport before/after + audit log
│   ├── plots.py        # histogram/scatter/box/bar + korelacja
│   └── gui_app.py      # Tkinter GUI: profil, czyszczenie, wykres, eksport
├── tests/              # pytest
├── data/raw/           # zbiór prowadzącej + próbka demonstracyjna
├── data/test/          # małe CSV testowe
├── output/             # cleaned.csv, figures/
├── reports/            # report.txt, test_matrix.md, ...
├── main.py             # pipeline batch
├── run_gui.py          # start GUI
└── requirements.txt
```

## Funkcje zrealizowane

- `DataSession` (`raw` / `current` / `audit_log`) bez ukrytych globali; dane surowe nigdy nie są modyfikowane
- Wczytywanie CSV z autodetekcją separatora i kontrolą błędów (kodowanie, wadliwy wiersz, pusty plik)
- Profil: rozmiar, dtype, rola kolumny, missing, missing_pct, unique, duplikaty, statystyki opisowe, podgląd pierwszych 100 wierszy
- Typy danych: konwersja na float / Int64 / tekst / kategorię / datę; wartości błędne (np. „brak”, „?”) stają się brakami po potwierdzeniu
- Kolumna przedziałów: podział kolumny liczbowej na N równych przedziałów (np. `HouseAge_group`) — kategoria do wykresu słupkowego i grupowania box plot
- Czyszczenie: pełne duplikaty, 4 strategie braków (drop/mean/median/mode), reguła zakresu (report/remove/clip), outliery IQR z konfigurowalnym współczynnikiem (report/remove/mark)
- Audit log: czas, parametry, wiersze przed/po, liczba usuniętych wierszy i zmienionych wartości; eksport raportu before/after
- Wykresy: histogram, scatter, box, bar, heatmapa korelacji + `build_figure(...)`; blokada kolumn stałych, nieliczbowych i o zbyt wielu kategoriach
- Korelacja Pearsona + notatka (korelacja ≠ przyczynowość)
- GUI: okno zawsze zmaksymalizowane, trzy panele (dane → czyszczenie → wykres), wykres osadzony w panelu „3. Wykres” (`FigureCanvasTkAgg`, poprzedni canvas jest usuwany) i odświeżany automatycznie po każdej operacji czyszczenia, przycisk „Zapisz wykres…” (PNG/PDF/SVG) z obsługą błędów zapisu, eksport CSV i raportu
- Testy automatyczne (`pytest`) oraz macierz testów w `reports/`

## Strategie czyszczenia

| Operacja | Warianty | Kiedy stosować |
|----------|----------|----------------|
| Zmiana typu | float, Int64, tekst, kategoria, data | Liczby zapisane jako tekst; wartości błędne zamieniane na braki |
| Duplikaty | usunięcie pełnych duplikatów | Identyczne rekordy z błędu eksportu/łączenia |
| Braki | drop / mean / median / mode | drop — mało braków; median — dane skośne; mean — rozkład symetryczny; mode — kolumny tekstowe |
| Zakres | report / remove / clip | Najpierw report; remove dla wartości niemożliwych; clip gdy wartość jest „ucięta” na granicy |
| Outliery IQR | report / remove / mark | Domyślnie mark — wartość odstająca nie musi być błędem |
| Przedziały | N równych przedziałów lub własne granice | Gdy wykres słupkowy / grupowanie potrzebuje kategorii, a zbiór ma tylko liczby |

## Domyślny pipeline dla zbioru prowadzącej

Kolejność: typy → duplikaty → zakres → braki → outliery → przedziały. Zakres jest przed brakami, żeby mediana nie była liczona z wartości niemożliwych.

| Krok | Decyzja | Efekt (wiersze) |
|------|---------|-----------------|
| Typy | MedInc, HouseAge, Population, MedHouseVal → float; wpisy tekstowe stają się brakami (po 6 na kolumnę) | 20 840 |
| Duplikaty | usunięcie pełnych duplikatów | −200 → 20 640 |
| Zakres | report, potem remove: wartości ujemne, współrzędne poza Kalifornią, MedInc > 15.0001, HouseAge poza 1–52, AveRooms > 200, AveOccup > 1300, MedHouseVal > 5.00001 | −150 → 20 490 |
| Braki | drop: MedHouseVal (zmienna objaśniana), Latitude, Longitude; mediana: pozostałe kolumny | −366 → 20 124 |
| Outliery | IQR 1.5 dla MedInc, AveRooms, AveOccup — tylko oznaczenie `is_outlier_*` | 20 124 |
| Przedziały | `HouseAge_group`: [0, 10], (10, 20], …, (40, 52] | 20 124 |

Korelacja Pearsona MedInc–MedHouseVal: 0.565 przed → 0.685 po czyszczeniu.

Pipeline rozpoznaje zbiór po nazwach kolumn (`src/pipeline.py`, `DatasetProfile`). Znane profile: zbiór prowadzącej i próbka demonstracyjna. Dla innych plików pipeline zgłasza komunikat, a operacje wybiera się ręcznie w GUI.

## Wykresy - dobór kolumn

| Typ | Parametry | Przykład (zbiór prowadzącej) |
|-----|-----------|----------|
| histogram | `column` (numeryczna) | `MedInc` |
| scatter | `x`, `y` (numeryczne) | `MedInc` vs `MedHouseVal` |
| box | `column` (+ opcjonalnie `by`) | `MedHouseVal` wg `HouseAge_group` |
| bar | `column` (kategorie) | `HouseAge_group` |
| correlation | — (wszystkie kolumny liczbowe) | heatmapa Pearsona |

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
python main.py                                           # zbiór prowadzącej (domyślnie)
python main.py data/raw/california_housing_dirty.csv     # próbka demonstracyjna
```

Powstają:
- `output/cleaned.csv`
- `reports/report.txt` (before/after, statystyki, audit log, decyzje)
- `output/figures/{histogram,scatter,box,bar}_{before,after}.png`
- `output/figures/correlation_{before,after}.png`

Przykład eksportu wykresu do PDF i SVG (przycisk „Zapisz wykres…” w GUI): `output/figures/export_demo_histogram.pdf`, `export_demo_histogram.svg`.
- `reports/correlation_notes.txt`

### 2) GUI

```powershell
python run_gui.py
```

Typowy przepływ:
1. `Wczytaj CSV…`
2. Panel „1. Dane i profil”: zakładki Kolumny / Statystyki / Podgląd danych
3. Panel „2. Czyszczenie danych”: zakładki Typy (także kolumna przedziałów) / Braki i duplikaty / Zakres / Outliery; każda operacja trafia do „Historii zmian (audit log)”
4. `Automatyczne czyszczenie` — te same kroki co `main.py`; `Przywróć dane surowe` (górny pasek) — powrót do stanu po wczytaniu bez restartu programu
5. Panel „3. Wykres”: typ i kolumny → `Rysuj wykres`; wykres pojawia się w tym samym oknie i po każdej operacji czyszczenia rysuje się ponownie (widać efekt before/after)
6. `Zapisz dane do CSV…`, `Zapisz raport zmian…`, `Zapisz wykres…` (PNG/PDF/SVG)
7. `Zamknij zbiór` — powrót do pustego stanu

### 3) Testy automatyczne

```powershell
python -m pytest tests -q
```

Oczekiwane: **57 passed**.

- `test_session.py`, `test_report.py` — wczytywanie, profil, czyszczenie, audit log, pipeline (małe, ręcznie kontrolowane DataFrame)
- `test_plots.py` — typy wykresów i blokada niepoprawnych kolumn
- `test_export.py` — ponowny odczyt cleaned CSV, poprawny format PNG/PDF/SVG
- `test_gui_smoke.py` — automatyczny test GUI (wczytanie, błędny plik, czyszczenie + reset, wykres w oknie głównym i jego odświeżanie, zapis wykresu); okna dialogowe są podmieniane, a bez środowiska graficznego testy są pomijane (`skipped`)

## Dokumentacja testów / oddania

| Plik | Zawartość |
|------|-----------|
| `reports/test_matrix.md` | Macierz testów z instrukcji + dowody |
| `reports/gui_manual_tests.md` | Checklist GUI |
| `reports/report.txt` | Raport before/after + audit |
| `reports/correlation_notes.txt` | Interpretacja korelacji |

## Znane ograniczenia

- Domyślny pipeline działa tylko dla rozpoznanych zbiorów (zbiór prowadzącej, próbka demonstracyjna); dla innych plików operacje wybiera się ręcznie w GUI.
- Bar i grupowanie box plot wymagają kolumny z maks. 30 wartościami; w surowym zbiorze prowadzącej takiej nie ma — trzeba utworzyć kolumnę przedziałów (lub uruchomić pipeline).
- Podgląd danych pokazuje pierwsze 100 wierszy (pełne dane — eksport CSV).
- Usuwane są tylko pełne duplikaty; rekordy różniące się choćby jedną wartością zostają.

## Decyzje analityczne (skrót)

- Braki: drop dla zmiennej objaśnianej i współrzędnych, mediana dla pozostałych kolumn (rozkłady skośne).
- Zakres: najpierw `report`, potem decyzja (`remove`) — tylko wartości fizycznie niemożliwe.
- Outliery IQR: oznaczenie flagą zamiast ślepego usuwania (3–7% rekordów, w większości prawdziwe dane).
- Korelacja opisuje związek liniowy, **nie przyczynowość**.

## Historia pracy

Historia zmian jest w repozytorium Git (`git log --oneline`), w konwencji `feat/fix/refactor/test/docs/chore`:

- 15.11 — struktura projektu, `DataSession`, operacje czyszczenia, pipeline i `cleaned.csv` (Lab. 6)
- 22.11 — wykresy histogram/scatter/box/bar, korelacja before/after (Lab. 7)
- 29.11 — szkielet GUI, odporne wczytywanie, profil, wybór parametrów (Lab. 8)
- 07.12 — osadzenie wykresu, eksport, testy pytest, przebudowa na zbiór prowadzącej (Lab. 9)
- 13.12 — poprawki po przeglądzie: wadliwy wiersz niezależnie od wersji pandas, wykres osadzony w oknie głównym z przyciskiem zapisu, prostszy interfejs (okno zmaksymalizowane), test GUI

## Biblioteki

- Biblioteki: pandas, NumPy, Matplotlib, Seaborn, Tkinter/ttk (biblioteka standardowa), pytest — wersje w `requirements.txt`

## Źródła

1. Instrukcja projektowa Programowanie V - *Studio jakości i wizualizacji danych*
2. pandas - https://pandas.pydata.org/docs/
3. Matplotlib (Embed in Tk) - https://matplotlib.org/stable/gallery/user_interfaces/embedding_in_tk_sgskip.html
4. Seaborn - https://seaborn.pydata.org/tutorial.html
5. Repozytorium projektu - https://github.com/dramonRog/studio-jakosci-danych
