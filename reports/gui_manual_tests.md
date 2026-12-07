# Ręczne testy GUI (Lab 8)

Uruchomienie: `python run_gui.py`

| # | Przypadek | Kroki | Oczekiwany rezultat | Wynik |
|---|-----------|-------|---------------------|-------|
| 1 | Poprawny CSV (`,` ) | Wczytaj `data/test/sample_comma.csv` | Profil 2×3, bez błędu | OK |
| 2 | Poprawny CSV (`;`) | Wczytaj `data/test/sample_semicolon.csv` | Profil 2×3, bez błędu | OK |
| 3 | Zbiór referencyjny | Wczytaj `data/raw/california_housing_dirty.csv` | Wiersze=30, duplikaty=3, profil kolumn | OK |
| 4 | Błędny / pusty plik | Wskaż nie-CSV lub pusty plik | `messagebox` z błędem, okno **nie** zamyka się | OK |
| 5 | Profil w Treeview | Po wczytaniu sprawdź lewy panel | Widoczne: column, dtype, missing, missing_pct, unique | OK |
| 6 | Histogram — kolumny | Typ = histogram | Aktywna tylko „Kolumna” (numeryczne) | OK |
| 7 | Scatter — kolumny | Typ = scatter | Aktywne X i Y (numeryczne) | OK |
| 8 | Box — kolumny | Typ = box | Kolumna numeryczna + opcjonalne By | OK |
| 9 | Bar — kolumny | Typ = bar | Kolumna kategoryczna (np. ocean_proximity) | OK |
| 10 | Walidacja OK | Wybierz poprawne parametry → Sprawdź | `showinfo` z potwierdzeniem | OK |
| 11 | Zmiana zbioru A→B | Dirty housing → sample_comma | Profil i listy kolumn = a,b,c; stare wybory zresetowane | OK |
| 12 | Wyczyść sesję | Kliknij „Wyczyść sesję” | Brak pliku, pusty profil, kontrolki disabled | OK |
| 13 | Brak ukrytych globali | Przegląd `src/gui_app.py` | Stan w `AppState` / `DataQualityApp`, bez globalnych DataFrame | OK |
