#!/usr/bin/env python3
"""Generate PBIR report pages for Egyptian Premier League Analytics.

Outputs pbir_pages/ next to this script:
  pages.json + 4 page folders, each page.json + visuals/<name>/visual.json

Install: close Power BI Desktop, replace the contents of
  EgyptianPremierLeague.Report/definition/pages/
with the contents of pbir_pages/, reopen EgyptianPremierLeague.pbip.
"""
import json
import shutil
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT = BASE / "pbir_pages"

PAGE_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.4.0/schema.json"
PAGES_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json"
VISUAL_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.16.0/schema.json"

MEASURES = {
    "Matches", "Total Goals", "Goals per Match", "Home Goals", "Away Goals",
    "Home Win %", "Draw %", "Away Win %", "Both Scored %", "Goalless %",
    "Avg Home Goals", "Avg Away Goals", "Played", "Wins", "Draws", "Losses",
    "Points", "PPG", "Goals For", "Goals Against", "Goal Difference",
    "GF per Match", "GA per Match", "Clean Sheets", "Clean Sheet %", "Win %",
    "Home PPG", "Away PPG", "League Rank", "Goal Events", "Penalty Goals",
    "Penalty Share %", "Own Goals", "Top Scorer Goals", "Top Scorer Name",
    "Assists Recorded", "Model Accuracy", "Avg Prob Home", "Avg Prob Draw",
    "Avg Prob Away",
}
COLUMNS = {
    ("dim_season", "season"), ("dim_team", "team"), ("dim_referee", "referee"),
    ("fact_matches", "scoreline"), ("fact_goals", "scorer"),
    ("fact_goals", "assist"), ("predictions", "date"),
    ("predictions", "home_team"), ("predictions", "away_team"),
    ("predictions", "outcome"), ("predictions", "predicted"),
    ("predictions", "prob_H"), ("predictions", "prob_D"),
    ("predictions", "prob_A"), ("predictions", "match_id"),
}

_z = [0]


def measure(name, display=None):
    assert name in MEASURES, f"unknown measure {name}"
    p = {
        "field": {"Measure": {
            "Expression": {"SourceRef": {"Entity": "_Measures"}},
            "Property": name,
        }},
        "queryRef": f"_Measures.{name}",
        "nativeQueryRef": name,
    }
    if display:
        p["displayName"] = display
    return p


def column(entity, prop, display=None, active=False):
    assert (entity, prop) in COLUMNS, f"unknown column {entity}.{prop}"
    p = {
        "field": {"Column": {
            "Expression": {"SourceRef": {"Entity": entity}},
            "Property": prop,
        }},
        "queryRef": f"{entity}.{prop}",
        "nativeQueryRef": prop,
    }
    if display:
        p["displayName"] = display
    if active:
        p["active"] = True
    return p


def count_column(entity, prop, display):
    """Aggregation Function 5 = count of non-null values (semanticQuery schema)."""
    assert (entity, prop) in COLUMNS
    return {
        "field": {"Aggregation": {
            "Expression": {"Column": {
                "Expression": {"SourceRef": {"Entity": entity}},
                "Property": prop,
            }},
            "Function": 5,
        }},
        "queryRef": f"CountNonNull({entity}.{prop})",
        "nativeQueryRef": display,
        "displayName": display,
    }


def sort_by(proj, direction="Ascending"):
    return {"sortDefinition": {
        "sort": [{"field": proj["field"], "direction": direction}],
        "isDefaultSort": True,
    }}


def lit(value):
    return {"expr": {"Literal": {"Value": value}}}


def data_labels(size="10D"):
    # Verified shape: objects.labels {show, labelDisplayUnits, fontSize}
    # (visual-generator reference; 1D = no display-unit scaling).
    return [{"properties": {
        "show": lit("true"),
        "labelDisplayUnits": lit("1D"),
        "fontSize": lit(size),
    }}]


def legend_right():
    # legend.position enum "RightCenter" verified from theme visualStyles.
    return [{"properties": {
        "show": lit("true"),
        "position": lit("'RightCenter'"),
        "fontSize": lit("11D"),
    }}]


def visual(name, vtype, x, y, w, h, roles=None, title=None, sort=None, objects=None):
    _z[0] += 1000
    v = {"visualType": vtype, "drillFilterOtherVisuals": True}
    if roles:
        q = {"queryState": {
            role: {"projections": projs} for role, projs in roles.items()
        }}
        if sort:
            q.update(sort)
        v["query"] = q
    if objects:
        v["objects"] = objects
    # subTitle off: Desktop auto-generates a grey redundant subtitle
    # (e.g. "Goals per Match by season") under every titled visual.
    title_props = {"show": lit("true" if title else "false")}
    if title:
        title_props["text"] = lit(f"'{title}'")
    v["visualContainerObjects"] = {
        "title": [{"properties": title_props}],
        "subTitle": [{"properties": {"show": lit("false")}}],
    }
    return {
        "$schema": VISUAL_SCHEMA,
        "name": name,
        "position": {"x": x, "y": y, "z": _z[0], "width": w, "height": h,
                     "tabOrder": _z[0]},
        "visual": v,
    }


def textbox(name, x, y, w, h, text, size="24pt", color="#C9A227", bold=True):
    style = {"fontSize": size, "color": color}
    if bold:
        style["fontWeight"] = "bold"
    objects = {"general": [{"properties": {"paragraphs": [
        {"textRuns": [{"value": text, "textStyle": style}]}
    ]}}]}
    return visual(name, "textbox", x, y, w, h, objects=objects)


def card(name, measure_name, x, y, w=196, h=84):
    # Legacy "card" (role Values): labelDisplayUnits 1D stops 2,907 -> "3K";
    # categoryLabels off removes the duplicate small measure name under the
    # container title. Both shapes verified from public PBIR templates.
    objects = {
        "labels": [{"properties": {
            "labelDisplayUnits": lit("1D"),
            "fontSize": lit("28D"),
        }}],
        "categoryLabels": [{"properties": {"show": lit("false")}}],
    }
    return visual(name, "card", x, y, w, h,
                  roles={"Values": [measure(measure_name)]},
                  title=measure_name, objects=objects)


def card_row(prefix, measure_names, y=104, x0=20, total_w=1240, h=84):
    n = len(measure_names)
    gap = 10
    w = (total_w - gap * (n - 1)) // n
    return [
        card(f"{prefix}_card_{i}", m, x0 + i * (w + gap), y, w, h)
        for i, m in enumerate(measure_names)
    ]


def slicer(name, entity, prop, x, y, w, title):
    # Dropdown mode lives in objects.data (not general); singleSelect false
    # = multi-select; header carries the label instead of a container
    # title; height 80 (>=76 or header/selector clips).
    objects = {
        "data": [{"properties": {
            "mode": lit("'Dropdown'"),
            "canSelectAll": lit("true"),
        }}],
        "selection": [{"properties": {"singleSelect": lit("false")}}],
        "header": [{"properties": {
            "show": lit("true"),
            "text": lit(f"'{title}'"),
        }}],
    }
    return visual(name, "slicer", x, y, w, 80,
                  roles={"Values": [column(entity, prop)]}, objects=objects)


SEASON = lambda: column("dim_season", "season", active=True)  # noqa: E731
TEAM = lambda: column("dim_team", "team", active=True)  # noqa: E731


def overview():
    vs = [
        textbox("ov_title", 20, 24, 940, 56,
                "Egyptian Premier League — 10 Seasons in Numbers"),
        slicer("ov_slicer_season", "dim_season", "season", 972, 12, 288, "Season"),
    ]
    vs += card_row("ov", ["Matches", "Total Goals", "Goals per Match",
                          "Home Win %", "Draw %", "Both Scored %"])
    vs += [
        visual("ov_line_gpm", "lineChart", 20, 200, 406, 256,
               roles={"Category": [SEASON()], "Y": [measure("Goals per Match")]},
               title="Goals per match by season",
               sort=sort_by(column("dim_season", "season")),
               objects={
                   # lineStyles without selector or Desktop draws bare line
                   "lineStyles": [{"properties": {
                       "showMarker": lit("true"),
                       "strokeWidth": lit("3D"),
                       "markerShape": lit("'circle'"),
                   }}],
                   "labels": data_labels("9D"),
               }),
        visual("ov_col_home_away", "clusteredColumnChart", 438, 200, 406, 256,
               roles={"Category": [SEASON()],
                      "Y": [measure("Avg Home Goals"), measure("Avg Away Goals")]},
               title="Home vs away goals",
               sort=sort_by(column("dim_season", "season")),
               objects={"labels": data_labels("9D")}),
        visual("ov_donut_result", "donutChart", 856, 200, 404, 256,
               roles={"Y": [measure("Home Win %"), measure("Draw %"),
                            measure("Away Win %")]},
               title="Result mix",
               objects={"legend": legend_right(),
                        "labels": data_labels("11D")}),
        visual("ov_bar_scorelines", "clusteredBarChart", 20, 468, 406, 232,
               roles={"Category": [column("fact_matches", "scoreline", active=True)],
                      "Y": [measure("Matches")]},
               title="Most common scorelines",
               sort=sort_by(measure("Matches"), "Descending"),
               objects={"labels": data_labels()}),
        visual("ov_table_season", "tableEx", 438, 468, 822, 232,
               roles={"Values": [
                   column("dim_season", "season", "Season"),
                   measure("Matches"), measure("Total Goals"),
                   measure("Goals per Match"), measure("Home Win %"),
                   measure("Draw %"),
               ]},
               title="Season summary",
               sort=sort_by(column("dim_season", "season"))),
    ]
    return vs


def teams():
    vs = [
        textbox("tm_title", 20, 24, 740, 56, "Teams — All-Time League Table"),
        slicer("tm_slicer_season", "dim_season", "season", 772, 12, 232, "Season"),
        slicer("tm_slicer_team", "dim_team", "team", 1016, 12, 244, "Team"),
    ]
    vs += card_row("tm", ["Points", "PPG", "Win %", "Clean Sheet %",
                          "Home PPG", "Away PPG"])
    vs += [
        visual("tm_table_league", "tableEx", 20, 200, 614, 256,
               roles={"Values": [
                   column("dim_team", "team", "Team"),
                   measure("Played"), measure("Wins"), measure("Draws"),
                   measure("Losses"), measure("Goals For"),
                   measure("Goals Against"), measure("Goal Difference"),
                   measure("Points"), measure("PPG"),
               ]},
               title="League table (all-time)",
               sort=sort_by(measure("Points"), "Descending")),
        visual("tm_bar_ppg", "clusteredBarChart", 646, 200, 614, 256,
               roles={"Category": [TEAM()], "Y": [measure("PPG")]},
               title="Points per game (all-time)",
               sort=sort_by(measure("PPG"), "Descending"),
               objects={"labels": data_labels("9D")}),
        visual("tm_scatter_attack_defence", "scatterChart", 20, 468, 614, 232,
               roles={"Category": [TEAM()], "X": [measure("GF per Match")],
                      "Y": [measure("GA per Match")], "Size": [measure("Played")]},
               title="Attack vs defence"),
        visual("tm_col_home_away_ppg", "clusteredColumnChart", 646, 468, 614, 232,
               roles={"Category": [TEAM()],
                      "Y": [measure("Home PPG"), measure("Away PPG")]},
               title="Home vs away PPG",
               sort=sort_by(measure("Points"), "Descending")),
    ]
    return vs


def players():
    vs = [
        textbox("pl_title", 20, 24, 740, 56, "Players & Goals"),
        slicer("pl_slicer_season", "dim_season", "season", 772, 12, 232, "Season"),
        slicer("pl_slicer_team", "dim_team", "team", 1016, 12, 244, "Team"),
    ]
    vs += card_row("pl", ["Goal Events", "Penalty Goals", "Penalty Share %",
                          "Own Goals", "Top Scorer Name", "Top Scorer Goals"])
    vs += [
        visual("pl_bar_scorers", "clusteredBarChart", 20, 200, 406, 256,
               roles={"Category": [column("fact_goals", "scorer", active=True)],
                      "Y": [measure("Goal Events")]},
               title="Top scorers",
               sort=sort_by(measure("Goal Events"), "Descending"),
               objects={"labels": data_labels()}),
        visual("pl_bar_assists", "clusteredBarChart", 438, 200, 406, 256,
               roles={"Category": [column("fact_goals", "assist", active=True)],
                      "Y": [measure("Goal Events")]},
               title="Top assist providers",
               sort=sort_by(measure("Goal Events"), "Descending"),
               objects={"labels": data_labels()}),
        visual("pl_donut_goal_types", "donutChart", 856, 200, 404, 256,
               roles={"Y": [measure("Penalty Goals"), measure("Own Goals")]},
               title="Penalty vs own goals (rest = open play)",
               objects={
                   "legend": legend_right(),
                   # labelStyle value verified from theme visualStyles
                   "labels": [{"properties": {
                       "show": lit("true"),
                       "labelStyle": lit("'Data value, percent of total'"),
                       "labelDisplayUnits": lit("1D"),
                       "fontSize": lit("11D"),
                   }}],
               }),
        visual("pl_col_goals_season", "clusteredColumnChart", 20, 468, 614, 204,
               roles={"Category": [SEASON()],
                      "Y": [measure("Goal Events"), measure("Penalty Goals")]},
               title="Goals by season",
               sort=sort_by(column("dim_season", "season")),
               objects={"labels": data_labels("9D")}),
        visual("pl_table_referees", "tableEx", 646, 468, 614, 204,
               roles={"Values": [
                   column("dim_referee", "referee", "Referee"),
                   measure("Matches"), measure("Goals per Match"),
                   measure("Home Win %"),
               ]},
               title="Referees",
               sort=sort_by(measure("Matches"), "Descending")),
        textbox("pl_note", 20, 680, 1240, 24,
                "Referee/stadium splits are descriptive, not causal — "
                "fixture difficulty is not controlled.",
                size="11pt", color="#9AA5B1", bold=False),
    ]
    return vs


def predictor():
    vs = [
        textbox("pr_title", 20, 12, 1240, 44,
                "Predicting H / D / A — Logistic Regression, tested on 2024-25"),
        textbox("pr_note", 20, 60, 1240, 52,
                "Trained on 2015-16 to 2022-23, validated on 2023-24, tested on "
                "the partial 2024-25 season (153 matches). Features use only "
                "pre-match information: Elo, rolling form, season PPG, "
                "head-to-head, rest days. Football is noisy: ~41% accuracy vs "
                "37% for always picking Home, log loss 1.03 vs 1.10 for class "
                "priors — the probabilities are the product, not the pick.",
                size="11pt", color="#9AA5B1", bold=False),
    ]
    vs += card_row("pr", ["Model Accuracy", "Avg Prob Home", "Avg Prob Draw",
                          "Avg Prob Away"], y=124)
    vs += [
        visual("pr_matrix_confusion", "pivotTable", 20, 220, 392, 308,
               roles={
                   "Rows": [column("predictions", "outcome", "Actual", active=True)],
                   "Columns": [column("predictions", "predicted", "Predicted",
                                      active=True)],
                   "Values": [count_column("predictions", "match_id", "Matches")],
               },
               title="Confusion matrix"),
        visual("pr_bar_predicted", "clusteredColumnChart", 424, 220, 406, 308,
               roles={"Category": [column("predictions", "predicted", active=True)],
                      "Y": [count_column("predictions", "match_id", "Matches")]},
               title="Predicted outcomes",
               objects={"labels": data_labels()}),
        visual("pr_bar_actual", "clusteredColumnChart", 842, 220, 418, 308,
               roles={"Category": [column("predictions", "outcome", active=True)],
                      "Y": [count_column("predictions", "match_id", "Matches")]},
               title="Actual outcomes",
               objects={"labels": data_labels()}),
        visual("pr_table_matches", "tableEx", 20, 540, 1240, 160,
               roles={"Values": [
                   column("predictions", "date", "Date"),
                   column("predictions", "home_team", "Home"),
                   column("predictions", "away_team", "Away"),
                   column("predictions", "outcome", "Actual"),
                   column("predictions", "predicted", "Predicted"),
                   column("predictions", "prob_H", "P(Home)"),
                   column("predictions", "prob_D", "P(Draw)"),
                   column("predictions", "prob_A", "P(Away)"),
               ]},
               title="Match-by-match predictions",
               sort=sort_by(column("predictions", "date"))),
    ]
    return vs


PAGES = [
    ("overview_page", "Overview", overview),
    ("teams_page", "Teams", teams),
    ("players_page", "Players & Goals", players),
    ("predictor_page", "Match Predictor", predictor),
]


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    pages_meta = {
        "$schema": PAGES_SCHEMA,
        "pageOrder": [p[0] for p in PAGES],
        "activePageName": PAGES[0][0],
    }
    (OUT / "pages.json").write_text(json.dumps(pages_meta, indent=2) + "\n")

    summary = {}
    for page_name, display, builder in PAGES:
        _z[0] = 0
        visuals = builder()
        names = [v["name"] for v in visuals]
        assert len(names) == len(set(names)), f"duplicate visual names on {page_name}"
        for v in visuals:
            pos = v["position"]
            assert 0 <= pos["x"] and pos["x"] + pos["width"] <= 1280, v["name"]
            assert 0 <= pos["y"] and pos["y"] + pos["height"] <= 720, v["name"]
        # overlap check
        for i, a in enumerate(visuals):
            for b in visuals[i + 1:]:
                pa, pb = a["position"], b["position"]
                overlap = (
                    pa["x"] < pb["x"] + pb["width"] and pb["x"] < pa["x"] + pa["width"]
                    and pa["y"] < pb["y"] + pb["height"]
                    and pb["y"] < pa["y"] + pa["height"]
                )
                assert not overlap, f"overlap {a['name']} / {b['name']}"

        page_dir = OUT / page_name
        (page_dir / "visuals").mkdir(parents=True)
        page = {
            "$schema": PAGE_SCHEMA,
            "name": page_name,
            "displayName": display,
            "displayOption": "FitToPage",
            "width": 1280,
            "height": 720,
        }
        (page_dir / "page.json").write_text(json.dumps(page, indent=2) + "\n")
        for v in visuals:
            vdir = page_dir / "visuals" / v["name"]
            vdir.mkdir()
            (vdir / "visual.json").write_text(
                json.dumps(v, indent=2, ensure_ascii=False) + "\n")
        summary[page_name] = names

    # validate every JSON file parses
    count = 0
    for f in OUT.rglob("*.json"):
        json.loads(f.read_text())
        count += 1

    zip_path = BASE / "pbir_pages.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(OUT.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(OUT))

    print(f"JSON files validated: {count}")
    for page, names in summary.items():
        print(f"{page}: {len(names)} visuals -> {', '.join(names)}")
    print(f"Zip: {zip_path} ({zip_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
