"""Asks the real AI service practice questions and counts how many it reads right. Needs GROQ_API_KEY; uses no database and sends no company data.
Run from the project folder:  .\\backend\\.venv\\Scripts\\python tests\\try_groq.py        (20 questions)
                              .\\backend\\.venv\\Scripts\\python tests\\try_groq.py 50     (all of them; about half of a free day)
The first 20 were used to improve the instructions, so the other 30 give the fairer score.
A phrase the AI forgets to report as left out is only a note: the app finds and shows those by itself."""
import sys, time
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).parents[1] / "backend"))
from app import asking
import datetime as dt
Y = dt.date.today().year
# question | what must be in the answer. a~b: one of these words is in it. a=lo..hi: that range. no list: it must say it can't
ALL = f"""mid-size food makers near Salem | business~food; places~Salem; places~Namakkal; revenue=50..500
companies that supply to big hospitals | business~medical,surgical,hospital,pharma,health
old textile mills in the Kongu belt | business~textile,spinning; places~Coimbatore; places~Erode; places~Tiruppur; started=..{Y - 25}
why did Titan's profit fall? | no list
large engineering firms around Hosur | business~engineering; places~Hosur,Krishnagiri; revenue=500..
packaging suppliers for pharma companies in Chennai | business~packag; places~Chennai
new solar startups in the south of Tamil Nadu | business~solar; places~Madurai,Tirunelveli,Thoothukudi,Kanyakumari; started={Y - 5}..
family-run jewellers in Madurai | business~jewel,gold; places~Madurai; left~family
fast growing EV companies in Chennai | business~electric,ev; places~Chennai; left~grow
small rice mills in the delta districts | business~rice; places~Thanjavur; revenue=..50
which sector should we invest in next year? | no list
companies that make parts for cars near Chennai | business~auto,car; places~Chennai; places~Kanchipuram,Chengalpattu,Thiruvallur
mid-size builders in Coimbatore that are losing money | business~build,construct,real estate; places~Coimbatore; revenue=50..500; profit_or_loss~loss
ten year old or newer hospitals in Salem | business~hospital; places~Salem; started={Y - 10}..
textile companies that are not in Tiruppur | business~textile; left~not
who sells tea powder in the hills | business~tea; places~Nilgiris
leather exporters around Vellore with more than 50 crore sales | business~leather; places~Vellore; places~Ranipet,Tirupattur; revenue=50..
companies earning over 10 crore net profit in Erode | places~Erode; net_profit=10..
tiny bakeries in Trichy | business~bak,food; places~Tiruchirappalli,Trichy; revenue=..50
firms with authorised capital of at least 5 crore in Karur | places~Karur; authorised_capital=5..
big hospitals outside Chennai | business~hospital; revenue=500..; left~outside
medium sized chemical makers in Cuddalore | business~chemical; places~Cuddalore; revenue=50..500
seafood companies along the coast | business~seafood,fish; places~Thoothukudi,Nagapattinam,Ramanathapuram
companies ready for an SME IPO in Coimbatore | places~Coimbatore; ipo_size~sme
write me an email to a textile company | no list
granite quarries near Krishnagiri | business~granite; places~Krishnagiri
recently started software firms in Coimbatore | business~software; places~Coimbatore; started={Y - 5}..
shut down spinning mills in Dindigul | business~spinning; places~Dindigul; status~struck off
hosiery units with turnover between 20 and 80 crore | business~hosiery,garment,textile,knit; revenue=20..80
companies with more than 100 employees in Hosur | places~Hosur,Krishnagiri; left~employees
the ten most profitable pump makers | business~pump; order~highest profit
oldest companies in the Nilgiris | places~Nilgiris; order~oldest
makers of school uniforms | business~garment,uniform,textile,apparel
cold storage and warehouse businesses near Chennai port | business~cold,warehouse,logistic; places~Chennai
partnership firms doing catering in Madurai | business~cater,food; places~Madurai; company_type~llp
is it going to rain in Salem tomorrow | no list
poultry and egg businesses in Namakkal below 100 crore | business~poultry,egg; places~Namakkal; revenue=..100
large loss-making companies in Chennai | places~Chennai; revenue=500..; profit_or_loss~loss
companies that raised over 25 crore in equity | equity_raised=25..
wind energy players in Tirunelveli and Tenkasi | business~wind,energy; places~Tirunelveli; places~Tenkasi
printing presses in Sivakasi | business~print; places~Sivakasi,Virudhunagar
textile units in Erode with paid up capital under 1 crore | business~textile; places~Erode; paid_up_capital=..1
companies with good credit rating in Chennai | places~Chennai; left~rating
bankrupt steel companies | business~steel; status~insolvency,liquidation
sugar factories big enough for a mainboard listing | business~sugar; ipo_size~mainboard
schools and colleges in Kanyakumari | business~school; business~college; places~Kanyakumari
compare Erode and Tiruppur | no list
dairy brands around Madurai, mid-size | business~dairy,milk; places~Madurai; revenue=50..500
coir and coconut product makers near Pollachi | business~coir,coconut; places~Pollachi,Coimbatore
companies started between 1990 and 2000 making valves | business~valve; started=1990..2000"""

def wrong(form, want):
    if want == "no list": return ([] if not form["is_list"] else ["should have said it can't make this list"]), []
    out, notes = [] if form["is_list"] else ["said it isn't a list"], []
    for part in want.split("; "):
        if "~" in part:
            k, any_of = part.split("~"); v = form["left_out" if k == "left" else k]; have = " ".join(v if isinstance(v, list) else [v]).lower()
            if not any(x.lower() in have for x in any_of.split(",")): (notes if k == "left" else out).append(f"{k}: {have or 'nothing'} (wanted {any_of})")
        else:
            k, span = part.split("="); lo, hi = (float(x) if x else None for x in span.split("..")); have = form[k]
            if [None if x is None else float(x) for x in have] != [lo, hi]: out.append(f"{k}: {have} (wanted {span})")
    return out, notes

if __name__ == "__main__":
    if not asking.ON: sys.exit("No key yet. Run .\\set-ai-key.ps1 first, then try again in the same window.")
    todo = ALL.split("\n")[:int(sys.argv[1]) if len(sys.argv) > 1 else 20]; score = {False: [0, 0], True: [0, 0]}
    print(f"Asking {asking.MODEL} {len(todo)} questions, a few a minute because of the free limit...\n", flush=True)
    for n, line in enumerate(todo):
        q, want = line.split(" | ")
        for go in range(4):
            try: form = asking.call(q, []); break
            except asking.Busy as e:
                if e.used: print("\nThe free questions are used up for today."); form = None; break
                form = None; time.sleep(max(asking._until - time.time(), 8) + 1)
        if form is None:
            if asking._used: break
            print(f"no answer  {q}", flush=True); continue
        bad, notes = wrong(form, want); new = score[n >= 20]; new[1] += 1; new[0] += not bad
        print(("right      " if not bad else "wrong      ") + q + "".join("\n             " + b for b in bad + ["note, " + x for x in notes]), flush=True)
        if n < len(todo) - 1: time.sleep(14)
    print()
    for new, (right, asked) in score.items():
        if asked: print(f"{right} of {asked} read right" + (" of the new questions (21 to 50)." if new else " of the first 20."))
    if not any(a for _, a in score.values()): print("No answers. The line above starting with “AI:” says why.")
