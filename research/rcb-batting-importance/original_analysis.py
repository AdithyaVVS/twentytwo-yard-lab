import json, zipfile
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
OUT = BASE / "rcb_results"
OUT.mkdir(exist_ok=True)
P = ["CH Gayle", "V Kohli", "AB de Villiers"]
RCB = {"Royal Challengers Bangalore", "Royal Challengers Bengaluru"}
W = dict(Volume=15, Efficiency=15, Consistency=10, Wins=20,
         Dependency=15, Pressure=15, Tactical=10)
assert sum(W.values()) == 100
PH = ["PP", "Middle", "Death"]
FAIL = 15
years = range(2011, 2018)
records, league = [], Counter()

def div(a, b):
    return a / b if b else np.nan

def save(t, name):
    t.to_csv(OUT / (name + ".csv"), index=False, float_format="%.5f")

with zipfile.ZipFile(BASE / "ipl_json.zip") as z:
    files = sorted(f for f in z.namelist() if f.endswith(".json"))
    print("Processing", len(files), "matches...")
    for f in files:
        m = json.loads(z.read(f))
        info = m["info"]
        date = info["dates"][0]
        y = int(date[:4])
        result = info["outcome"]
        if y not in years or result.get("result") == "no result":
            continue
        winner = result.get("winner") or result.get("eliminator")
        inns = [i for i in m.get("innings", []) if not i.get("super_over")]
        std = (info["overs"] == 20 and not result.get("method") and
               all(i.get("target", {}).get("overs", 20) == 20 for i in inns))
        for idx, inn in enumerate(inns):
            if not inn.get("overs"):
                continue
            team = inn["team"]
            rcb = team in RCB
            xi = set(info["players"][team]) if rcb else set()
            target = inn.get("target", {}).get("runs")
            pen = inn.get("penalty_runs", {})
            total = pen.get("pre", 0)
            legal = wk = 0
            entry, stats, failed = {}, {}, set()

            def enter(name):
                if name not in entry:
                    entry[name] = (len(entry)+1, legal, total, wk, len(failed))
                    stats[name] = Counter()

            for over in inn["overs"]:
                n = over["over"]
                k = "PP" if n < 6 else "Middle" if n < 15 else "Death"
                for d in over["deliveries"]:
                    p = d["batter"]
                    enter(p)
                    enter(d["non_striker"])
                    s = stats[p]
                    r = d["runs"]["batter"]
                    ex = d.get("extras", {})
                    b = int("wides" not in ex)
                    crisis = (n < 6 and wk >= 2) or (n < 10 and wk >= 3)
                    tough = (target is not None and legal < 120 and
                             6*(target-total) >= 10*(120-legal))
                    tags = [""]
                    if std:
                        tags.append(k)
                        league[y,k,"R"] += r
                        league[y,k,"B"] += b
                        if crisis or tough:
                            tags.append("Press")
                    if rcb and len(failed) >= 2 and p in P and p not in failed:
                        tags.append("After")
                    for tag in tags:
                        s[tag+"R"] += r
                        s[tag+"B"] += b
                    for w in d.get("wickets", []):
                        if w["kind"] in ("retired hurt", "retired not out", "absent hurt"):
                            continue
                        q = w["player_out"]
                        enter(q)
                        stats[q]["Out"] = 1
                        if "Press" in tags:
                            stats[q]["PressOut"] = 1
                        if rcb and q in P and stats[q]["R"] < FAIL:
                            failed.add(q)
                        wk += 1
                    total += d["runs"]["total"]
                    legal += int(b and "noballs" not in ex)

            total += pen.get("post", 0)
            if not rcb:
                xi = set(entry)
            for p in (P if rcb else entry):
                s = stats.get(p, Counter())
                pos, start, score, down, prior = entry.get(p, (np.nan,)*5)
                r, b = s["R"], s["B"]
                best = max((v["R"] for q,v in stats.items() if q != p), default=0)
                fail = bool(s["Out"] and r < FAIL)
                useful = r >= 30 or (r >= 15 and 2*r >= 3*b)
                state = ("Absent" if p not in xi else "DNB" if p not in entry
                         else "Fail" if fail else "Success" if useful else "Other")
                row = dict(Match=f, Date=date, Year=y, Player=p, RCB=rcb,
                           XI=p in xi, Together=rcb and set(P)<=xi, Standard=std,
                           Chase=idx==1, Win=team==winner, Team=total, State=state,
                           Batted=p in entry, Pos=pos, Start=start, EntryScore=score,
                           Down=down, PriorFails=prior, Runs=r, BF=b, Out=s["Out"],
                           Safe=int(not fail), Useful=int(useful), Lead=int(r>best),
                           Gap=max(0,r-best), Carry=int(total>0 and 3*r>=total),
                           PressOut=s["PressOut"])
                for tag in PH + ["Press","After"]:
                    for key in ("R","B"):
                        row[tag+key] = s[tag+key]
                records.append(row)

allrows = pd.DataFrame(records)
if allrows.empty or not allrows.Together.any():
    raise SystemExit("No shared XIs. Check the ZIP and names.")
df = allrows[allrows.RCB].copy()
shared = df[df.Together].copy()
for d in (df, shared):
    d["Expected"] = sum(d[k+"B"] * d.Year.map({
        y: league[y,k,"R"]/max(1,league[y,k,"B"]) for y in years
    }) for k in PH)
save(df.sort_values(["Date","Player"]), "matches")
print("Shared XI games:", len(shared)//3, "| Full period:", len(df)//3)

# Estimate expected performance from other IPL teams.
# Small groups borrow information from broader groups.
def adjust(g):
    h = allrows[~allrows.RCB & allrows.Standard & allrows.Batted].copy()
    if h.empty:
        raise ValueError("No other teams for role comparison")
    g = g.copy()
    for t in (g,h):
        t["Role"] = t.Pos.clip(lower=2, upper=7)
        t["Stage"] = t.Start // 24
    cols = ["Runs","Safe","Useful","Gap","Carry","Lead"]
    def predict(pool, target, fields):
        base = pool[fields].mean()
        est = pd.DataFrame([base.to_dict() for _ in range(len(target))],
                           index=target.index, columns=fields)
        keys = []
        for key in ["Role","Chase","Stage","Year"]:
            keys.append(key)
            grouped = pool.groupby(keys)[fields]
            lookup = target[keys].join(grouped.sum(), on=keys)[fields].fillna(0)
            count = target[keys].join(grouped.size().rename("N"), on=keys).N.fillna(0)
            est = (lookup + 20*est).div(count+20, axis=0)
        return est.where(target.Batted, 0)
    g[["E"+c for c in cols]] = predict(h,g,cols)
    g[["EWinRuns","EWinLead"]] = predict(h[h.Win],g,["Runs","Lead"])
    return g

def basic(g):
    h = g[g.Batted]
    r, b = h.Runs.sum(), h.BF.sum()
    return dict(Games=len(g), Mat=g.XI.sum(), Inns=len(h), Runs=r, BF=b,
                Outs=h.Out.sum(), Ave=div(r,h.Out.sum()), SR=100*div(r,b),
                RPI=div(r,len(h)), WinsN=g.Win.sum(), WinPct=100*g.Win.mean(),
                UsefulPct=100*h.Useful.mean(), FailPct=100*(h.State=="Fail").mean(),
                TopInWins=(g.Win & (g.Lead==1)).sum())

def metrics(g, role):
    h, w = g[g.Batted], g[g.Win]
    s = basic(g)
    s.update(Share=100*div(s["Runs"],g.Team.sum()), Safe=100*h.Safe.mean(),
             WinRuns=w.Runs.sum(), WinShare=100*div(w.Runs.sum(),w.Team.sum()),
             WinLead=100*w.Lead.mean(), GapPerGame=g.Gap.mean(),
             Carry=100*g.Carry.mean(), PressBF=g.PressB.sum(),
             PressRuns=g.PressR.sum(), PressOut=g.PressOut.sum(),
             PressAve=div(g.PressR.sum(),g.PressOut.sum()),
             PressSR=100*div(g.PressR.sum(),g.PressB.sum()))
    for k in PH:
        b = g[k+"B"].sum()
        s[k+"BF"] = b
        s[k+"SR"] = 100*div(g[k+"R"].sum(),b)
    s["PhaseIndex"] = 100*div(sum(g[k+"R"].sum() for k in PH),g.Expected.sum())
    if role:
        for c in ["Runs","Safe","Useful","Gap","Carry","WinRuns","WinLead"]:
            t = w if c.startswith("Win") else h
            s["Adj"+c] = 100*div(t[c[3:] if c.startswith("Win") else c].sum(),t["E"+c].sum())
    return s

def ranking(data, label, role=False):
    groups = [
        ["Share"], ["Ave","SR"], ["Safe","UsefulPct"], ["WinShare","WinLead"],
        ["GapPerGame","Carry"], ["PressAve","PressSR"], ["PhaseIndex"]
    ]
    if role:
        groups[0] = ["AdjRuns"]
        groups[2] = ["AdjSafe","AdjUseful"]
        groups[3] = ["AdjWinRuns","AdjWinLead"]
        groups[4] = ["AdjGap","AdjCarry"]
    t = pd.DataFrame([dict(Player=p, **metrics(data[data.Player==p],role)) for p in P])
    skipped = []
    for cat, names in zip(W,groups):
        parts = []
        for name in names:
            v = t[name]
            if v.notna().all() and v.max()>0:
                parts.append(100*v/v.max())
            else:
                skipped.append(name)
        t[cat] = sum(parts)/len(parts) if parts else 50.0
    t["Score"] = sum(t[c]*weight/100 for c,weight in W.items())
    t["Rank"] = t.Score.rank(ascending=False,method="min").astype(int)
    t["Scope"] = label
    t["Skipped"] = ", ".join(skipped)
    return t.sort_values("Rank")

scopes = {"Shared":shared, "Full":df}
standard = shared[shared.Standard]
main = [ranking(g,n) for n,g in scopes.items()]
main += [ranking(standard,"Standard"), ranking(adjust(standard),"Role adjusted",True)]
summary = pd.concat(main,ignore_index=True)
save(summary,"rankings")
print(summary[["Scope","Rank","Player","Games","Mat","Runs","Ave","SR","Score"]]
      .round(2).to_string(index=False))

# Season rankings, every year excluded separately, and personal peak exclusions.
seasons, exclusions = [], []
for name,g in scopes.items():
    sums = g.groupby(["Player","Year"]).Runs.sum().unstack(fill_value=0)
    peak = sums.idxmax(axis=1)
    for y,part in g.groupby("Year"):
        seasons.append(ranking(part,f"{name} {y}"))
        rest = g[g.Year!=y]
        if len(rest):
            leaders = ", ".join(peak[peak==y].index)
            exclusions.append(ranking(rest,f"{name} minus {y}").assign(PeakFor=leaders,RemovedYear=y))
    if sums.shape[1]>1:
        rest = g[g.Year!=g.Player.map(peak)]
        t = ranking(rest, name+" minus own peak")
        t["RemovedYear"] = t.Player.map(peak)
        exclusions.append(t)
season = pd.concat(seasons,ignore_index=True)
save(season,"seasons")
print("\nShared XI season scores")
print(season[season.Scope.str.startswith("Shared")].pivot(
    index="Scope",columns="Player",values="Score").round(2))
if exclusions:
    ex = pd.concat(exclusions,ignore_index=True)
    save(ex,"exclusions")
    print("\nSeason exclusions")
    print(ex[ex.Scope.str.contains("2016|own peak")][
        ["Scope","Player","RemovedYear","Runs","Score"]].round(2).to_string(index=False))

# Match outcomes and teammate combinations
states = shared.pivot(index="Match",columns="Player",values="State")
outcomes, pairs, combos, rescue, splits = [], [], [], [], []
for p in P:
    g = shared[shared.Player==p].copy()
    a,b = [q for q in P if q!=p]
    x,y = g.Match.map(states[a]),g.Match.map(states[b])
    for scope,source in scopes.items():
        for state in ["Fail","Success","Other","DNB","Absent"]:
            t = source[(source.Player==p) & (source.State==state)]
            outcomes.append(dict(Scope=scope,Player=p,State=state,**basic(t)))
    for q,flag in [(a,x),(b,y)]:
        for state in ["Fail","Success","Other","DNB"]:
            pairs.append(dict(Player=p,Partner=q,PartnerState=state,**basic(g[flag==state])))
    cases = {
        "Both failed": (x=="Fail") & (y=="Fail"),
        "Both succeeded": (x=="Success") & (y=="Success"),
        "One each": ((x=="Fail") & (y=="Success")) | ((x=="Success") & (y=="Fail")),
        "At least one failed": (x=="Fail") | (y=="Fail"),
        "At least one succeeded": (x=="Success") | (y=="Success")
    }
    for case,mask in cases.items():
        t = g[mask]
        combos.append(dict(Player=p,Case=case,**basic(t),
                           SuccessInWins=(t.Win & (t.State=="Success")).sum()))
    t = g[cases["Both failed"]].copy()
    t["AfterSR"] = 100*t.AfterR/t.AfterB.replace(0,np.nan)
    rescue.append(t)
    for label,part in [("First",g[~g.Chase]),("Chase",g[g.Chase]),
                       ("Entered after both failures",t[t.PriorFails==2])]:
        splits.append(dict(Player=p,Split=label,**basic(part)))
    for pos,part in g[g.Batted].groupby("Pos"):
        splits.append(dict(Player=p,Split=f"Position {int(pos)}",**basic(part)))
    for label,part in df[df.Player==p].groupby("Together"):
        splits.append(dict(Player=p,Split="Shared" if label else "Not together",**metrics(part,False)))

for name,rows in [("outcomes",outcomes),("pairs",pairs),("combinations",combos),("splits",splits)]:
    save(pd.DataFrame(rows),name)
rescues = pd.concat(rescue,ignore_index=True)
save(rescues,"rescue_matches")
print("\nRCB win rates by batting outcome")
o = pd.DataFrame(outcomes)
print(o[o.Scope=="Shared"].pivot(index="Player",columns="State",values="WinPct")
      [["Fail","Success","Other","DNB"]].round(2))
print("\nWhen the other two failed")
t = pd.DataFrame(combos)
print(t[t.Case=="Both failed"][["Player","Games","Inns","Runs","Ave","SR","WinsN",
     "SuccessInWins","TopInWins"]].round(2).to_string(index=False))
print("\nAfter both failures, counting only subsequent balls")
print(rescues.groupby("Player")[["AfterR","AfterB"]].sum().reindex(P,fill_value=0))
print("See Skipped in the ranking CSVs for unavailable metrics.")
print("\nSaved all tables in", OUT)
