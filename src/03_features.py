"""Stage 3 - Pre-match feature engineering (no leakage).

Every feature for a match uses only matches played strictly before it:
rolling last-5 form, rolling goals for/against, season-to-date PPG,
home/away split form, head-to-head history, rest days, and an Elo rating
updated sequentially. Output: data/processed/features.csv
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"


def build() -> pd.DataFrame:
    m = pd.read_csv(PROC / "matches.csv", parse_dates=["date"])
    m = m.sort_values(["date", "match_id"]).reset_index(drop=True)

    hist = {}          # team -> list of dicts (past matches)
    elo = {}           # team -> rating
    h2h = {}           # frozenset pair -> [home-team-of-pair wins...] keyed properly below
    pair = {}          # (a, b) sorted tuple -> dict a_wins, draws, b_wins, meetings
    rows = []

    def team_feats(team, venue):
        h = hist.get(team, [])
        last5 = h[-5:]
        same_venue = [x for x in h if x["venue"] == venue][-5:]
        season = [x for x in h if x["season"] == cur_season]
        def avg(items, key, default=np.nan):
            return float(np.mean([x[key] for x in items])) if items else default
        return {
            "form5_ppg": avg(last5, "points"),
            "form5_gf": avg(last5, "gf"),
            "form5_ga": avg(last5, "ga"),
            "venue5_ppg": avg(same_venue, "points"),
            "season_ppg": avg(season, "points"),
            "season_gf": avg(season, "gf"),
            "season_ga": avg(season, "ga"),
            "matches_played_hist": len(h),
            "rest_days": (cur_date - h[-1]["date"]).days if h else np.nan,
            "elo": elo.get(team, 1500.0),
        }

    for r in m.itertuples():
        cur_season, cur_date = r.season, r.date
        hf = team_feats(r.home_team, "Home")
        af = team_feats(r.away_team, "Away")
        key = tuple(sorted([r.home_team, r.away_team]))
        p = pair.get(key, {"meetings": 0, "a_wins": 0, "draws": 0, "b_wins": 0})
        home_is_a = key[0] == r.home_team
        h2h_home_win_rate = ((p["a_wins"] if home_is_a else p["b_wins"]) / p["meetings"]
                             if p["meetings"] else np.nan)

        row = {"match_id": r.match_id, "season": r.season, "date": r.date,
               "home_team": r.home_team, "away_team": r.away_team,
               "outcome": r.outcome, "h2h_meetings": p["meetings"],
               "h2h_home_win_rate": h2h_home_win_rate}
        for prefix, feats in [("home", hf), ("away", af)]:
            row.update({f"{prefix}_{k}": v for k, v in feats.items()})
        # Difference features: usually the strongest signal.
        for k in ["form5_ppg", "form5_gf", "form5_ga", "venue5_ppg",
                  "season_ppg", "season_gf", "season_ga", "elo"]:
            row[f"diff_{k}"] = row[f"home_{k}"] - row[f"away_{k}"]
        rows.append(row)

        # ---- update state AFTER featurising (leakage guard) ----
        for team, venue, gf, ga, pts in [
                (r.home_team, "Home", r.home_goals, r.away_goals, r.home_points),
                (r.away_team, "Away", r.away_goals, r.home_goals, r.away_points)]:
            hist.setdefault(team, []).append(
                {"date": r.date, "season": r.season, "venue": venue,
                 "gf": gf, "ga": ga, "points": pts})
        # Elo update (K=20, home advantage +60 baked into expectation only).
        eh, ea = elo.get(r.home_team, 1500.0), elo.get(r.away_team, 1500.0)
        exp_h = 1 / (1 + 10 ** (-(eh + 60 - ea) / 400))
        score_h = {"H": 1.0, "D": 0.5, "A": 0.0}[r.outcome]
        elo[r.home_team] = eh + 20 * (score_h - exp_h)
        elo[r.away_team] = ea + 20 * ((1 - score_h) - (1 - exp_h))
        # Head-to-head update.
        p = pair.setdefault(key, {"meetings": 0, "a_wins": 0, "draws": 0, "b_wins": 0})
        p["meetings"] += 1
        if r.outcome == "D":
            p["draws"] += 1
        elif (r.outcome == "H") == home_is_a:
            p["a_wins"] += 1
        else:
            p["b_wins"] += 1

    df = pd.DataFrame(rows)
    df.to_csv(PROC / "features.csv", index=False)
    print(df.shape)
    print(df.head(3).to_string())
    return df


if __name__ == "__main__":
    build()
