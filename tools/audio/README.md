# Dźwięk bez przerwy

Generator plików z `../../audio/`. Wymaga Pythona z `numpy`, `scipy` i `soundfile` oraz `ffmpeg`.

```bash
python3 make_loops.py                      # wszystko (cztery pliki naraz)
python3 make_loops.py the-flood --report   # jeden plik, z poziomami warstw
python3 make_loops.py drone
```

Dźwięk jest jedną opowieścią opowiedzianą jednym tchem, więc nigdy się nie zatrzymuje i nie zaczyna od nowa przy każdym wydarzeniu:

- `drone.mp3` to cichy, ciepły podkład na G (głównie G2 i G3, z lekkim akordem kwinty), który gra bez przerwy, dopóki dźwięk jest włączony.
- `<id wydarzenia>.mp3` (id są w `EV_IDS` w `data.js`) to pętla wydarzenia z jego własnym charakterem: deszcz i grzmoty (potop), tłum (wieża Babel), bicie serca (Izaak), młotki i dzwon (Reformacja) itd. Gdy opowieść dochodzi do wydarzenia, jego warstwa płynnie wchodzi nad podkładem, a poprzednia płynnie schodzi (`sound` w `app.js`).
- `loops.json` mówi, gdzie w każdym pliku zaczyna się okno pętli i ile trwa (w sekundach). Przeglądarka odtwarza tylko to okno, w kółko.

Jak to się trzyma w jednym kawałku:

- Każda pętla jest **dokładnie okresowa** (20 s, podkład 24 s). W `synth.py` częstotliwości składowych, drgania i falowanie głośności mają całkowitą liczbę cykli na okres, szum jest robiony raz i powielany, krzywe sterujące są cykliczne, a krótkie zdarzenia (dzwony, bębny) wracają w każdym okresie. Dlatego okno równe jednemu okresowi łączy się z samym sobą bez szwu, niezależnie od ciszy, którą koder MP3 dokłada na początku i końcu.
- Plik to 0,5 s wstępu (koniec okresu), okres i 0,25 s zapasu. Wyjątek: plik „Stworzenia” zaczyna się oryginalną ścieżką dźwiękową filmu (`source/creation.m4a`, bez zmian, tylko ostatnie 0,15 s cichnie), pod którą narasta pętla.
- Barwa: średnie widmo podkładu i warstwy razem jest dopasowane do oryginalnej ścieżki (ciemna, prawie cała energia poniżej 1 kHz), pliki są mono, a głośność całości ≈ −29 dBFS (jak oryginał). Wewnątrz pętli głośność jest łagodnie wyrównywana (`level` w `synth.py`), żeby nic nie narastało i nie opadało zbyt mocno.
- Ziarno losowe jest stałe, więc kolejne uruchomienia dają te same dźwięki.
- Żeby zamienić któryś dźwięk na własny, wystarczy podmienić plik `audio/<id>.mp3` i wpis w `loops.json` (okno pętli = dokładnie jeden okres materiału powtarzalnego).
