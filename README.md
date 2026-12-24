# 1000 Solver

Ich habe für das Würfelspiel **1000** einen Solver entwickelt, der anhand des aktuellen Spielstands berechnet, ob ich die Punkte meines Zuges sichern oder weiterwürfeln sollte.

Mein Ziel war es, nicht nur den Erwartungswert eines einzelnen Zuges zu maximieren, sondern die **Gewinnwahrscheinlichkeit des gesamten Spiels**. Dafür habe ich sämtliche möglichen Würfelergebnisse enumeriert und die Bellman-Gleichungen des Zwei-Spieler-Spiels mittels dynamischer Programmierung gelöst.

## Verwendung

Ich habe zusätzlich eine Desktop-Oberfläche mit Python/Tkinter implementiert. Sie greift direkt auf den Python-Solver zu und lässt sich mit `python gui.py` starten. Tkinter ist bei den üblichen Python-Installationen unter Windows und macOS enthalten; unter Linux kann eine separate Tkinter-Installation erforderlich sein.

Die optionale Datei [1000-Solver.html](1000-Solver.html) enthält eine eigenständige Oberfläche, die lokal im Browser funktioniert. Ich habe sie so aufgebaut, dass man lediglich die beiden Spielstände, die bisherigen Zugpunkte und die gewürfelten Augen eingibt.

Alternativ lässt sich der Solver über Python 3.10+ ohne zusätzliche Bibliotheken verwenden:

```bash
git clone https://github.com/luka31415/1000-solver.git
cd 1000-solver
python solver.py --own 400 --opp 600 --turn 50 --roll 1 5 2
```

Der Parameter `--turn` bezeichnet mit `--roll` die Zugpunkte vor dem neuen Wurf. Ohne neuen Wurf kann man den bereits gewerteten Zustand direkt eingeben:

```bash
python solver.py --own 400 --opp 600 --turn 65 --dice 1
```

### Beispiel

Bei einem Spielstand von 400:600, 65 ungesicherten Punkten und einem verbleibenden Würfel ergibt mein Modell:

| Aktion | Gewinnwahrscheinlichkeit |
|---|---:|
| Punkte sichern | 35,83 % |
| Weiterwürfeln | 32,69 % |

Das Risiko eines unmittelbaren Fehlwurfs beträgt 66,67 %. In diesem Zustand empfiehlt der Solver deshalb, die Punkte zu sichern.

## Spielregeln

Ich verwende fünf faire Würfel und folgendes Punktesystem:

| Augenzahl | Einzeln | Drilling | Vierling | Fünfling |
|---|---:|---:|---:|---:|
| 1 | 10 | 100 | 200 | 1000 |
| 2 | – | 20 | 40 | 200 |
| 3 | – | 30 | 60 | 300 |
| 4 | – | 40 | 80 | 400 |
| 5 | 5 | 50 | 100 | 500 |
| 6 | – | 60 | 120 | 600 |

Die Straßen 1–2–3–4–5 und 2–3–4–5–6 ergeben 125 bzw. 250 Punkte. Alle wertbaren Würfel eines Wurfs werden in ihrer maximalen Kombination beiseitegelegt. Ein Fehlwurf vernichtet die ungesicherten Zugpunkte.

Da die Regeln variieren können, habe ich zwei Grundprofile implementiert:

| Profil | Einstieg | Gruben | Alle Würfel gewertet |
|---|---|---|---|
| `core` (Standard) | 50 Punkte in einem Zug | 200–295 bis 300, 600–695 bis 700 | Erneuter Wurf mit fünf Würfeln verpflichtend |
| `basic` | keiner | keine | Erneuter Wurf optional |

In beiden Profilen gewinnt man ab 1000 Punkten nach erlaubtem Sichern.

Optional kann ich mit `--classic` das Überholen (−50 Punkte), den Reset bei 555 sowie die Strafe von −100 Punkten nach jedem dritten regulären Fehlzug aktivieren. Mit `--bolts 0/1/2` wird die Anzahl bereits angesammelter Fehlzüge angegeben. Fehlzüge vor dem Einstieg oder in einer Grube zählen nicht dafür. Mit `--exact` muss exakt 1000 erreicht werden; ein Überschreiten wird als Fehlzug behandelt. Mit `--opened` kann der Einstieg auch bei einem nichtpositiven Spielstand als bereits abgeschlossen markiert werden.

## Mathematischer Ansatz

Ich aggregiere die insgesamt \(6^n\) gleichwahrscheinlichen Würfelergebnisse für jede mögliche Anzahl verbleibender Würfel \(n\), nach Punktwert und Anzahl der Würfel im nächsten Wurf.

Sei \(W(a,b)\) die Gewinnwahrscheinlichkeit des aktiven Spielers beim Spielstand \((a,b)\). Beim Sichern von \(z\) Punkten geht der Zug an den Gegner über. Der Wert dieser Aktion ist somit

$$
Q_{\mathrm{Bank}} = 1-W(b,a+z),
$$

 sofern die Zielpunktzahl noch nicht erreicht ist. Bei einem Fehlwurf ist der Wert \(1-W(b,a)\). Für einen Weiterwurf berechne ich den Erwartungswert über sämtliche möglichen nachfolgenden Zustände und wähle jeweils die Aktion mit der höheren Gewinnwahrscheinlichkeit.

$$
V(s) = \max\{Q_{\mathrm{Bank}}(s),Q_{\mathrm{Roll}}(s)\}.
$$

Da jeder wertbare Wurf mindestens fünf Punkte bringt, kann ich die Zustände innerhalb eines Zuges rückwärts über die Punktzahl auflösen. Die wechselseitige Abhängigkeit der beiden Spieler löse ich mittels stückweise linearer Policy-Iteration.

Für beide Profile habe ich jeweils 40.000 Spielstand-Kombinationen berechnet. Der maximale beobachtete Bellman-Residual lag vor dem Speichern der Float32-Tabellen unter \(10^{-12}\). Die Grundprofile liefern dadurch numerisch optimale Strategien gegen einen ebenfalls optimal spielenden Gegner, ohne Monte-Carlo-Sampling.

## Reproduzierbarkeit und Tests

Die vorkalkulierten Tabellen sind im Repository enthalten, sodass der normale Solver ohne Zusatzbibliotheken läuft. Ich berechne sie mit einem Python-Skript. NumPy speichert die Zustände und Numba beschleunigt die Python-Schleifen, ohne dass ein separater Compiler oder eine andere Programmiersprache installiert werden muss:

```bash
python -m pip install -r requirements-build.txt
python build_tables.py
python build_ui.py
python -m unittest -v
```

Mit `python build_tables.py --profile core` (bzw. `basic`) kann ich auch nur eine Tabelle neu berechnen. Die optionale Offline-HTML-Oberfläche lässt sich mit `python build_ui.py` aus den aktuellen Tabellen regenerieren.

Die BIN-Dateien enthalten je eine 200 × 200 Float32-Matrix (Little Endian); Zeilen entsprechen dem Punktestand des aktiven Spielers, Spalten dem des Gegners, jeweils geteilt durch fünf.

Die mit dem Python-Generator neu berechneten Float32-Tabellen sind bytegenau identisch mit den bisherigen Tabellen.

Ich teste die Wertungsregeln, die Würfelwahrscheinlichkeiten, die Bankbedingungen, die Konsistenz der Bellman-Gleichungen sowie die optionalen Strafregeln.

## Grenzen

Die zusätzlichen Hausregeln verändern auch zukünftige Spielzustände. Für sie berechne ich den aktuellen Zug mit exakter Würfelverteilung, verwende für spätere Züge jedoch die vorberechneten Grundprofile als approximative Fortsetzungsbewertung. Negative Punktestände werden dabei auf null abgebildet. Die Gewinnwahrscheinlichkeiten unter diesen Optionen sind folglich Schätzwerte und keine global optimalen Ergebnisse.

Eine feste Fassregel bei 880 Punkten, zusätzliche Versuchs- und Absturzzähler, frei wählbare Wertungskombinationen und Mehrspielerpartien sind noch nicht implementiert.

### Regelreferenzen

- [Klassische Spielregeln](https://selosovetov.ru/2016/11/25/igra-v-1000/)
- [Weitere Variante](https://www.toybytoy.com/console/Game-dice-online-Thousand)
- [Alternative Straßenwertung](https://bublik-games.ru/guides/tysyacha/kubiki/)
