"""Validate the original study exports and generate the article's immutable snapshot.
Run from any directory: python research/rcb-batting-importance/build_snapshot.py
Uses only the Python standard library. Does not re-estimate the original league baselines.
"""
import argparse
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCE = HERE / "rcb_results"
OUT = ROOT / "frontend/src/content/rcb-batting-importance.json"
WEIGHTS = dict(Volume=15, Efficiency=15, Consistency=10, Wins=20,
               Dependency=15, Pressure=15, Tactical=10)
PLAYERS = ["CH Gayle", "V Kohli", "AB de Villiers"]
SCOPES = ["Shared", "Full", "Standard", "Role adjusted"]

def read(name):
    with (SOURCE / f"{name}.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def near(a, b, tolerance=0.00002):
    assert abs(a-b) < tolerance, (a,b)

def select(row, fields):
    return {k: float(row[k]) if row[k] else None for k in fields}

def by_player(rows):
    assert len(rows) == 3 and {r["Player"] for r in rows} == set(PLAYERS)
    return {r["Player"]: r for r in rows}

def validate_rankings(rows):
    for scope in sorted({r["Scope"] for r in rows}):
        group = list(by_player([r for r in rows if r["Scope"] == scope]).values())
        for r in group:
            near(float(r["Score"]), sum(float(r[c])*w/100 for c,w in WEIGHTS.items()))
        assert sorted(group, key=lambda r: -float(r["Score"]))[0]["Rank"] == "1"

def aggregate(rows, player, fields):
    return {f: sum(int(r[f]) for r in rows if r["Player"] == player) for f in fields}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate and compare without rewriting the published JSON")
    args = parser.parse_args()
    ranks, seasons, exclusions = map(read, ["rankings", "seasons", "exclusions"])
    for table in (ranks, seasons, exclusions):
        validate_rankings(table)
    matches = read("matches")
    assert len(matches) == 312
    full = {r["Match"]: r for r in matches}
    shared = {r["Match"]: r for r in matches if r["Together"] == "True"}
    standard = {k:r for k,r in shared.items() if r["Standard"] == "True"}
    assert (len(full), len(shared), len(standard)) == (104,76,70)
    assert len({(r["Match"],r["Player"]) for r in matches}) == len(matches)
    metrics = ["Games","Mat","Inns","Runs","BF","Outs","Ave","SR","Share","Safe","UsefulPct",
               "WinRuns","WinShare","WinLead","TopInWins","GapPerGame","Carry","PressBF","PressRuns",
               "PressOut","PressAve","PressSR","PPBF","PPSR","MiddleBF","MiddleSR","DeathBF","DeathSR",
               "PhaseIndex","Score","Rank",*WEIGHTS]
    models = []
    for scope, sample in zip(SCOPES,[shared,full,standard,standard]):
        rows = by_player([r for r in ranks if r["Scope"] == scope])
        selected = [r for r in matches if r["Match"] in sample]
        for player,r in rows.items():
            s=aggregate(selected,player,["Runs","BF","Out"])
            assert s["Runs"]==int(r["Runs"]) and s["BF"]==int(r["BF"]) and s["Out"]==int(r["Outs"])
            own=[x for x in selected if x["Player"]==player]
            assert len(own)==int(r["Games"])
            assert sum(x["Batted"]=="True" for x in own)==int(r["Inns"])
            assert sum(x["XI"]=="True" for x in own)==int(r["Mat"])
            near(100*s["Runs"]/sum(int(x["Team"]) for x in sample.values()),float(r["Share"]))
            near(s["Runs"]/s["Out"],float(r["Ave"]))
            near(100*s["Runs"]/s["BF"],float(r["SR"]))
            assert sum(int(x["Runs"]) for x in own if x["Win"]=="True")==int(r["WinRuns"])
        # With fixed category scores, any +/-50% weight perturbation is bounded
        # by the extrema of the unnormalized linear margin on this 7-D box.
        # Evaluate all 128 corners for the smallest normalized winning margin.
        minima=[]
        for factors in itertools.product((.5,1.5), repeat=len(WEIGHTS)):
            weights={c:w*f for (c,w),f in zip(WEIGHTS.items(),factors)}
            scores={p:sum(float(r[c])*w for c,w in weights.items())/sum(weights.values()) for p,r in rows.items()}
            minima.append(scores["CH Gayle"]-max(scores[p] for p in PLAYERS if p!="CH Gayle"))
        assert min(minima)>0
        models.append(dict(scope=scope,games=len(sample),wins=sum(r["Win"]=="True" for r in sample.values()),
                           minWeightMargin=min(minima),players=[dict(player=p,**select(rows[p],metrics)) for p in PLAYERS]))
    season_rows=[]
    for y in range(2011,2018):
        r=by_player([r for r in seasons if r["Scope"]==f"Shared {y}"])
        season_rows.append(dict(year=y,games=int(r[PLAYERS[0]]["Games"]),scores={p:float(r[p]["Score"]) for p in PLAYERS},skipped=r[PLAYERS[0]]["Skipped"]))
    omit=[]
    for y in range(2011,2018):
        r=by_player([r for r in exclusions if r["Scope"]==f"Shared minus {y}"])
        omit.append(dict(year=y,scores={p:float(r[p]["Score"]) for p in PLAYERS}))
    assert all(x["scores"]["CH Gayle"]>max(x["scores"][p] for p in PLAYERS[1:]) for x in omit)
    full_omit=[dict(year=y,scores={p:float(r["Score"]) for p,r in by_player([r for r in exclusions if r["Scope"]==f"Full minus {y}"]).items()}) for y in range(2011,2018)]
    outcomes=[dict(player=r["Player"],state=r["State"],**select(r,["Games","WinsN","WinPct"])) for r in read("outcomes") if r["Scope"]=="Shared" and r["State"] in ("Fail","Success")]
    rescue=[dict(player=r["Player"],**select(r,["Games","Inns","Runs","Ave","SR","WinsN"])) for r in read("combinations") if r["Case"]=="Both failed"]
    after=[dict(player=p,**aggregate([r for r in matches if r["Together"]=="True"],p,["AfterR","AfterB"])) for p in PLAYERS]
    split=[dict(player=r["Player"],split=r["Split"],**select(r,["Games","Inns","Runs","Ave","SR"])) for r in read("splits") if r["Split"] in ("First","Chase")]
    total=sum(int(r["Team"]) for r in shared.values())
    trio=sum(int(r["Runs"]) for r in matches if r["Together"]=="True")
    snapshot=dict(weights=WEIGHTS,players=PLAYERS,models=models,sharedTeamRuns=total,trioRuns=trio,
                  seasons=season_rows,exclusions=omit,fullExclusions=full_omit,outcomes=outcomes,rescue=rescue,after=after,splits=split,
                  sources={p.name:hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in sorted(SOURCE.glob("*.csv"))})
    if args.check:
        if not OUT.exists() or json.loads(OUT.read_text(encoding="utf-8")) != snapshot:
            raise SystemExit("Published research snapshot differs from the validated CSVs.")
    else:
        OUT.parent.mkdir(parents=True,exist_ok=True)
        OUT.write_text(json.dumps(snapshot,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print("Snapshot validated:", OUT)
    print("Shared runs:",trio,total,round(100*trio/total,2))
    for m in models: print(m["scope"],"minimum weight-test lead",round(m["minWeightMargin"],3))

if __name__=="__main__":
    main()
