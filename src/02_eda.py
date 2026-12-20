"""Stage 2 - Exploratory analysis: insights.json + publication-style charts."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC, FIG = ROOT / "data" / "processed", ROOT / "reports" / "figures"
FIG.mkdir(parents=True, exist_ok=True)

# Consistent visual identity (matches the Power BI theme).
NAVY, GOLD, TEAL, RED, GREY = "#0B1F3A", "#C9A227", "#1B998B", "#C0392B", "#8A94A6"
plt.rcParams.update({
    "figure.facecolor": "white", "axes.facecolor": "white",
    "axes.edgecolor": "#D5DBE5", "axes.grid": True, "grid.color": "#E6EAF1",
    "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlecolor": NAVY,
    "axes.labelcolor": NAVY, "xtick.color": "#33415C", "ytick.color": "#33415C",
    "font.family": "DejaVu Sans", "figure.dpi": 150,
})


def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIG / name, bbox_inches="tight")
    plt.close(fig)
    print("chart:", name)


def main():
    m = pd.read_csv(PROC / "matches.csv", parse_dates=["date"])
    g = pd.read_csv(PROC / "goals.csv", parse_dates=["date"])
    tm = pd.read_csv(PROC / "team_match.csv", parse_dates=["date"])
    ins = {}

    # --- headline numbers ---
    ins["matches"] = int(len(m)); ins["goals"] = int(m.total_goals.sum())
    ins["goals_per_match"] = round(m.total_goals.mean(), 3)
    oc = m.outcome.value_counts(normalize=True) * 100
    ins["outcome_pct"] = {k: round(float(oc[k]), 1) for k in ["H", "D", "A"]}
    ins["both_scored_pct"] = round(float(m.both_scored.mean() * 100), 1)
    ins["goalless_pct"] = round(float((m.total_goals == 0).mean() * 100), 1)
    ins["home_goals_per_match"] = round(float(m.home_goals.mean()), 3)
    ins["away_goals_per_match"] = round(float(m.away_goals.mean()), 3)

    season = m.groupby("season").agg(
        matches=("match_id", "count"), goals=("total_goals", "sum"),
        gpm=("total_goals", "mean"),
        home_win_pct=("outcome", lambda s: (s == "H").mean() * 100),
        draw_pct=("outcome", lambda s: (s == "D").mean() * 100)).round(3)
    ins["by_season"] = season.reset_index().to_dict("records")

    # --- team aggregates (all-time; PPG guards against unequal seasons) ---
    agg = tm.groupby("team").agg(
        played=("match_id", "count"), wins=("result", lambda s: (s == "W").sum()),
        draws=("result", lambda s: (s == "D").sum()),
        losses=("result", lambda s: (s == "L").sum()),
        gf=("goals_for", "sum"), ga=("goals_against", "sum"),
        points=("points", "sum"), clean_sheets=("clean_sheet", "sum"))
    agg["ppg"] = agg.points / agg.played
    agg["gf_per_match"] = agg.gf / agg.played
    agg["ga_per_match"] = agg.ga / agg.played
    agg = agg.sort_values("ppg", ascending=False)
    ins["team_all_time"] = agg.round(3).reset_index().to_dict("records")
    regulars = agg[agg.played >= 150]  # at least ~5 full seasons
    ins["best_attack_regulars"] = regulars.gf_per_match.idxmax()
    ins["best_defence_regulars"] = regulars.ga_per_match.idxmin()

    # Titles proxy: most points per completed season (2024-25 partial, excluded).
    pts = tm[tm.season != "2024-2025"].groupby(["season", "team"]).points.sum()
    champions = pts.groupby("season").idxmax().map(lambda x: x[1])
    ins["points_leader_by_season"] = champions.to_dict()

    # --- players ---
    scorers = g[~g.own_goal].groupby("scorer").size().sort_values(ascending=False)
    assists = g.dropna(subset=["assist"]).groupby("assist").size().sort_values(ascending=False)
    ins["top_scorers"] = scorers.head(10).to_dict()
    ins["top_assists"] = assists.head(10).to_dict()
    ins["penalty_goals"] = int(g.penalty.sum())
    ins["penalty_share_pct"] = round(float(g.penalty.mean() * 100), 1)
    ins["own_goals"] = int(g.own_goal.sum())
    ins["own_goal_share_pct"] = round(float(g.own_goal.mean() * 100), 2)

    # --- scorelines / extremes ---
    ins["top_scorelines"] = m.scoreline.value_counts().head(8).to_dict()
    big = m.reindex(m.goal_diff_home.abs().sort_values(ascending=False).index).head(5)
    ins["biggest_wins"] = [
        {"date": str(r.date.date()), "match": f"{r.home_team} {r.scoreline} {r.away_team}",
         "season": r.season} for r in big.itertuples()]

    # --- referee / stadium (only where sample is meaningful) ---
    ref = m.dropna(subset=["referee"]).groupby("referee").agg(
        matches=("match_id", "count"), gpm=("total_goals", "mean"),
        home_win_pct=("outcome", lambda s: (s == "H").mean() * 100))
    ref = ref[ref.matches >= 50].sort_values("gpm", ascending=False)
    ins["referees_50plus"] = ref.round(2).reset_index().to_dict("records")
    stad = m.dropna(subset=["stadium"]).groupby("stadium").agg(
        matches=("match_id", "count"), gpm=("total_goals", "mean"),
        home_win_pct=("outcome", lambda s: (s == "H").mean() * 100))
    stad = stad[stad.matches >= 100].sort_values("home_win_pct", ascending=False)
    ins["stadiums_100plus"] = stad.round(2).reset_index().to_dict("records")

    (ROOT / "reports" / "insights.json").write_text(json.dumps(ins, indent=2, default=str))

    # ================= charts =================
    # 1 goals per match trend
    fig, ax = plt.subplots(figsize=(10, 4.6))
    ax.plot(season.index, season.gpm, color=NAVY, lw=2.5, marker="o", mfc=GOLD, ms=7)
    ax.axhline(ins["goals_per_match"], color=RED, ls="--", lw=1.2,
               label=f"10-season average ({ins['goals_per_match']:.2f})")
    for x, y in zip(season.index, season.gpm):
        ax.annotate(f"{y:.2f}", (x, y), textcoords="offset points", xytext=(0, 9),
                    ha="center", fontsize=9, color=NAVY)
    ax.set_title("Goals per match by season (2024-25 partial)")
    ax.set_ylabel("Goals per match"); ax.tick_params(axis="x", rotation=35); ax.legend(frameon=False)
    save(fig, "01_goals_per_match_trend.png")

    # 2 outcome split
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    vals = [ins["outcome_pct"][k] for k in "HDA"]
    bars = ax.bar(["Home win", "Draw", "Away win"], vals, color=[NAVY, GREY, GOLD], width=.58)
    ax.bar_label(bars, fmt="%.1f%%", padding=4, fontweight="bold", color=NAVY)
    ax.set_ylim(0, max(vals) * 1.18); ax.set_ylabel("% of matches")
    ax.set_title(f"Home advantage is real but modest (n={ins['matches']:,})")
    save(fig, "02_outcome_split.png")

    # 3 outcome by season stacked
    s2 = (m.groupby(["season", "outcome"]).size().unstack(fill_value=0)
          .reindex(columns=["H", "D", "A"]))
    s2 = s2.div(s2.sum(axis=1), axis=0) * 100
    fig, ax = plt.subplots(figsize=(10, 4.8))
    bottom = np.zeros(len(s2))
    for col, lab, c in [("H", "Home win", NAVY), ("D", "Draw", GREY), ("A", "Away win", GOLD)]:
        ax.bar(s2.index, s2[col], bottom=bottom, label=lab, color=c)
        bottom += s2[col].values
    ax.set_ylabel("% of matches"); ax.set_title("Result mix by season")
    ax.tick_params(axis="x", rotation=35); ax.legend(frameon=False, ncol=3)
    save(fig, "03_outcome_by_season.png")

    # 4 PPG all-time (regulars)
    top = regulars.sort_values("ppg")
    fig, ax = plt.subplots(figsize=(9, 6))
    bars = ax.barh(top.index, top.ppg, color=[GOLD if t in ("Ahly SC", "Zamalek") else NAVY
                                              for t in top.index])
    ax.bar_label(bars, fmt="%.2f", padding=4, fontsize=9)
    ax.set_xlabel("Points per game (teams with 150+ matches)")
    ax.set_title("All-time efficiency: points per game, 2015-2025")
    save(fig, "04_ppg_all_time.png")

    # 5 attack vs defence scatter
    fig, ax = plt.subplots(figsize=(9, 6))
    ax.scatter(regulars.gf_per_match, regulars.ga_per_match, s=90, color=TEAL,
               edgecolor=NAVY, zorder=3)
    for t, r in regulars.iterrows():
        ax.annotate(t, (r.gf_per_match, r.ga_per_match), fontsize=8.5,
                    xytext=(5, 5), textcoords="offset points")
    ax.axvline(regulars.gf_per_match.mean(), color=GREY, ls="--", lw=1)
    ax.axhline(regulars.ga_per_match.mean(), color=GREY, ls="--", lw=1)
    ax.set_xlabel("Goals scored per match ->"); ax.set_ylabel("<- Goals conceded per match")
    ax.set_title("Attack vs defence (bottom-right is elite)")
    save(fig, "05_attack_vs_defence.png")

    # 6 top scorers
    fig, ax = plt.subplots(figsize=(9, 5.4))
    s = scorers.head(10).iloc[::-1]
    bars = ax.barh(s.index, s.values, color=NAVY); ax.bar_label(bars, padding=4)
    ax.set_xlabel("Goals (excl. own goals)"); ax.set_title("Top scorers, 2015-2025")
    save(fig, "06_top_scorers.png")

    # 7 top assists
    fig, ax = plt.subplots(figsize=(9, 5.4))
    s = assists.head(10).iloc[::-1]
    bars = ax.barh(s.index, s.values, color=TEAL); ax.bar_label(bars, padding=4)
    ax.set_xlabel("Assists recorded"); ax.set_title("Top assist providers, 2015-2025")
    save(fig, "07_top_assists.png")

    # 8 scoreline heatmap-ish bar
    fig, ax = plt.subplots(figsize=(9, 4.8))
    s = m.scoreline.value_counts().head(10)
    bars = ax.bar(s.index, s.values, color=GOLD, edgecolor=NAVY)
    ax.bar_label(bars, padding=3, fontsize=9)
    ax.set_ylabel("Matches"); ax.set_xlabel("Scoreline (home-away)")
    ax.set_title("Most common scorelines")
    save(fig, "08_common_scorelines.png")

    # 9 goals distribution
    fig, ax = plt.subplots(figsize=(9, 4.8))
    dist = m.total_goals.value_counts().sort_index()
    bars = ax.bar(dist.index, dist.values, color=NAVY)
    ax.bar_label(bars, padding=3, fontsize=9)
    ax.set_xlabel("Total goals in match"); ax.set_ylabel("Matches")
    ax.set_title("How open is an Egyptian Premier League match?")
    save(fig, "09_goals_distribution.png")

    # 10 home vs away goals by season
    ha = m.groupby("season")[["home_goals", "away_goals"]].mean()
    fig, ax = plt.subplots(figsize=(10, 4.8))
    x = np.arange(len(ha)); w = .38
    ax.bar(x - w/2, ha.home_goals, w, label="Home goals / match", color=NAVY)
    ax.bar(x + w/2, ha.away_goals, w, label="Away goals / match", color=GOLD)
    ax.set_xticks(x, ha.index, rotation=35); ax.legend(frameon=False)
    ax.set_ylabel("Goals per match"); ax.set_title("Home teams outscore visitors every season")
    save(fig, "10_home_vs_away_goals.png")

    print(json.dumps({k: ins[k] for k in
          ["matches", "goals", "goals_per_match", "outcome_pct", "top_scorers",
           "penalty_share_pct", "points_leader_by_season"]}, indent=2, default=str))


if __name__ == "__main__":
    main()
