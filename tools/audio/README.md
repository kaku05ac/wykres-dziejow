# Dźwięki do wydarzeń

Generator dźwięków z `../../audio/`. Wymaga Pythona z `numpy`, `scipy` i `soundfile` oraz `ffmpeg`.

```bash
python3 make_sounds.py                    # wszystkie dźwięki
python3 make_sounds.py the-flood --report # jeden dźwięk, z poziomami warstw
```

- `source/creation.m4a` to oryginalna ścieżka dźwiękowa filmu „Stworzenie świata” (wyciągnięta bez przekodowania). Film na stronie ma ją usuniętą, bo strona odtwarza filmy bez dźwięku.
- Pozostałe czternaście dźwięków jest syntezowanych (`synth.py`, `make_sounds.py`). Mają tę samą ciemną barwę co oryginał (średnie widmo jest do niego dopasowane), prawie mono, tę samą głośność i ten sam kształt (szybkie wejście, plateau, długie wyciszenie) oraz tonację skupioną wokół G. Każdy ma własny charakter: deszcz i grzmoty (potop), tłum (wieża Babel), bicie serca (Izaak), młotki i dzwon (Reformacja) itd.
- Ziarno losowe jest stałe, więc kolejne uruchomienia dają te same dźwięki.
- Żeby zamienić któryś dźwięk na własny, wystarczy podmienić plik `audio/<id wydarzenia>.mp3` (id są w `EV_IDS` w `data.js`); nazwa i format (MP3) są jedyną umową ze stroną.
