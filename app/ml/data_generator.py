"""
Synthetic Data Generator for the Agile AI ML Engine.

Generates realistic employee–task pair data for training ML models that
power intelligent task assignment, completion-time prediction, bug-risk
estimation, and recommendation scoring.

Usage (standalone):
    python -m app.ml.data_generator          # from project root
    python app/ml/data_generator.py          # direct execution
"""

import os
import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Core generator
# ---------------------------------------------------------------------------

def generate_synthetic_data(n: int = 500) -> pd.DataFrame:
    """
    Generate *n* synthetic employee–task pair records.

    Returns a DataFrame with the following columns:

    **Employee features**
        skills_match_score   – float [0, 1]
        experience_years     – int   [1, 15]
        performance_score    – float [0, 100]
        avg_completion_time  – float [0.5, 30]  (days)
        bug_rate             – float [0, 1]
        current_workload     – int   [0, 10]
        preferred_domain_match – int {0, 1}

    **Task features**
        difficulty           – int   {1, 2, 3}  (easy / medium / hard)
        estimated_days       – float [1, 20]

    **Labels**
        assignment_score     – float [0, 1]
        actual_completion_days – float
        had_bugs             – int   {0, 1}
        recommended          – int   {0, 1}
    """
    rng = np.random.default_rng(seed=42)

    # ------------------------------------------------------------------
    # Employee features
    # ------------------------------------------------------------------
    skills_match_score = rng.uniform(0.0, 1.0, n)
    experience_years = rng.integers(1, 16, size=n)          # 1–15 inclusive
    performance_score = rng.uniform(0.0, 100.0, n)
    avg_completion_time = rng.uniform(0.5, 30.0, n)
    bug_rate = rng.uniform(0.0, 1.0, n)
    current_workload = rng.integers(0, 11, size=n)           # 0–10 inclusive
    preferred_domain_match = rng.integers(0, 2, size=n)      # 0 or 1

    # ------------------------------------------------------------------
    # Task features
    # ------------------------------------------------------------------
    difficulty = rng.choice([1, 2, 3], size=n, p=[0.3, 0.45, 0.25])
    estimated_days = rng.uniform(1.0, 20.0, n)

    # ------------------------------------------------------------------
    # Derived labels
    # ------------------------------------------------------------------

    # 1. assignment_score – weighted combination of key employee metrics
    #    Higher skills match, higher performance, and lower workload → better score
    normalised_perf = performance_score / 100.0               # 0–1
    normalised_workload = 1.0 - (current_workload / 10.0)     # invert: low workload = good

    raw_assignment = (
        0.40 * skills_match_score
        + 0.30 * normalised_perf
        + 0.20 * normalised_workload
        + 0.10 * preferred_domain_match.astype(float)
    )
    # Inject Gaussian noise and clip to [0, 1]
    assignment_noise = rng.normal(0, 0.05, n)
    assignment_score = np.clip(raw_assignment + assignment_noise, 0.0, 1.0)

    # 2. actual_completion_days – estimated_days adjusted by performance
    #    Low performers / high workload take longer; add random noise
    perf_factor = 1.0 + (1.0 - normalised_perf) * 0.5       # 1.0–1.5
    workload_factor = 1.0 + (current_workload / 10.0) * 0.3  # 1.0–1.3
    noise_factor = rng.normal(1.0, 0.1, n)                    # ~N(1, 0.1)
    actual_completion_days = np.round(
        estimated_days * perf_factor * workload_factor * noise_factor, 2
    )
    actual_completion_days = np.clip(actual_completion_days, 0.5, None)

    # 3. had_bugs – Bernoulli based on bug_rate, difficulty, and experience
    #    Harder tasks & higher base bug_rate → more bugs
    difficulty_bonus = (difficulty - 1) * 0.10                 # 0 / 0.10 / 0.20
    experience_reduction = (experience_years / 15.0) * 0.15   # up to 0.15
    bug_probability = np.clip(
        bug_rate + difficulty_bonus - experience_reduction, 0.0, 1.0
    )
    had_bugs = rng.binomial(1, bug_probability).astype(int)

    # 4. recommended – top quartile of assignment_score → 1, else 0
    threshold = np.percentile(assignment_score, 75)
    recommended = (assignment_score >= threshold).astype(int)

    # ------------------------------------------------------------------
    # Assemble DataFrame
    # ------------------------------------------------------------------
    df = pd.DataFrame({
        # Employee features
        "skills_match_score":       np.round(skills_match_score, 4),
        "experience_years":         experience_years,
        "performance_score":        np.round(performance_score, 2),
        "avg_completion_time":      np.round(avg_completion_time, 2),
        "bug_rate":                 np.round(bug_rate, 4),
        "current_workload":         current_workload,
        "preferred_domain_match":   preferred_domain_match,
        # Task features
        "difficulty":               difficulty,
        "estimated_days":           np.round(estimated_days, 2),
        # Labels
        "assignment_score":         np.round(assignment_score, 4),
        "actual_completion_days":   actual_completion_days,
        "had_bugs":                 had_bugs,
        "recommended":              recommended,
    })

    return df


# ---------------------------------------------------------------------------
# Persistence helper
# ---------------------------------------------------------------------------

def save_synthetic_data(filepath: str = "app/ml/training_data.csv") -> str:
    """
    Generate synthetic data and persist it as a CSV file.

    Parameters
    ----------
    filepath : str
        Destination path (relative or absolute).  Parent directories are
        created automatically if they do not exist.

    Returns
    -------
    str
        The absolute path of the saved CSV file.
    """
    df = generate_synthetic_data()

    # Ensure the target directory exists
    dirpath = os.path.dirname(filepath)
    if dirpath:
        os.makedirs(dirpath, exist_ok=True)

    df.to_csv(filepath, index=False)
    abs_path = os.path.abspath(filepath)
    print(f"[data_generator] Saved {len(df)} rows -> {abs_path}")
    return abs_path


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    save_synthetic_data()
