"""1000 – 5 dice, deterministic probability solver (Python 3.10+, standard library)."""
from dataclasses import dataclass
from collections import Counter
from functools import lru_cache
from itertools import product
from pathlib import Path
import argparse
import struct

TARGET = 1000
BASE = Path(__file__).resolve().parent

def score_roll(dice):
    """Return (points, scoring dice held, number of dice to roll next)."""
    if not 1 <= len(dice) <= 5 or any(d not in range(1,7) for d in dice):
        raise ValueError("Enter one to five dice with faces 1–6.")
    counts = Counter(dice)
    if sorted(dice) == [1,2,3,4,5]:
        return 125, sorted(dice), 5
    if sorted(dice) == [2,3,4,5,6]:
        return 250, sorted(dice), 5
    points, held = 0, []
    for face, count in sorted(counts.items()):
        if count >= 3:
            points += (100 if face == 1 else face*10)*{3:1,4:2,5:10}[count]
            held += [face]*count
        elif face in (1,5):
            points += count*(10 if face == 1 else 5)
            held += [face]*count
    return points, held, len(dice)-len(held) or 5

@lru_cache(None)
def outcomes(n):
    counts = Counter((s, k) for roll in product(range(1,7), repeat=n)
                     for s, _, k in [score_roll(roll)])
    return tuple((s, k, c/6**n) for (s,k), c in sorted(counts.items()))

@lru_cache(None)
def table(mode):
    raw = (BASE / (mode+".bin")).read_bytes()
    return struct.unpack("<40000f", raw)

def match_value(own, opp, mode):
    if own >= TARGET: return 1.
    if opp >= TARGET: return 0.
    # Negative and already-opened zero states are not represented in core tables.
    a,b = max(0,own)//5,max(0,opp)//5
    return table(mode)[200*a+b]

@dataclass(frozen=True)
class Rules:
    mode: str = "core"  # core = entry + pits + compulsory hot dice
    overtake: bool = False
    reset555: bool = False
    exact: bool = False
    bolts: int = 0
    bolt_penalty: int = 0
    opened: bool | None = None

    @property
    def hot(self): return self.mode == "core"

    @property
    def exact_model(self):
        return not (self.overtake or self.reset555 or self.exact or self.bolt_penalty or self.opened is not None)

def analyze(own: int, opponent: int, turn: int, n: int, rules=Rules()):
    """After a successful roll: turn is all unbanked points, n is remaining dice.
    At the start of a turn, use turn=0,n=5.
    Exact (to numerical precision) for core/basic; optional penalties use baseline
    match values as terminal utility and are therefore a one-turn approximation.
    """
    if any(v%5 for v in (own,opponent,turn)) or max(own,opponent)>=TARGET or turn<0 or not 1<=n<=5:
        raise ValueError("Scores must be multiples of 5; both below 1000; turn >= 0; dice 1–5.")
    if rules.mode not in ("core","basic"): raise ValueError("Unknown mode.")
    if rules.bolts not in (0,1,2): raise ValueError("Bolts must be 0, 1 or 2.")
    opened = rules.opened if rules.opened is not None else own>0
    minimum = 5
    if rules.mode == "core":
        if not opened: minimum=50
        elif 200<=own<300: minimum=300-own
        elif 600<=own<700: minimum=700-own
    cap = TARGET-own

    def next_value(a,b):
        if a>=TARGET: return 1.
        return 1-match_value(b,a,rules.mode)

    # In this penalty variant, a third failed regular turn costs points.
    # Opening/pit failures do not count as bolts; no barrel is modelled.
    penalty = rules.bolt_penalty if rules.bolts==2 and minimum==5 and opened else 0
    fail_score = own-penalty
    if rules.reset555 and fail_score==555: fail_score=0
    fail = next_value(fail_score,opponent)

    def bank(s):
        a,b = own+s,opponent
        if rules.exact and a>TARGET: return fail
        if a>=TARGET: return 1.
        if rules.overtake and own<opponent<a: b-=50
        if rules.reset555:
            if a==555: a=0
            if b==555: b=0
        return next_value(a,b)

    def can_bank(s,k):
        return s>=minimum and (not rules.hot or k!=5) and (not rules.exact or s<=cap)

    # All totals >= cap share a tail value if overshooting is allowed.
    # For exact finish, overshooting is modelled as immediate failed turn.
    tail = {}
    if not rules.exact:
        pb = sum(p for g,k,p in outcomes(5) if not g)
        ph = sum(p for g,k,p in outcomes(5) if g and k==5)
        for k in range(1,6):
            tail[k] = (1-pb-ph+pb*fail)/(1-ph) if rules.hot and k==5 else 1.
    # Fill in descending scores rather than recursion (handles negative own score).
    dp={}
    def lookup(s,k):
        if rules.exact and s>cap: return fail
        if not rules.exact and s>=cap: return tail[k]
        return dp[s,k]
    def roll_value(s,k):
        return sum(p*(lookup(s+g,left) if g else fail) for g,left,p in outcomes(k))
    top=cap if rules.exact else cap-5
    for s in range(top,-1,-5):
        for k in range(1,6):
            r=roll_value(s,k)
            dp[s,k]=max(r,bank(s)) if can_bank(s,k) else r
    if rules.exact and turn>cap:
        return dict(action="BUST",roll=None,bank=None,bust=1.,failed=fail,minimum=minimum,exact_model=False,value=fail)
    r=roll_value(turn,n)
    b=bank(turn) if can_bank(turn,n) else None
    action="BANK" if b is not None and b>=r else "ROLL"
    return dict(action=action,roll=r,bank=b,bust=sum(p for g,_,p in outcomes(n) if not g),
                failed=fail,minimum=minimum,
                exact_model=rules.exact_model and own>=0 and opponent>=0,
                value=max(r,b) if b is not None else r)

def cli():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--own",type=int,default=0);p.add_argument("--opp",type=int,default=0)
    p.add_argument("--turn",type=int,default=0,help="Unbanked score BEFORE --roll, otherwise current score.")
    g=p.add_mutually_exclusive_group()
    g.add_argument("--roll",type=int,nargs="+",help="New dice result, e.g. 1 5 2 3 6.")
    g.add_argument("--dice",type=int,default=5,help="Dice available to reroll after scoring.")
    p.add_argument("--mode",choices=("core","basic"),default="core")
    p.add_argument("--classic",action="store_true",help="Enable overtake, reset at 555, 100-point bolt penalty (approximate match utility).")
    p.add_argument("--exact",action="store_true",help="Require exactly 1000; overshoot is a failed turn (approximate match utility).")
    p.add_argument("--bolts",type=int,default=0,choices=(0,1,2))
    p.add_argument("--opened",action="store_true",help="Opening already completed (even if score <=0).")
    a=p.parse_args()
    rules=Rules(a.mode,a.classic,a.classic,a.exact,a.bolts,100 if a.classic else 0,True if a.opened else None)
    turn,n=a.turn,a.dice
    if a.roll:
        points,held,n=score_roll(a.roll)
        print(f"Wurf: {a.roll} | behalten: {held} | +{points} Punkte")
        if not points:
            print("FEHLWURF – Zugpunkte verloren.");return
        turn+=points
    result=analyze(a.own,a.opp,turn,n,rules)
    print(f"Spielstand {a.own}:{a.opp} | Zug {turn} | Würfel {n} | Mindestbetrag {result['minimum']}")
    if result["action"]=="BUST": print("Über 1000 – Zug verloren.");return
    print("Empfehlung:",{"BANK":"SICHERN","ROLL":"WEITERWÜRFELN"}[result["action"]])
    for key,label in (("bank","Sichern"),("roll","Weiterwürfeln")):
        v=result[key]
        print(f"{label}: {'nicht erlaubt' if v is None else f'{100*v:.2f}% Gewinnchance'}")
    print(f"Risiko eines direkten Fehlwurfs: {100*result['bust']:.2f}%")
    print("Modell:", "exakte 2-Spieler-Optimierung (numerisch)" if result["exact_model"] else "Ein-Zug-Optimierung mit angenäherter Matchbewertung")
if __name__=="__main__":cli()
