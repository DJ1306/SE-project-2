"""
ML Engine for the Agile AI Task Assignment System.

Houses three scikit-learn models:
    1. Task Assignment Classifier   (RandomForestClassifier)  -> recommended
    2. Completion Time Predictor    (GradientBoostingRegressor) -> actual_completion_days
    3. Bug Risk Classifier          (LogisticRegression)       -> had_bugs

Provides inference helpers used by the application routes to recommend
employees, predict delivery timelines, and assess bug risk.

Usage (standalone – train & save all models):
    python -m app.ml.engine
    python app/ml/engine.py
"""

import os
import numpy as np
import pandas as pd
import joblib

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier, GradientBoostingRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, r2_score


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_MODELS_DIR = os.path.join(_BASE_DIR, "models")
_DEFAULT_DATA = os.path.join(_BASE_DIR, "training_data.csv")

_ASSIGNMENT_MODEL_PATH = os.path.join(_MODELS_DIR, "assignment_model.pkl")
_TIME_MODEL_PATH = os.path.join(_MODELS_DIR, "time_model.pkl")
_BUG_MODEL_PATH = os.path.join(_MODELS_DIR, "bug_model.pkl")

# Difficulty string -> int mapping used across the engine
_DIFFICULTY_MAP = {"easy": 1, "medium": 2, "hard": 3}


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

class MLEngine:
    """
    Central ML engine that trains, persists, loads, and serves predictions
    from three scikit-learn models.
    """

    def __init__(self):
        self.assignment_model = None   # RandomForestClassifier
        self.time_model = None         # GradientBoostingRegressor
        self.bug_model = None          # LogisticRegression

        # Auto-load persisted models if they exist on disk
        if self._models_exist():
            self.load_models()

    # ------------------------------------------------------------------
    # Training
    # ------------------------------------------------------------------

    def train_all_models(self, data_path: str = None) -> dict:
        """
        Train all three models from the synthetic CSV and persist them
        to ``app/ml/models/``.

        Parameters
        ----------
        data_path : str, optional
            Path to the training CSV.  Defaults to
            ``app/ml/training_data.csv`` next to this file.

        Returns
        -------
        dict
            Metrics for each model (accuracy / R2).
        """
        if data_path is None:
            data_path = _DEFAULT_DATA

        df = pd.read_csv(data_path)
        print(f"[MLEngine] Loaded {len(df)} rows from {data_path}")
        print(f"[MLEngine] Columns: {list(df.columns)}")
        print()

        os.makedirs(_MODELS_DIR, exist_ok=True)

        metrics = {}
        metrics["assignment"] = self._train_assignment_model(df)
        metrics["time"] = self._train_time_model(df)
        metrics["bug"] = self._train_bug_model(df)

        print()
        print("=" * 60)
        print("  TRAINING COMPLETE — Summary")
        print("=" * 60)
        for name, m in metrics.items():
            label = m.get("metric_name", "score")
            value = m.get("metric_value", 0)
            print(f"  {name:>12s}  |  {label}: {value:.4f}")
        print("=" * 60)

        return metrics

    # ---- A. Task Assignment Model ----

    def _train_assignment_model(self, df: pd.DataFrame) -> dict:
        """RandomForestClassifier -> recommended (0/1)."""
        features = [
            "skills_match_score",
            "experience_years",
            "performance_score",
            "current_workload",
            "preferred_domain_match",
            "difficulty",
        ]
        target = "recommended"

        X = df[features]
        y = df[target]

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )

        model = RandomForestClassifier(
            n_estimators=100,
            max_depth=10,
            random_state=42,
            n_jobs=-1,
        )
        model.fit(X_train, y_train)

        y_pred = model.predict(X_test)
        acc = accuracy_score(y_test, y_pred)

        joblib.dump(model, _ASSIGNMENT_MODEL_PATH)
        self.assignment_model = model

        print(f"[Assignment Model]  Accuracy : {acc:.4f}")
        print(f"  -> Saved to {_ASSIGNMENT_MODEL_PATH}")

        return {"metric_name": "accuracy", "metric_value": acc}

    # ---- B. Completion Time Predictor ----

    def _train_time_model(self, df: pd.DataFrame) -> dict:
        """GradientBoostingRegressor -> actual_completion_days."""
        features = [
            "experience_years",
            "avg_completion_time",
            "performance_score",
            "difficulty",
            "skills_match_score",
            "estimated_days",
            "current_workload",
        ]
        target = "actual_completion_days"

        X = df[features]
        y = df[target]

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )

        model = GradientBoostingRegressor(
            n_estimators=150,
            max_depth=5,
            learning_rate=0.1,
            random_state=42,
        )
        model.fit(X_train, y_train)

        y_pred = model.predict(X_test)
        r2 = r2_score(y_test, y_pred)

        joblib.dump(model, _TIME_MODEL_PATH)
        self.time_model = model

        print(f"[Time Model]        R2 Score : {r2:.4f}")
        print(f"  -> Saved to {_TIME_MODEL_PATH}")

        return {"metric_name": "r2_score", "metric_value": r2}

    # ---- C. Bug Risk Classifier ----

    def _train_bug_model(self, df: pd.DataFrame) -> dict:
        """LogisticRegression -> had_bugs (0/1)."""
        features = [
            "bug_rate",
            "difficulty",
            "experience_years",
            "skills_match_score",
        ]
        target = "had_bugs"

        X = df[features]
        y = df[target]

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )

        model = LogisticRegression(
            max_iter=1000,
            random_state=42,
        )
        model.fit(X_train, y_train)

        y_pred = model.predict(X_test)
        acc = accuracy_score(y_test, y_pred)

        joblib.dump(model, _BUG_MODEL_PATH)
        self.bug_model = model

        print(f"[Bug Model]         Accuracy : {acc:.4f}")
        print(f"  -> Saved to {_BUG_MODEL_PATH}")

        return {"metric_name": "accuracy", "metric_value": acc}

    # ------------------------------------------------------------------
    # Model loading
    # ------------------------------------------------------------------

    def _models_exist(self) -> bool:
        """Return True only if ALL three .pkl files are on disk."""
        return all(
            os.path.isfile(p)
            for p in (_ASSIGNMENT_MODEL_PATH, _TIME_MODEL_PATH, _BUG_MODEL_PATH)
        )

    def load_models(self) -> None:
        """Load all three persisted models from ``app/ml/models/``."""
        self.assignment_model = joblib.load(_ASSIGNMENT_MODEL_PATH)
        self.time_model = joblib.load(_TIME_MODEL_PATH)
        self.bug_model = joblib.load(_BUG_MODEL_PATH)
        print("[MLEngine] All models loaded successfully.")

    # ------------------------------------------------------------------
    # Inference — employee recommendations
    # ------------------------------------------------------------------

    def recommend_employees(
        self,
        task: dict,
        employees: list,
    ) -> list:
        """
        Rank a list of employees for a given task.

        Parameters
        ----------
        task : dict
            Must contain:
                - required_skills : list[str]
                - difficulty      : str  (``"easy"`` / ``"medium"`` / ``"hard"``)
            Optional:
                - estimated_days  : float  (used only for the "Historically fast"
                  reason; defaults to 10 if absent)

        employees : list[dict]
            Each dict mirrors the ``EmployeeProfile`` fields plus
            ``user_id`` and ``name``::

                {
                    "user_id": int,
                    "name": str,
                    "skills": list[str],
                    "experience_years": float,
                    "performance_score": float,
                    "avg_completion_time": float,
                    "bug_rate": float,
                    "current_workload": int,
                    "preferred_domain": str,
                }

        Returns
        -------
        list[dict]
            Employees sorted by ``confidence_score`` descending.
        """
        if not self._models_loaded():
            raise RuntimeError(
                "Models not loaded.  Call train_all_models() or load_models() first."
            )

        task_skills = [s.lower().strip() for s in (task.get("required_skills") or [])]
        difficulty_str = (task.get("difficulty") or "medium").lower()
        difficulty_int = _DIFFICULTY_MAP.get(difficulty_str, 2)
        estimated_days = task.get("estimated_days", 10.0)

        results = []

        for emp in employees:
            # --- Compute skills_match_score ---
            emp_skills = [s.lower().strip() for s in (emp.get("skills") or [])]
            if task_skills:
                overlap = len(set(emp_skills) & set(task_skills))
                skills_match = overlap / len(task_skills)
            else:
                skills_match = 0.0

            experience_years = float(emp.get("experience_years", 0))
            performance_score = float(emp.get("performance_score", 0))
            avg_completion_time = float(emp.get("avg_completion_time", 0))
            bug_rate = float(emp.get("bug_rate", 0))
            current_workload = int(emp.get("current_workload", 0))
            preferred_domain_match = 1 if emp.get("preferred_domain") else 0

            # --- Assignment model (predict_proba) ---
            assignment_features = np.array([[
                skills_match,
                experience_years,
                performance_score,
                current_workload,
                preferred_domain_match,
                difficulty_int,
            ]])
            proba = self.assignment_model.predict_proba(assignment_features)
            # probability of class 1 (recommended)
            confidence = float(proba[0][1]) if proba.shape[1] > 1 else float(proba[0][0])

            # --- Time model ---
            time_features = np.array([[
                experience_years,
                avg_completion_time,
                performance_score,
                difficulty_int,
                skills_match,
                estimated_days,
                current_workload,
            ]])
            predicted_days = float(self.time_model.predict(time_features)[0])
            predicted_days = round(max(predicted_days, 0.5), 2)

            # --- Bug model (predict_proba) ---
            bug_features = np.array([[
                bug_rate,
                difficulty_int,
                experience_years,
                skills_match,
            ]])
            bug_proba = self.bug_model.predict_proba(bug_features)
            bug_risk_prob = float(bug_proba[0][1]) if bug_proba.shape[1] > 1 else float(bug_proba[0][0])

            # Categorise bug risk
            if bug_risk_prob < 0.35:
                bug_risk_label = "low"
            elif bug_risk_prob < 0.65:
                bug_risk_label = "medium"
            else:
                bug_risk_label = "high"

            # --- Workload score ---
            workload_score = round(1.0 - (current_workload / 10.0), 2)

            # --- Reasons ---
            reasons = []
            if skills_match > 0.7:
                reasons.append("Strong skill alignment")
            if performance_score > 75:
                reasons.append("High past performance")
            if current_workload < 3:
                reasons.append("Low current workload")
            if avg_completion_time < estimated_days:
                reasons.append("Historically fast at similar tasks")

            results.append({
                "user_id": emp.get("user_id"),
                "name": emp.get("name", "Unknown"),
                "confidence_score": round(confidence * 100, 2),   # percentage
                "predicted_days": predicted_days,
                "bug_risk": bug_risk_label,
                "workload_score": workload_score,
                "skills_match_score": round(skills_match, 4),
                "reasons": reasons,
            })

        # Sort by confidence descending
        results.sort(key=lambda r: r["confidence_score"], reverse=True)
        return results

    # ------------------------------------------------------------------
    # Workload distribution helper
    # ------------------------------------------------------------------

    @staticmethod
    def get_workload_distribution(employees: list) -> dict:
        """
        Categorise each employee's current workload.

        Parameters
        ----------
        employees : list[dict]
            Each dict must have ``name`` and ``current_workload`` keys.

        Returns
        -------
        dict
            ``{ employee_name: "low" | "medium" | "high" }``
        """
        distribution = {}
        for emp in employees:
            name = emp.get("name", "Unknown")
            workload = int(emp.get("current_workload", 0))
            if workload < 3:
                level = "low"
            elif workload <= 6:
                level = "medium"
            else:
                level = "high"
            distribution[name] = level
        return distribution

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _models_loaded(self) -> bool:
        """Return True if all three in-memory model references are set."""
        return all(
            m is not None
            for m in (self.assignment_model, self.time_model, self.bug_model)
        )


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    engine = MLEngine()
    engine.train_all_models()
