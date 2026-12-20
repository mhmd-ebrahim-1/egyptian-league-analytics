"""Stage 4 - Match outcome model (H/D/A), honest time-based evaluation.

Train: 2015-16 .. 2022-23 | Validation: 2023-24 | Test: 2024-25 (partial).
Models: multinomial Logistic Regression, Random Forest, HistGradientBoosting.
Baselines: always-home, and train-set class priors.
Outputs: models/metrics.json, models/best_model.pkl,
         reports/figures/11_confusion_matrix.png, 12_feature_importance.png,
         data/processed/predictions_test.csv
"""
import json
import pickle
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, log_loss
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
PROC, FIG, MODELS = ROOT / "data" / "processed", ROOT / "reports" / "figures", ROOT / "models"
FIG.mkdir(parents=True, exist_ok=True); MODELS.mkdir(parents=True, exist_ok=True)
NAVY, GOLD = "#0B1F3A", "#C9A227"
CLASSES = ["A", "D", "H"]  # sklearn sorts labels alphabetically


def evaluate(name, model, X, y):
    proba = model.predict_proba(X)
    pred = model.classes_[proba.argmax(axis=1)]
    return {"model": name,
            "accuracy": round(float(accuracy_score(y, pred)), 4),
            "log_loss": round(float(log_loss(y, proba, labels=CLASSES)), 4)}


def main():
    df = pd.read_csv(PROC / "features.csv", parse_dates=["date"])
    # Require some history so rolling features are meaningful.
    df = df[(df.home_matches_played_hist >= 5) & (df.away_matches_played_hist >= 5)]
    feature_cols = [c for c in df.columns if c.startswith(("home_", "away_", "diff_", "h2h_"))
                    and c not in ("home_team", "away_team")]
    train = df[df.season <= "2022-2023"]
    valid = df[df.season == "2023-2024"]
    test = df[df.season == "2024-2025"]
    print(f"train={len(train)} valid={len(valid)} test={len(test)} features={len(feature_cols)}")

    models = {
        "Logistic Regression": Pipeline([
            ("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler()),
            ("clf", LogisticRegression(max_iter=1000, C=0.5))]),
        "Random Forest": Pipeline([
            ("imp", SimpleImputer(strategy="median")),
            ("clf", RandomForestClassifier(n_estimators=500, max_depth=8,
                                           min_samples_leaf=10, random_state=42,
                                           n_jobs=-1))]),
        "Hist Gradient Boosting": HistGradientBoostingClassifier(
            max_iter=300, learning_rate=0.05, max_depth=3, random_state=42),
    }
    results, fitted = [], {}
    for name, model in models.items():
        model.fit(train[feature_cols], train.outcome)
        fitted[name] = model
        results.append({**evaluate(name, model, valid[feature_cols], valid.outcome),
                        "split": "validation 2023-2024"})
        results.append({**evaluate(name, model, test[feature_cols], test.outcome),
                        "split": "test 2024-2025"})

    # Baselines on test.
    priors = train.outcome.value_counts(normalize=True).reindex(CLASSES).values
    results.append({"model": "Baseline: always Home", "split": "test 2024-2025",
                    "accuracy": round(float((test.outcome == "H").mean()), 4),
                    "log_loss": None})
    results.append({"model": "Baseline: class priors", "split": "test 2024-2025",
                    "accuracy": round(float((test.outcome == CLASSES[int(priors.argmax())]).mean()), 4),
                    "log_loss": round(float(log_loss(
                        test.outcome, np.tile(priors, (len(test), 1)), labels=CLASSES)), 4)})

    # Pick best by validation log loss (proper scoring rule for probabilities).
    val = [r for r in results if r["split"].startswith("validation")]
    best_name = min(val, key=lambda r: r["log_loss"])["model"]
    best = fitted[best_name]
    proba = best.predict_proba(test[feature_cols])
    pred = best.classes_[proba.argmax(axis=1)]

    out = test[["match_id", "season", "date", "home_team", "away_team", "outcome"]].copy()
    out["predicted"] = pred
    for i, c in enumerate(best.classes_):
        out[f"prob_{c}"] = proba[:, i].round(4)
    out.to_csv(PROC / "predictions_test.csv", index=False)
    with open(MODELS / "best_model.pkl", "wb") as f:
        pickle.dump({"model": best, "features": feature_cols, "name": best_name}, f)

    metrics = {"train_seasons": "2015-2016..2022-2023", "validation_season": "2023-2024",
               "test_season": "2024-2025 (partial, 153 matches)",
               "n_train": int(len(train)), "n_valid": int(len(valid)),
               "n_test": int(len(test)), "features": feature_cols,
               "results": results, "best_model_by_validation_logloss": best_name}
    (MODELS / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(json.dumps(results, indent=2)); print("BEST:", best_name)

    # Confusion matrix for best model on test.
    cm = confusion_matrix(test.outcome, pred, labels=CLASSES)
    fig, ax = plt.subplots(figsize=(6.5, 5.5))
    ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(3), ["Away", "Draw", "Home"])
    ax.set_yticks(range(3), ["Away", "Draw", "Home"])
    ax.set_xlabel("Predicted"); ax.set_ylabel("Actual")
    ax.set_title(f"Confusion matrix - {best_name} (test 2024-25)")
    for i in range(3):
        for j in range(3):
            ax.text(j, i, cm[i, j], ha="center", va="center",
                    color="white" if cm[i, j] > cm.max() / 2 else NAVY, fontweight="bold")
    fig.tight_layout(); fig.savefig(FIG / "11_confusion_matrix.png", dpi=150); plt.close(fig)

    # Feature importance (RF always fitted; use it for interpretability).
    rf = fitted["Random Forest"].named_steps["clf"]
    imp = pd.Series(rf.feature_importances_, index=feature_cols).sort_values()
    fig, ax = plt.subplots(figsize=(9, 6.5))
    imp.tail(15).plot.barh(ax=ax, color=NAVY)
    ax.set_xlabel("Random Forest importance")
    ax.set_title("What drives the prediction? Top 15 features")
    fig.tight_layout(); fig.savefig(FIG / "12_feature_importance.png", dpi=150); plt.close(fig)
    metrics["rf_top_features"] = imp.tail(10).round(4).to_dict()
    (MODELS / "metrics.json").write_text(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
