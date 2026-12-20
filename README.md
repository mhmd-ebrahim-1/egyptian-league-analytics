# Egyptian Premier League Analytics ⚽

**Ten seasons of Egyptian football, end to end:** raw match, goal and
referee data → a tested cleaning pipeline → exploratory analysis with
publication-style charts → a leakage-free match-outcome model → a Power BI
star schema with DAX measures and a click-by-click dashboard build guide.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-2.x-150458?logo=pandas&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.x-F7931E?logo=scikitlearn&logoColor=white)
![Power BI](https://img.shields.io/badge/Power%20BI-DAX-F2C811?logo=powerbi&logoColor=black)

## The data

Source: [10 Seasons Egyptian League](https://www.kaggle.com/datasets/ahmedaelgohary/10-seasons-egyptian-league)
(Kaggle, by Ahmed A. Elgohary) — every Egyptian Premier League match from
**2015-16 to 2024-25**, with goal events (scorer, assist, penalty, own goal)
and referee/stadium per match.

| Table | Rows | Notes |
|---|---|---|
| Matches | 2,907 | 306 per full season; 2024-25 is partial (153, to 5 Mar 2025) |
| Goal events | 6,635 | 10 goals in results have no goal-event row (documented in QA) |
| Teams | 35 | Future FC / Modern Future canonicalised to Modern Sport |

Data-quality checks run in the pipeline: scoreline parsing cross-checked
against provided goal columns, duplicate keys rejected, missingness
reported (referee 2.1%, stadium 0.8%, assist 25.1% — assists are simply not
recorded for penalties and solo goals). See `data/processed/qa_report.json`.

## Key insights

- **Home advantage is real but modest:** home teams win **36.5%**, draws
  **32.7%**, away wins **30.8%**. Home sides score 1.21 goals/match vs 1.08
  for visitors.
- **The league averages 2.29 goals per match.** The most open season was
  2020-21 (2.50); the tightest full season was 2022-23 (2.15). Both teams
  score in 47.2% of matches; 12.3% finish 0-0.
- **1-1 is the signature scoreline** (412 matches), ahead of 0-0 (358) and
  1-0 (323).
- **Al Ahly are in a league of their own:** 2.38 points per game over the
  decade, best attack (1.96 GF/match) *and* best defence (0.57 GA/match)
  among regulars, 234 wins in 323 matches, and the points leader in 7 of
  the 9 completed seasons (Zamalek took 2020-21 and 2021-22). Pyramids
  (2.06 PPG) sit second, ahead of Zamalek (2.00).
- **Top scorer of the decade: Hossam Hassan (77 goals)**, just ahead of
  Abdallah El Said (76) — who also leads assists with 64, the decade's best
  combined output.
- **Penalties matter:** 1,007 penalty goals = **15.2%** of all goal events.
  Own goals add another 160 (2.4%).
- **Venue effects are mostly team effects:** home win rate at Cairo
  International Stadium is 52.3% and 30 June Stadium 54.9% — because Ahly
  and Zamalek play there — vs 24.6% at El Max. Referee goals-per-match
  ranges 2.05–2.56 among officials with 50+ matches; descriptive only, not
  causal.

![Goals per match trend](reports/figures/01_goals_per_match_trend.png)
![Attack vs defence](reports/figures/05_attack_vs_defence.png)

## Match-outcome model

Predicting **Home / Draw / Away** using **only pre-match information**:
sequential Elo ratings, last-5 form, home/away split form, season-to-date
PPG and goal rates, head-to-head history, and rest days. Features are built
in chronological order with state updated *after* each match is featurised,
so there is no leakage.

**Time-based evaluation** — train 2015-16 → 2022-23 (2,330 matches),
validate 2023-24 (297), test on the partial 2024-25 (153):

| Model | Validation acc | Validation log loss | Test acc | Test log loss |
|---|---|---|---|---|
| **Logistic Regression** | **50.2%** | **0.990** | 40.5% | **1.033** |
| Random Forest | 48.5% | 0.992 | 38.6% | 1.026 |
| Hist Gradient Boosting | 43.4% | 1.088 | 43.8% | 1.065 |
| Baseline: always Home | — | — | 37.3% | — |
| Baseline: class priors | — | — | 37.3% | 1.097 |

Honest read: football outcomes are noisy and draws are hard. The model's
value is in **calibrated probabilities** (log loss clearly beats the priors
baseline), not in picking winners. Elo difference is the single most
important feature, followed by season PPG difference.

![Confusion matrix](reports/figures/11_confusion_matrix.png)
![Feature importance](reports/figures/12_feature_importance.png)

## Power BI dashboard

`powerbi/` contains everything needed to build the dashboard in Power BI
Desktop:

- **Star schema CSVs** — `fact_matches`, `fact_team_match`, `fact_goals`,
  `dim_team`, `dim_season`, `dim_date`, `dim_referee`, `dim_stadium`,
  plus `predictions` for the model page
- **`measures.dax`** — 35+ measures (PPG, clean-sheet %, home/away splits,
  top-scorer logic, model accuracy…)
- **`theme.json`** — "Midnight Gold" dark theme matching the charts
- **`POWERBI_BUILD_GUIDE.md`** — click-by-click build for 4 pages:
  **Overview · Teams · Players & Goals · Match Predictor**, with exact
  visuals, fields, filters and QA checkpoints (e.g. Overview must read
  2,907 matches / 6,645 goals / 2.29 goals per match)
- **`model.tmdl`** — full semantic model (10 tables, 40 measures,
  13 relationships) ready to apply in Power BI Desktop's TMDL View
- **`generate_pbir.py` + `pbir_pages/`** — programmatic PBIR report
  generation: the 4 dashboard pages as version-controlled JSON,
  validated with 0 errors and QA-checked in Power BI Desktop
  (Matches 2,907 · Total Goals 6,645 · Goals/Match 2.29 ·
  Home Win 36.5% · Ahly SC 770 pts, PPG 2.38 · top scorer
  Hossam Hassan, 77)

An interactive single-file HTML version of the dashboard (season/team
filters, sortable league table, model page) is in
[`dashboard/index.html`](dashboard/index.html) — open it in any browser,
no server needed.

## Chart gallery

![Outcome split](reports/figures/02_outcome_split.png)
![Points per game, all time](reports/figures/04_ppg_all_time.png)
![Top scorers](reports/figures/06_top_scorers.png)
![Common scorelines](reports/figures/08_common_scorelines.png)

## How to run

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python src/01_clean.py           # raw -> data/processed + QA report
python src/02_eda.py             # insights.json + 12 charts
python src/03_features.py        # leakage-free pre-match features
python src/04_model.py           # train / validate / test, save model
python src/05_powerbi_export.py  # star-schema CSVs for Power BI
```

## Repo structure

```
egyptian-league-analytics/
├── data/
│   ├── raw/                  # Kaggle download (results, goals, referee/stadium)
│   └── processed/            # matches, goals, team_match, features, predictions, QA
├── src/
│   ├── 01_clean.py           # cleaning + joins + QA checks
│   ├── 02_eda.py             # insights + charts
│   ├── 03_features.py        # Elo, rolling form, H2H (no leakage)
│   ├── 04_model.py           # LR vs RF vs HGB, time-based split
│   └── 05_powerbi_export.py  # star schema export
├── reports/
│   ├── insights.json         # every number quoted in this README
│   └── figures/              # 12 charts
├── models/                   # best_model.pkl + metrics.json
├── powerbi/                  # CSVs, measures.dax, theme.json, TMDL model, PBIR pages
├── dashboard/                # interactive single-file HTML dashboard
└── docs/                     # LinkedIn post draft
```

## Limitations

- 2024-25 is a partial season in the source (153 of 306 matches).
- 10 goals appear in results but have no goal-event row; player totals may
  undercount by at most that margin.
- No lineups, xG, or player-appearance data — the model uses team-level
  form only, which caps achievable accuracy.
- Referee/stadium splits are descriptive; fixture difficulty is not
  controlled.

---

Built by **Mohamed Ebrahim** — Data Analyst & BI · Python, SQL, Power BI.
