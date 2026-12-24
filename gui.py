"""Optional desktop interface implemented with Python/Tkinter."""
import tkinter as tk
from tkinter import ttk

from solver import Rules, analyze, score_roll


def evaluate(own, opponent, turn, dice_text, remaining, rules):
    """Use the shared solver for either a new roll or an already scored state."""
    own, opponent, turn, remaining = map(int, (own, opponent, turn, remaining))
    details = []
    if dice_text.strip():
        dice = [int(face) for face in dice_text.replace(",", " ").split()]
        points, kept, remaining = score_roll(dice)
        if points == 0:
            return "Fehlwurf – Zugpunkte verloren."
        turn += points
        details.append(f"Wertung: +{points} Punkte | Behalten: {kept}")
    result = analyze(own, opponent, turn, remaining, rules)
    if result["action"] == "BUST":
        return "Über 1000 – Zug verloren."
    details.extend([
        f"Zugpunkte: {turn} | Würfel übrig: {remaining}",
        "",
        "Empfehlung: " + ("SICHERN" if result["action"] == "BANK" else "WEITERWÜRFELN"),
        "Sichern: " + ("nicht erlaubt" if result["bank"] is None else f'{result["bank"]:.2%} Gewinnchance'),
        f'Weiterwürfeln: {result["roll"]:.2%} Gewinnchance',
        f'Fehlwurfrisiko: {result["bust"]:.2%}',
        "",
        "Numerisch optimales Duell-Modell" if result["exact_model"]
        else "Gewinnwahrscheinlichkeit mit approximativer Fortsetzungsbewertung",
    ])
    return "\n".join(details)


def main():
    root = tk.Tk()
    root.title("1000 Solver")
    root.minsize(480, 530)
    frame = ttk.Frame(root, padding=18)
    frame.grid(sticky="nsew")
    root.columnconfigure(0, weight=1)
    root.rowconfigure(0, weight=1)
    frame.columnconfigure(1, weight=1)
    ttk.Label(frame, text="1000 Solver", font=("TkDefaultFont", 20, "bold")).grid(
        row=0, column=0, columnspan=2, sticky="w", pady=(0, 15))

    def entry(row, label, default):
        ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=4)
        value = tk.StringVar(value=str(default))
        ttk.Entry(frame, textvariable=value).grid(row=row, column=1, sticky="ew", padx=(12, 0))
        return value

    own = entry(1, "Dein Spielstand", 0)
    opponent = entry(2, "Gegner", 0)
    turn = entry(3, "Bisherige Zugpunkte", 0)
    dice = entry(4, "Neuer Wurf (z. B. 1 5 2)", "")
    remaining = entry(5, "Verbleibende Würfel (ohne Wurf)", 5)
    ttk.Label(frame, text="Regelprofil").grid(row=6, column=0, sticky="w", pady=4)
    profile = tk.StringVar(value="core")
    ttk.Combobox(frame, textvariable=profile, values=("core", "basic"), state="readonly").grid(
        row=6, column=1, sticky="ew", padx=(12, 0))
    classic = tk.BooleanVar()
    exact = tk.BooleanVar()
    opened = tk.BooleanVar()
    for row, label, var in (
        (7, "Überholen, Reset und Fehlzugstrafe", classic),
        (8, "Genau 1000 Punkte erreichen", exact),
        (9, "Einstieg bereits geschafft", opened),
    ):
        ttk.Checkbutton(frame, text=label, variable=var).grid(row=row, column=0, columnspan=2, sticky="w")
    bolts = entry(10, "Bisherige Fehlzüge (0–2)", 0)

    result = tk.StringVar(value="Wurf oder Zugzustand eingeben und berechnen.")
    def calculate():
        try:
            penalty = classic.get()
            rules = Rules(
                mode=profile.get(),
                overtake=penalty,
                reset555=penalty,
                exact=exact.get(),
                bolts=int(bolts.get()),
                bolt_penalty=100 if penalty else 0,
                opened=True if opened.get() else None,
            )
            result.set(evaluate(own.get(), opponent.get(), turn.get(), dice.get(), remaining.get(), rules))
        except (ValueError, KeyError) as exc:
            result.set(f"Eingabe prüfen: {exc}")

    ttk.Button(frame, text="Berechnen", command=calculate).grid(
        row=11, column=0, columnspan=2, sticky="ew", pady=(16, 10))
    ttk.Separator(frame).grid(row=12, column=0, columnspan=2, sticky="ew")
    ttk.Label(frame, textvariable=result, wraplength=440, justify="left").grid(
        row=13, column=0, columnspan=2, sticky="nw", pady=12)
    root.bind("<Return>", lambda event: calculate())
    root.mainloop()


if __name__ == "__main__":
    main()
