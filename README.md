# Wykres dziejów świata

Interaktywna kołowa chronologia biblijna: od stworzenia świata do 2026 n.e., z datowaniem według katolickich wydań Biblii, filmami do każdej epoki i wersją polską oraz angielską.

Strona jest w pełni statyczna (HTML, CSS, JavaScript, filmy i obrazy) i działa na GitHub Pages bez żadnego serwera.

- `index.html` – strona
- `styles.css` – wygląd
- `data.js` – dane (wydarzenia, postacie, narody, Kościół)
- `i18n.js` – teksty po polsku i angielsku
- `app.js` – działanie wykresu, osi czasu, filmów i czatu
- `images/events/` – filmy (MP4 i WebM) i obrazy do wydarzeń
- `audio/` – dźwięk opowieści (MP3): zaczyna się razem z „Odtwórz”, płynie bez przerwy, gdy opowieść idzie, i kończy się razem z pierścieniem (przy pauzie, kliknięciu albo na końcu osi czasu cichnie tak, żeby zniknąć dokładnie w chwili zatrzymania). Przycisk głośnika obok obrazu wycisza i włącza go (domyślnie włączony). Cichy podkład gra cały czas, a pętla każdego wydarzenia płynnie wchodzi nad nim, gdy opowieść dochodzi do wydarzenia. Początek dźwięku „Stworzenia świata” to oryginalna ścieżka z filmu, reszta jest syntezowana tak, żeby do niej pasowała (`loops.json` – okna pętli)
- `fonts/` – czcionka Geist Pixel Line (licencja SIL OFL) w powitaniu czatu
- `tools/` – narzędzia pomocnicze: `bump.py` (numery wersji plików), `build_artifact.py` (wersja w jednym pliku dla claude.ai), `audio/` (generator dźwięku)

Czat „Zapytaj o historię” odpowiada tylko po otwarciu strony w claude.ai; poza nim pokazuje się wyłączony, z informacją.
