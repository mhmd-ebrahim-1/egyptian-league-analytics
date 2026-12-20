# Power BI Build Guide — Egyptian Premier League Analytics

Click-by-click instructions to build `EgyptianPremierLeague.pbix` in
**Power BI Desktop**. All source files are in this `powerbi/` folder.
Estimated build time: 35–50 minutes. Page size for every page:
**View → Page view → 16:9** (1280 × 720).

---

## 0. Import the data

1. Open Power BI Desktop → **Get data → Text/CSV**.
2. Import these 9 files one by one (for each: select file → **Load**;
   do not use Transform unless a column type is wrong):
   `fact_matches.csv`, `fact_team_match.csv`, `fact_goals.csv`,
   `dim_team.csv`, `dim_season.csv`, `dim_date.csv`,
   `dim_referee.csv`, `dim_stadium.csv`, `predictions.csv`.
3. In **Data view**, spot-check types: every `*_key`, `match_id`, goals and
   points column = Whole Number; `date` = Date; `prob_*` = Decimal.
   Fix via **Column tools → Data type** if needed.

## 1. Relationships (Model view)

Create these relationships (drag the key column from the fact table onto the
dimension key). All are **Many-to-one**, single cross-filter direction
(dimension → fact):

| From (fact) | To (dimension) |
|---|---|
| fact_matches[season_key] | dim_season[season_key] |
| fact_matches[date_key] | dim_date[date_key] |
| fact_matches[home_team_key] | dim_team[team_key] |
| fact_matches[referee_key] | dim_referee[referee_key] |
| fact_matches[stadium_key] | dim_stadium[stadium_key] |
| fact_team_match[team_key] | dim_team[team_key] |
| fact_team_match[season_key] | dim_season[season_key] |
| fact_team_match[date_key] | dim_date[date_key] |
| fact_goals[season_key] | dim_season[season_key] |
| fact_goals[date_key] | dim_date[date_key] |
| fact_goals[team_scored_key] | dim_team[team_key] |

Notes:
- `fact_matches[away_team_key]` and `fact_team_match[opponent_key]` stay
  **inactive** (Power BI allows one active path to dim_team). Team pages use
  `fact_team_match`, so this is by design.
- `predictions` needs no relationships (standalone model page).
- Select `dim_date` → **Table tools → Mark as date table** → column `date`.
- Hide all `*_key` columns in fact tables (right-click column → Hide in
  report view) to keep the field list clean.

## 2. Theme + measures

1. **View → Themes → Browse for themes** → select `theme.json`.
2. **Home → Enter Data** → name the table `_Measures` → Load. Then in
   Data view delete its default `Column1`.
3. Open `measures.dax`. For **each** measure: **Modeling → New Measure**,
   paste the line, press Enter. Apply the format hint in the comment
   (Measure tools → Format: Whole number / Decimal 0.00 / Percentage).
4. Sanity check with a temporary card: `Matches` must read **2,907**,
   `Total Goals` **6,645**, `Goals per Match` **2.29**, `Home Win %`
   **36.5%**. If not, a relationship or type is wrong — fix before building.

## 3. Page 1 — Overview

Title textbox (Insert → Text box): **"Egyptian Premier League — 10 Seasons
in Numbers"**, Segoe UI Semibold 24, gold `#C9A227`. Subtitle 11pt grey:
"2,907 matches · 2015-16 to 2024-25 (partial) · Source: Kaggle".

Slicers (top-right, style = Dropdown): `dim_season[season]`.
Set **Format → Slicer settings → Selection → Single select OFF** so users
can pick several seasons; enable "Select all".

KPI cards (row of 6, each a Card visual with one measure):
`Matches` · `Total Goals` · `Goals per Match` · `Home Win %` ·
`Draw %` · `Both Scored %`.

Visuals:
1. **Line chart** — "Goals per match by season": X = `dim_season[season]`
   (sort by `season_start_year`: select column → Column tools →
   Sort by column), Y = `Goals per Match`. Markers ON, data labels ON.
2. **Clustered column** — "Home vs away goals": X = season,
   Y = `Avg Home Goals` and `Avg Away Goals`.
3. **Donut chart** — "Result mix": values `Home Win %`, `Draw %`,
   `Away Win %` (add all three as Values, no legend field). Data labels =
   Percent of total OFF; show category + value.
4. **Bar chart** — "Most common scorelines": Y = `fact_matches[scoreline]`,
   X = `Matches`; visual filter **Top N = 8 by Matches**.
5. **Table** — "Season summary": season, Matches, Total Goals,
   Goals per Match, Home Win %, Draw %. Sort by season ascending.

## 4. Page 2 — Teams

Slicers: `dim_season[season]` (dropdown), `dim_team[team]` (dropdown).
⚠️ The team slicer filters `fact_team_match` via team_key — correct.
Do not put a team slicer on Page 1 (it would only filter home teams there).

KPI cards: `Points`, `PPG`, `Win %`, `Clean Sheet %`, `Home PPG`, `Away PPG`
(meaningful once a team is selected; blank/all-teams otherwise is fine).

Visuals:
1. **Table (league table)** — `dim_team[team]`, Played, Wins, Draws, Losses,
   Goals For, Goals Against, Goal Difference, Points, PPG.
   Sort by Points desc. Conditional formatting on PPG:
   Format → Cell elements → Background color → gradient navy→gold.
   Add visual filter: `Played` is greater than 0.
2. **Bar chart** — "Points per game (all-time)": Y = team, X = PPG,
   filter Top N = 10 by PPG. Data labels ON (2 decimals).
3. **Scatter chart** — "Attack vs defence": X = `GF per Match`,
   Y = `GA per Match`, Details = `dim_team[team]`, Size = `Played`.
   Reverse the Y axis (Format → Y-axis → Invert range ON) so elite teams
   sit top-right.
4. **Clustered column** — "Home vs away PPG": X = team (Top 8 by Points),
   Y = `Home PPG`, `Away PPG`.

## 5. Page 3 — Players & Goals

Slicers: `dim_season[season]`, `dim_team[team]` (filters goals by scoring team).

KPI cards: `Goal Events`, `Penalty Goals`, `Penalty Share %`, `Own Goals`,
`Top Scorer Name` (card), `Top Scorer Goals`.

Visuals:
1. **Bar chart** — "Top scorers": Y = `fact_goals[scorer]`, X = `Goal Events`,
   visual filters: Top N = 10 by Goal Events **and** `is_own_goal` = 0.
   Data labels ON.
2. **Bar chart** — "Top assist providers": Y = `fact_goals[assist]`,
   X = `Goal Events`, filters: Top N = 10, `assist` is not blank.
3. **Donut chart** — "How goals are scored": values `Penalty Goals` and a
   quick measure `Open Play Goals = [Goal Events] - [Penalty Goals] - [Own Goals]`
   plus `Own Goals`.
4. **Column chart** — "Goals by season": X = season, Y = `Goal Events`,
   with `Penalty Goals` as a second series.
5. **Table** — "Referees (50+ matches)": `dim_referee[referee]`, Matches,
   Goals per Match, Home Win %. Visual filter: Matches ≥ 50
   (Filter type: Advanced, is greater than or equal to 50).
   Add a small textbox note: "Referee/stadium splits are descriptive,
   not causal — fixture difficulty is not controlled."

## 6. Page 4 — Match Predictor (Model)

Textbox header: "Predicting H / D / A — Logistic Regression, tested on
2024-25". Note textbox: "Trained on 2015-16 → 2022-23, validated on
2023-24, tested on the partial 2024-25 season (153 matches). Features use
only pre-match information: Elo, rolling form, season PPG, head-to-head,
rest days. Football is noisy: ~41% accuracy vs 37% for always picking Home,
and log loss 1.03 vs 1.10 for class priors — the probabilities are the
product, not the pick."

KPI cards: `Model Accuracy`, `Avg Prob Home`, `Avg Prob Draw`, `Avg Prob Away`.

Visuals:
1. **Matrix** — confusion matrix: Rows = `predictions[outcome]`,
   Columns = `predictions[predicted]`, Values = Count of `match_id`.
   Conditional formatting background gradient on values.
2. **Table** — match-by-match: date, home_team, away_team, outcome,
   predicted, prob_H, prob_D, prob_A. Sort by date. Format prob_* as %.
3. **Bar chart** — "Predicted vs actual outcomes": X = `predictions[predicted]`
   count vs a second series from `predictions[outcome]` count
   (use two bar visuals side by side if a combined series is awkward).

## 7. Polish & save

1. Rename pages: **Overview / Teams / Players & Goals / Match Predictor**.
2. On each page: **Format → Canvas background** stays theme navy; align
   visuals with **Format → Align → Distribute horizontally**.
3. Check every visual has a clear title (Format → Title, or the theme
   default + field names renamed via double-click in the field well).
4. **File → Save As** → `EgyptianPremierLeague.pbix` in this `powerbi/`
   folder. Then **File → Export → Export to PDF** for a shareable copy.
5. Final QA: clear all slicers; Overview cards must show 2,907 / 6,645 /
   2.29 / 36.5% / 32.7% / 47.2%. Teams page with no season filter:
   Ahly SC on top with 770 points, PPG 2.38. Players page top scorer:
   Hossam Hassan, 77.
