"""Stage 1 - Cleaning pipeline.

Reads the raw Kaggle tables (results, goals, referee/stadium), standardises
team names, parses the scoreline, derives outcome/points, joins everything on
match_id and writes analysis-ready tables plus a QA report.

Outputs (data/processed/):
    matches.csv     one row per match (enriched with referee/stadium)
    goals.csv       one row per goal event
    team_match.csv  long format: one row per team per match
    qa_report.json  row counts, missing %, consistency checks
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "Combined"
OUT = ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)

# Club renames across the decade -> one canonical name so form/history is
# continuous. Future FC was renamed Modern Future, then Modern Sport.
TEAM_ALIASES = {
    "Future FC": "Modern Sport",
    "Modern Future": "Modern Sport",
}


def canon(series: pd.Series) -> pd.Series:
    return series.str.strip().replace(TEAM_ALIASES)


def main() -> None:
    results = pd.read_csv(RAW / "result_combined.csv")
    goals = pd.read_csv(RAW / "goals_combined.csv")
    refstd = pd.read_csv(RAW / "refandstadium_combined.csv")

    # ---------- matches ----------
    m = results.rename(columns={
        "Home team": "home_team", "Away team": "away_team",
        "HomeGoals": "home_goals", "AwayGoals": "away_goals",
        "Gameweek": "gameweek", "Date": "date", "Time": "kickoff_time",
        "Season": "season", "Result": "result_raw", "Status": "status_raw",
        "Day": "day_of_week",
    }).copy()

    # Parse scoreline independently and cross-check against provided columns.
    parsed = m["result_raw"].str.extract(r"(\d+)\s*:\s*(\d+)").astype(int)
    assert (parsed[0] == m["home_goals"]).all() and (parsed[1] == m["away_goals"]).all(), \
        "Parsed scoreline disagrees with HomeGoals/AwayGoals"

    m["home_team"] = canon(m["home_team"])
    m["away_team"] = canon(m["away_team"])
    m["date"] = pd.to_datetime(m["date"])
    m = m.sort_values(["date", "match_id"]).reset_index(drop=True)

    m["total_goals"] = m["home_goals"] + m["away_goals"]
    m["goal_diff_home"] = m["home_goals"] - m["away_goals"]
    m["outcome"] = np.select(
        [m["home_goals"] > m["away_goals"], m["home_goals"] == m["away_goals"]],
        ["H", "D"], default="A")
    m["home_points"] = m["outcome"].map({"H": 3, "D": 1, "A": 0})
    m["away_points"] = m["outcome"].map({"H": 0, "D": 1, "A": 3})
    m["both_scored"] = (m["home_goals"] > 0) & (m["away_goals"] > 0)
    m["scoreline"] = m["home_goals"].astype(str) + "-" + m["away_goals"].astype(str)
    m["season_start_year"] = m["season"].str[:4].astype(int)

    # Join referee / stadium (one row per match in source).
    refstd = refstd.rename(columns={"Referee": "referee", "Stadium": "stadium",
                                    "Season": "season_ref"})
    assert not refstd["match_id"].duplicated().any()
    m = m.merge(refstd[["match_id", "referee", "stadium"]], on="match_id", how="left")

    assert not m["match_id"].duplicated().any(), "Duplicate match_id after joins"
    m = m[["match_id", "season", "season_start_year", "gameweek", "date",
           "day_of_week", "kickoff_time", "home_team", "away_team",
           "home_goals", "away_goals", "total_goals", "goal_diff_home",
           "outcome", "home_points", "away_points", "both_scored",
           "scoreline", "referee", "stadium"]]

    # ---------- goals ----------
    g = goals.rename(columns={
        "GoalScorer": "scorer", "OG": "own_goal", "Assist": "assist",
        "AssistType": "assist_type", "Penalty": "penalty", "Season": "season",
        "TeamScored": "team_scored", "TeamConceded": "team_conceded",
        "TeamScoredStatus": "scored_home_away",
    }).copy()
    g["team_scored"] = canon(g["team_scored"])
    g["team_conceded"] = canon(g["team_conceded"])
    g["scorer"] = g["scorer"].str.strip()
    g["assist"] = g["assist"].str.strip()
    g = g.merge(m[["match_id", "date", "home_team", "away_team"]],
                on="match_id", how="left")
    g = g[["goal_id", "match_id", "season", "date", "scorer", "assist",
           "assist_type", "team_scored", "team_conceded", "scored_home_away",
           "penalty", "own_goal", "home_team", "away_team"]]

    # ---------- long team-match table ----------
    home = pd.DataFrame({
        "match_id": m["match_id"], "season": m["season"], "date": m["date"],
        "gameweek": m["gameweek"], "team": m["home_team"],
        "opponent": m["away_team"], "venue": "Home",
        "goals_for": m["home_goals"], "goals_against": m["away_goals"],
        "points": m["home_points"],
        "result": m["outcome"].map({"H": "W", "D": "D", "A": "L"}),
    })
    away = pd.DataFrame({
        "match_id": m["match_id"], "season": m["season"], "date": m["date"],
        "gameweek": m["gameweek"], "team": m["away_team"],
        "opponent": m["home_team"], "venue": "Away",
        "goals_for": m["away_goals"], "goals_against": m["home_goals"],
        "points": m["away_points"],
        "result": m["outcome"].map({"H": "L", "D": "D", "A": "W"}),
    })
    tm = pd.concat([home, away]).sort_values(["date", "match_id", "venue"])
    tm["clean_sheet"] = tm["goals_against"] == 0
    tm["failed_to_score"] = tm["goals_for"] == 0
    tm = tm.reset_index(drop=True)

    # ---------- QA ----------
    goals_per_match = g.groupby("match_id").size()
    m_check = m.set_index("match_id")["total_goals"]
    aligned = pd.concat([m_check.rename("result_goals"),
                         goals_per_match.rename("goal_rows")], axis=1).fillna(0)
    qa = {
        "matches_total": int(len(m)),
        "matches_per_season": m.groupby("season").size().to_dict(),
        "goal_events_total": int(len(g)),
        "goals_in_results_total": int(m["total_goals"].sum()),
        "goal_event_gap": int(m["total_goals"].sum() - len(g)),
        "matches_where_goal_rows_match_scoreline": int(
            (aligned["result_goals"] == aligned["goal_rows"]).sum()),
        "teams_total": int(tm["team"].nunique()),
        "date_min": str(m["date"].min().date()),
        "date_max": str(m["date"].max().date()),
        "missing_pct_matches": (m.isna().mean() * 100).round(2).to_dict(),
        "missing_pct_goals": (g.isna().mean() * 100).round(2).to_dict(),
        "duplicate_match_ids": int(m["match_id"].duplicated().sum()),
        "duplicate_goal_ids": int(g["goal_id"].duplicated().sum()),
        "note_2024_2025": "Partial season in source (153 matches, to 2025-03-05).",
    }

    m.to_csv(OUT / "matches.csv", index=False)
    g.to_csv(OUT / "goals.csv", index=False)
    tm.to_csv(OUT / "team_match.csv", index=False)
    (OUT / "qa_report.json").write_text(json.dumps(qa, indent=2))
    print(json.dumps(qa, indent=2))


if __name__ == "__main__":
    main()
