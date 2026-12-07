# Ręczne testy GUI

Uruchomienie: `python run_gui.py`  
Kolumna „Wynik”: wpisz OK / BŁĄD po wykonaniu testu.

## A. Wczytywanie i profil

| # | Przypadek | Kroki | Oczekiwany rezultat | Wynik |
|---|-----------|-------|---------------------|-------|
| A0 | Start | `python run_gui.py` | Okno otwiera się zmaksymalizowane; próba zmniejszenia okna przywraca pełny rozmiar | |
| A1 | CSV z przecinkiem | Wczytaj `data/test/sample_comma.csv` | Wiersze 2, kolumny 3 (a, b, c) | |
| A2 | CSV ze średnikiem | Wczytaj `data/test/sample_semicolon.csv` | Wiersze 2, kolumny 3 (a, b, c) | |
| A3 | Zbiór referencyjny | Wczytaj `data/raw/california_housing_dirty.csv` | Wiersze 30, kolumny 10, pełne duplikaty 3 | |
| A4 | Błędne kodowanie | Wczytaj `data/test/encoding_cp1250.csv` | Komunikat o kodowaniu z radą „zapisz jako UTF-8”; aplikacja działa dalej | |
| A5 | Wadliwy wiersz | Wczytaj `data/test/bad_row.csv` | Komunikat „Wadliwy wiersz… line 3” + rada; poprzedni zbiór zostaje | |
| A6 | Nie-CSV / pusty | Wczytaj plik z samym nagłówkiem lub obrazek | Komunikat błędu, okno się nie zamyka | |
| A7 | Zakładka Kolumny | Po A3 sprawdź tabelę | dtype, rola, missing, missing_pct, unique dla każdej kolumny | |
| A8 | Zakładka Statystyki | Otwórz „Statystyki” | count/mean/std/min/max (liczby) oraz unique/top/freq (tekst) | |
| A9 | Podgląd danych | Otwórz „Podgląd danych” | „Pierwsze 30 z 30 wierszy”, braki jako NaN | |
| A10 | Zmiana zbioru | Po A3 wczytaj `sample_comma.csv` | Profil, listy kolumn i audit log dotyczą nowego pliku | |
| A11 | Zamknij zbiór | „Zamknij zbiór” | Pusty profil, kontrolki nieaktywne | |

## B. Czyszczenie i audit log (plik `california_housing_dirty.csv`)

| # | Przypadek | Kroki | Oczekiwany rezultat | Wynik |
|---|-----------|-------|---------------------|-------|
| B1 | Wybór kolumny z profilu | Kliknij `total_bedrooms` w „Kolumny” | Ta kolumna wybrana we wszystkich zakładkach czyszczenia | |
| B2 | Duplikaty | „Braki i duplikaty” → Usuń pełne duplikaty | Wiersze 30 → 27; audit: `usunięto=3` | |
| B3 | Braki — mediana | `total_bedrooms`, mediana | Braki 0; audit: `zmienione wartości=2`, `usunięto=0`, wartość mediany | |
| B4 | Braki — mode (tekst) | `ocean_proximity`, dominanta | Braki 0; audit: `zmienione wartości=1` | |
| B5 | Braki — drop | `households`, usuń wiersze | Wiersze −1; audit: `usunięto=1` | |
| B6 | Mean na tekście | `ocean_proximity`, średnia | Ostrzeżenie „wymaga kolumny liczbowej… Użyj mode albo drop”; dane bez zmian | |
| B7 | Zakres — raport | `longitude`, min −124.5, max −114, tylko raport | Audit: `wykryto=1 (bez zmian danych)`; liczba wierszy bez zmian | |
| B8 | Zakres — usuń | jak B7, akcja usuń wiersze | Wiersze −1; audit: `usunięto=1` | |
| B9 | Zakres — clip | `housing_median_age`, 0–40, przytnij | Wiersze bez zmian; audit: `zmienione wartości=N`; max kolumny = 40 | |
| B10 | Błędne parametry | Min = „abc” albo Min > Max | Ostrzeżenie, dane bez zmian | |
| B11 | Outliery — raport | `median_house_value`, wsp. 1.5, tylko raport | Info pokazuje granice IQR; audit `wykryto=N (bez zmian danych)` | |
| B12 | Outliery — oznacz | jak B11, oznacz | Nowa kolumna `is_outlier_median_house_value` (rola: logiczna) | |
| B13 | Zły współczynnik | Współczynnik „-1” | Ostrzeżenie „liczbą dodatnią” | |
| B14 | Reset | „Przywróć dane surowe” | Wiersze 30, duplikaty 3; audit: „Przywrócono… wcześniejsze operacje cofnięte” | |
| B15 | Pipeline (próbka) | „Automatyczne czyszczenie” | Wiersze 24 (jak `main.py data/raw/california_housing_dirty.csv`); wpisy w audit logu z godziną | |

## B2. Zbiór prowadzącej (plik `data/raw/california_housing_projekt2.csv`)

| # | Przypadek | Kroki | Oczekiwany rezultat | Wynik |
|---|-----------|-------|---------------------|-------|
| F1 | Wczytanie | Wczytaj plik | Wiersze 20 840, kolumny 9; MedInc, HouseAge, Population, MedHouseVal z rolą tekstową | |
| F2 | Podgląd | „Podgląd danych” | Widoczne wpisy typu „brak”, „?”, „error” w kolumnach liczbowych | |
| F3 | Pipeline | „Automatyczne czyszczenie” | Status z nazwą zbioru; wiersze 20 124; braki 0; kolumny `is_outlier_*` i `HouseAge_group` | |
| F4 | Audit pipeline | Przewiń audit log | Kolejno: zmiany typów (nieudane→brak=6), duplikaty (usunięto=200), zakresy, braki, outliery, przedziały | |
| F5 | Przedziały ręcznie | Reset → „Typy” → konwersja `HouseAge` na float → przedziały dla `HouseAge`, 5 | Nowa kolumna `HouseAge_group`; audit z liczbą przypisanych wartości | |
| F6 | Przedziały przed czyszczeniem | Reset → przedziały dla `MedInc` (4) bez czyszczenia | Kolumna powstaje, wpisy tekstowe zostają puste; wartości niemożliwe (do ~58) rozciągają przedziały — prawie wszystko w pierwszym. Porównaj z tym samym po pipeline | |
| F7 | Wykresy | Po F3: bar `HouseAge_group`, box `MedHouseVal` wg `HouseAge_group`, correlation | Przedziały w kolejności rosnącej, suma słupków = 20 124; heatmapa 9×9 | |
| F9 | Wykres przed/po | Surowy plik: histogram `MedInc` (oś do ~60) → pipeline → ten sam histogram | Po pipeline oś ok. 0–15, brak wartości ujemnych | |
| F10 | Korelacja surowa | Surowy plik → correlation | Heatmapa 9×9 (kolumny z tekstem też liczone); MedInc–MedHouseVal ≈ 0.56, po pipeline ≈ 0.68 | |
| F8 | Nieznany zbiór | Wczytaj `sample_comma.csv` → pipeline | Komunikat „Nie rozpoznano zbioru…”; dane bez zmian | |

## C. Typy danych (plik `data/test/types_and_constant.csv`)

| # | Przypadek | Kroki | Oczekiwany rezultat | Wynik |
|---|-----------|-------|---------------------|-------|
| C1 | Tekst → float | `wartosc` → liczba (float) | Pytanie: „2 wartości… staną się brakami”; Tak → dtype float64, 1,5 → 1.5 | |
| C2 | Anulowanie | Powtórz C1 po resecie, odpowiedz „Nie” | Dane i audit bez zmian | |
| C3 | Float → Int64 z ułamkami | Po C1: `wartosc` → liczba całkowita | Ostrzeżenie o części ułamkowej | |
| C4 | Tekst → data | `data` → data / czas | 1 wartość („zła data”) → brak; dtype datetime64 | |
| C5 | Kategoria | `kategoria` → kategoria | dtype category; rola kategoryczna | |

## D. Wykresy

| # | Przypadek | Kroki | Oczekiwany rezultat | Wynik |
|---|-----------|-------|---------------------|-------|
| D1 | Histogram | Typ „Histogram”, kolumna liczbowa → Rysuj | Wykres w panelu „3. Wykres” z tytułem i opisem osi | |
| D2 | Scatter | „Punktowy (scatter)”, X, Y liczbowe | Wykres punktowy zastępuje poprzedni w tym samym panelu | |
| D3 | Box z grupowaniem | Box, `median_house_value`, grupuj wg `ocean_proximity` | Pudełka dla każdej kategorii | |
| D4 | Bar | Bar, `ocean_proximity` | Liczebności kategorii | |
| D5 | Korelacja | correlation → Rysuj | Heatmapa Pearsona | |
| D6 | Stała kolumna | Plik `types_and_constant.csv`, histogram `stala` | Blokada: „Kolumna 'stala' jest stała” | |
| D7 | Kolumna tekstowa | Histogram — lista nie zawiera `kategoria`; bar na `kategoria` działa | Dobór kolumn zgodny z typem | |
| D8 | Zmiana danych | Przy narysowanym wykresie wykonaj dowolną operację czyszczenia | Wykres rysuje się ponownie i pokazuje dane po zmianie (np. inny zakres osi); jeśli kolumna przestała pasować — obszar wykresu jest czyszczony | |
| D9 | Nowy plik | Przy narysowanym wykresie wczytaj inny plik | Obszar wykresu pokazuje „Brak wykresu”, listy kolumn dotyczą nowego pliku | |
| D10 | Brak kategorii | Surowy `california_housing_projekt2.csv`, typ bar | Lista kolumn nieaktywna, podpowiedź „utwórz kolumnę przedziałów…”; „Rysuj” daje ostrzeżenie | |

## E. Eksport

| # | Przypadek | Kroki | Oczekiwany rezultat | Wynik |
|---|-----------|-------|---------------------|-------|
| E1 | CSV | „Zapisz dane do CSV…”, potem wczytaj zapisany plik | Ten sam rozmiar i kolumny co przed zapisem | |
| E2 | PNG / PDF / SVG | Narysuj wykres → „Zapisz wykres…” → zapis jako .png, .pdf i .svg | Pliki otwierają się w przeglądarce/czytniku | |
| E5 | Zapis bez wykresu | Bez rysowania kliknij „Zapisz wykres…” | Ostrzeżenie „Brak wykresu”, brak okna zapisu | |
| E6 | Zły format / błąd zapisu | Zapisz wykres jako `wykres.txt` albo do folderu tylko do odczytu | Komunikat z podpowiedzią (.png/.pdf/.svg, inny folder) | |
| E3 | Raport zmian | Po kilku operacjach „Zapisz raport zmian…” | Plik .txt: BEFORE, AFTER, statystyki, audit log z godzinami | |
| E4 | Anulowanie zapisu | Otwórz dowolny zapis i kliknij Anuluj | Status „anulowano…”, brak błędu | |
