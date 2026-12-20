"""Stage 5 - Power BI star-schema export.

Writes import-ready CSVs to powerbi/:
    fact_matches.csv  one row per match (keys + numeric measures)
    fact_team_match.csv one row per team per match (for team pages/DAX)
    fact_goals.csv    one row per goal event
    dim_team / dim_season / dim_date / dim_referee / dim_stadium
    predictions.csv   model test predictions for the Model page
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC, PBI = ROOT / "data" / "processed", ROOT / "powerbi"
PBI.mkdir(parents=True, exist_ok=True)


def dim(values, key, label):
    d = pd.DataFrame({label: sorted(pd.Series(values).dropna().unique())})
    d.insert(0, key, range(1, len(d) + 1))
    return d


def main():
    m = pd.read_csv(PROC / "matches.csv", parse_dates=["date"])
    g = pd.read_csv(PROC / "goals.csv", parse_dates=["date"])
    tm = pd.read_csv(PROC / "team_match.csv", parse_dates=["date"])
    pred = pd.read_csv(PROC / "predictions_test.csv", parse_dates=["date"])

    dim_team = dim(pd.concat([m.home_team, m.away_team]), "team_key", "team")
    dim_season = dim(m.season, "season_key", "season")
    dim_season["season_start_year"] = dim_season.season.str[:4].astype(int)
    dim_ref = dim(m.referee, "referee_key", "referee")
    dim_stad = dim(m.stadium, "stadium_key", "stadium")

    dates = pd.date_range(m.date.min(), m.date.max(), freq="D")
    dim_date = pd.DataFrame({"date": dates})
    dim_date["date_key"] = dim_date.date.dt.strftime("%Y%m%d").astype(int)
    dim_date["year"] = dim_date.date.dt.year
    dim_date["month"] = dim_date.date.dt.month
    dim_date["month_name"] = dim_date.date.dt.strftime("%B")
    dim_date["day_name"] = dim_date.date.dt.strftime("%A")
    dim_date = dim_date[["date_key", "date", "year", "month", "month_name", "day_name"]]

    team_key = dict(zip(dim_team.team, dim_team.team_key))
    season_key = dict(zip(dim_season.season, dim_season.season_key))

    fact = m.copy()
    fact["home_team_key"] = fact.home_team.map(team_key)
    fact["away_team_key"] = fact.away_team.map(team_key)
    fact["season_key"] = fact.season.map(season_key)
    fact["date_key"] = fact.date.dt.strftime("%Y%m%d").astype(int)
    fact["referee_key"] = fact.referee.map(dict(zip(dim_ref.referee, dim_ref.referee_key)))
    fact["stadium_key"] = fact.stadium.map(dict(zip(dim_stad.stadium, dim_stad.stadium_key)))
    fact["is_home_win"] = (fact.outcome == "H").astype(int)
    fact["is_draw"] = (fact.outcome == "D").astype(int)
    fact["is_away_win"] = (fact.outcome == "A").astype(int)
    fact["match_count"] = 1
    fact["both_scored"] = fact["both_scored"].astype(int)
    fact = fact[["match_id", "date_key", "date", "season_key", "season", "gameweek",
                 "home_team_key", "home_team", "away_team_key", "away_team",
                 "home_goals", "away_goals", "total_goals", "outcome", "scoreline",
                 "home_points", "away_points", "is_home_win", "is_draw", "is_away_win",
                 "both_scored", "referee_key", "referee", "stadium_key", "stadium",
                 "match_count"]]

    ftm = tm.copy()
    ftm["team_key"] = ftm.team.map(team_key)
    ftm["opponent_key"] = ftm.opponent.map(team_key)
    ftm["season_key"] = ftm.season.map(season_key)
    ftm["date_key"] = ftm.date.dt.strftime("%Y%m%d").astype(int)
    ftm["is_win"] = (ftm.result == "W").astype(int)
    ftm["is_draw"] = (ftm.result == "D").astype(int)
    ftm["is_loss"] = (ftm.result == "L").astype(int)
    ftm["played"] = 1
    ftm["clean_sheet"] = ftm["clean_sheet"].astype(int)
    ftm["failed_to_score"] = ftm["failed_to_score"].astype(int)
    ftm = ftm[["match_id", "date_key", "date", "season_key", "season", "gameweek",
               "team_key", "team", "opponent_key", "opponent", "venue",
               "goals_for", "goals_against", "points", "result",
               "is_win", "is_draw", "is_loss", "clean_sheet", "failed_to_score", "played"]]

    fg = g.copy()
    fg["season_key"] = fg.season.map(season_key)
    fg["date_key"] = fg.date.dt.strftime("%Y%m%d").astype(int)
    fg["team_scored_key"] = fg.team_scored.map(team_key)
    fg["goal_count"] = 1
    fg["is_penalty_goal"] = fg.penalty.astype(int)
    fg["is_own_goal"] = fg.own_goal.astype(int)
    fg = fg[["goal_id", "match_id", "date_key", "date", "season_key", "season",
             "scorer", "assist", "assist_type", "team_scored_key", "team_scored",
             "team_conceded", "scored_home_away", "goal_count",
             "is_penalty_goal", "is_own_goal"]]

    tables = {"fact_matches": fact, "fact_team_match": ftm, "fact_goals": fg,
              "dim_team": dim_team, "dim_season": dim_season, "dim_date": dim_date,
              "dim_referee": dim_ref, "dim_stadium": dim_stad, "predictions": pred}
    for name, df in tables.items():
        df.to_csv(PBI / f"{name}.csv", index=False)
        print(name, df.shape)


if __name__ == "__main__":
    main()
