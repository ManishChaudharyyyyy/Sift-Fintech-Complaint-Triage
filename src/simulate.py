import heapq
import json
from pathlib import Path
from typing import Any, Dict, List

import joblib
import numpy as np
import pandas as pd
import yaml

from src.evaluate import predict_with_threshold
from src.rules import check_hard_rules

BASE_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = BASE_DIR / "data" / "processed"
MODELS_DIR = BASE_DIR / "models"
REPORTS_DIR = BASE_DIR / "reports"

PRIORITY_ORDER = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
SLA_LIMITS_MINUTES = {"Critical": 60, "High": 1440, "Medium": 4320, "Low": 7200}


def run_single_simulation(
    complaints: List[Dict[str, Any]],
    policy: str = "priority",
    num_agents: int = 2,
    mean_arrival_interval: float = 2.0,
    handling_time: float = 4.0,
    random_seed: int = 42,
) -> Dict[str, Any]:
    """Run a non-preemptive FIFO or priority queue with Poisson arrivals."""
    if policy not in {"arrival", "priority"}:
        raise ValueError("policy must be 'arrival' or 'priority'")
    if num_agents < 1:
        raise ValueError("num_agents must be at least 1")
    if mean_arrival_interval <= 0 or handling_time < 0:
        raise ValueError("arrival interval must be positive and handling time non-negative")

    rng = np.random.default_rng(random_seed)
    current_arrival = 0.0
    arrivals = []
    for index, complaint in enumerate(complaints):
        if "arrival_time" in complaint:
            arrival_time = float(complaint["arrival_time"])
        else:
            current_arrival += float(rng.exponential(mean_arrival_interval))
            arrival_time = current_arrival
        arrivals.append({
            "id": complaint.get("id", str(index)),
            "severity": complaint.get("severity", "Medium"),
            "priority_severity": complaint.get("predicted_severity", complaint.get("severity", "Medium")),
            "arrival_time": arrival_time,
            "auto_handled": bool(complaint.get("auto_handled", complaint.get("auto_closed", False))),
            "sequence": index,
        })
    arrivals.sort(key=lambda item: (item["arrival_time"], item["sequence"]))

    available_agents = [(0.0, index) for index in range(num_agents)]
    heapq.heapify(available_agents)
    waiting = []
    next_arrival = 0
    critical_wait_times = []
    critical_auto_handled = 0
    human_opened_count = 0
    auto_handled_count = 0
    sla_breaches_count = 0

    while next_arrival < len(arrivals) or waiting:
        next_arrival_time = arrivals[next_arrival]["arrival_time"] if next_arrival < len(arrivals) else float("inf")
        next_agent_time = available_agents[0][0] if waiting and available_agents else float("inf")
        now = min(next_arrival_time, next_agent_time)

        while next_arrival < len(arrivals) and arrivals[next_arrival]["arrival_time"] <= now:
            item = arrivals[next_arrival]
            next_arrival += 1
            if policy == "priority" and item["auto_handled"]:
                auto_handled_count += 1
                if item["severity"] == "Critical":
                    critical_auto_handled += 1
                continue

            if policy == "priority":
                key = PRIORITY_ORDER.get(item["priority_severity"], len(PRIORITY_ORDER))
            else:
                key = 0
            heapq.heappush(waiting, (key, item["arrival_time"], item["sequence"], item))

        while waiting and available_agents and available_agents[0][0] <= now:
            _, agent_index = heapq.heappop(available_agents)
            _, _, _, item = heapq.heappop(waiting)
            wait_time = max(0.0, now - item["arrival_time"])
            human_opened_count += 1
            if item["severity"] == "Critical":
                critical_wait_times.append(wait_time)
                if wait_time > SLA_LIMITS_MINUTES["Critical"]:
                    sla_breaches_count += 1
            heapq.heappush(available_agents, (now + handling_time, agent_index))

    average_critical_wait = float(np.mean(critical_wait_times)) if critical_wait_times else 0.0
    p95_critical_wait = float(np.percentile(critical_wait_times, 95)) if critical_wait_times else 0.0
    return {
        "policy": policy,
        "avg_critical_wait_min": round(average_critical_wait, 2),
        "p95_critical_wait_min": round(p95_critical_wait, 2),
        "human_opened_count": human_opened_count,
        "auto_handled_count": auto_handled_count,
        "critical_auto_handled_count": critical_auto_handled,
        "sla_breaches_count": sla_breaches_count,
        "total_complaints": len(arrivals),
    }


def _load_test_complaints() -> List[Dict[str, Any]]:
    test_path = PROCESSED_DIR / "test_all.csv"
    model_path = MODELS_DIR / "model.joblib"
    config_path = BASE_DIR / "configs" / "automation.yaml"
    if not test_path.exists():
        raise FileNotFoundError(f"Processed test set not found: {test_path}")
    if not model_path.exists():
        raise FileNotFoundError(f"Trained model not found: {model_path}")

    test_df = pd.read_csv(test_path)
    required_columns = {"raw_text", "cleaned_text", "severity"}
    missing_columns = required_columns.difference(test_df.columns)
    if missing_columns:
        raise ValueError(f"Test set is missing required columns: {', '.join(sorted(missing_columns))}")

    bundle = joblib.load(model_path)
    config = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    safety_gates = config.get("safety_gates", {})
    min_confidence = float(safety_gates.get("confidence_threshold", 0.60))
    min_margin = float(safety_gates.get("top_two_margin_threshold", 0.15))
    min_low_probability = float(safety_gates.get("auto_close_min_p_low", 0.85))

    texts = test_df["cleaned_text"].fillna("").astype(str).tolist()
    probabilities = bundle["classifier"].predict_proba(bundle["extractor"].transform(texts))
    classes = bundle["classes"]
    predicted = predict_with_threshold(
        probabilities,
        classes,
        float(bundle.get("critical_threshold", 0.32)),
    )
    medium_has_template = any(
        action.get("action_type") == "send_template"
        for action in config.get("rules", {}).get("Medium", {}).get("actions", [])
    )

    complaints = []
    for index, (_, row) in enumerate(test_df.iterrows()):
        probability_row = probabilities[index]
        ordered = np.sort(probability_row)
        confidence = float(ordered[-1])
        margin = float(ordered[-1] - ordered[-2]) if len(ordered) > 1 else 1.0
        needs_review = confidence < min_confidence or margin < min_margin
        rule_fired = bool(check_hard_rules(str(row["raw_text"]))[0])
        severity = "Critical" if rule_fired else predicted[index]
        p_low = float(probability_row[classes.index("Low")])

        low_auto_close = (
            severity == "Low"
            and p_low >= min_low_probability
            and not rule_fired
            and not needs_review
        )
        medium_template = severity == "Medium" and medium_has_template and not needs_review
        complaints.append({
            "id": str(row.get("id", index)),
            "severity": str(row["severity"]),
            "predicted_severity": severity,
            "auto_handled": low_auto_close or medium_template,
        })
    return complaints


def _summarize_runs(run_list: List[Dict[str, Any]], sample_size: int) -> Dict[str, Any]:
    avg_waits = [run["avg_critical_wait_min"] for run in run_list]
    p95_waits = [run["p95_critical_wait_min"] for run in run_list]
    opened = [run["human_opened_count"] for run in run_list]
    auto_handled = [run["auto_handled_count"] for run in run_list]
    critical_auto = [run["critical_auto_handled_count"] for run in run_list]
    breaches = [run["sla_breaches_count"] for run in run_list]
    mean_auto_handled = float(np.mean(auto_handled))
    return {
        "avg_critical_wait_mean": round(float(np.mean(avg_waits)), 2),
        "avg_critical_wait_range": [round(float(np.min(avg_waits)), 2), round(float(np.max(avg_waits)), 2)],
        "p95_critical_wait_mean": round(float(np.mean(p95_waits)), 2),
        "p95_critical_wait_range": [round(float(np.min(p95_waits)), 2), round(float(np.max(p95_waits)), 2)],
        "human_opened_mean": round(float(np.mean(opened)), 1),
        "auto_handled_mean": round(mean_auto_handled, 1),
        "auto_handled_share_pct": round(mean_auto_handled / max(1, sample_size) * 100, 1),
        "critical_auto_handled_mean": round(float(np.mean(critical_auto)), 1),
        "sla_breaches_mean": round(float(np.mean(breaches)), 1),
    }


def run_monte_carlo_simulation(iterations: int = 100) -> Dict[str, Any]:
    """Compare FIFO with Sift using model predictions and the configured safety gates."""
    if iterations < 1:
        raise ValueError("iterations must be at least 1")
    sample_complaints = _load_test_complaints()
    arrival_results = []
    priority_results = []

    for seed in range(iterations):
        arrival_results.append(run_single_simulation(sample_complaints, policy="arrival", random_seed=seed))
        priority_results.append(run_single_simulation(sample_complaints, policy="priority", random_seed=seed))

    arrival_summary = _summarize_runs(arrival_results, len(sample_complaints))
    priority_summary = _summarize_runs(priority_results, len(sample_complaints))
    arrival_wait = arrival_summary["avg_critical_wait_mean"]
    priority_wait = priority_summary["avg_critical_wait_mean"]
    wait_reduction = (
        (arrival_wait - priority_wait) / arrival_wait * 100
        if arrival_wait > 0 else 0.0
    )
    workload_reduction = (
        (arrival_summary["human_opened_mean"] - priority_summary["human_opened_mean"])
        / max(0.01, arrival_summary["human_opened_mean"])
        * 100
    )

    return {
        "iterations": iterations,
        "sample_size": len(sample_complaints),
        "assumptions": {
            "mean_arrival_interval_minutes": 2.0,
            "handling_time_minutes": 4.0,
            "agents": 2,
            "priority_uses_predicted_severity": True,
            "evaluation_uses_test_labels_for_critical_wait": True,
            "medium_template_assumes_no_customer_reply": True,
        },
        "arrival_order": arrival_summary,
        "sift_priority": priority_summary,
        "impact": {
            "critical_wait_reduction_pct": round(wait_reduction, 1),
            "workload_reduction_pct": round(workload_reduction, 1),
        },
    }


def write_project_report(simulation: Dict[str, Any]) -> Path:
    """Persist measured Phase 8 results with links to the existing evaluation charts."""
    metrics_path = REPORTS_DIR / "metrics.json"
    if not metrics_path.exists():
        raise FileNotFoundError(f"Evaluation metrics not found: {metrics_path}")
    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "simulation_results.json").write_text(
        json.dumps(simulation, indent=2),
        encoding="utf-8",
    )

    arrival = simulation["arrival_order"]
    sift = simulation["sift_priority"]
    cfpb = metrics["cfpb_test"]
    indian = metrics["indian_test"]
    rows = [
        ("CFPB-shaped test set", cfpb),
        ("Indian test set", indian),
    ]
    metric_table = "\n".join(
        f"| {name} | {report['sample_count']} | {report['critical_recall']:.1%} | "
        f"{report['macro_f1']:.3f} |"
        for name, report in rows
    )
    report = f"""# Sift: Phase 8 Simulation and Evaluation Report

## Results

| Test set | Samples | Critical recall | Macro-F1 |
|---|---:|---:|---:|
{metric_table}

Critical recall target: 95% on each test set. The result above is the measured outcome; the Indian test currently misses that target.

| Queue policy | Mean Critical wait (min) | Range (min) | Mean p95 Critical wait (min) | Human opened | Handled without a human | SLA breaches |
|---|---:|---:|---:|---:|---:|---:|
| Arrival order | {arrival['avg_critical_wait_mean']:.2f} | {arrival['avg_critical_wait_range'][0]:.2f}–{arrival['avg_critical_wait_range'][1]:.2f} | {arrival['p95_critical_wait_mean']:.2f} | {arrival['human_opened_mean']:.1f} | {arrival['auto_handled_share_pct']:.1f}% | {arrival['sla_breaches_mean']:.1f} |
| Sift priority | {sift['avg_critical_wait_mean']:.2f} | {sift['avg_critical_wait_range'][0]:.2f}–{sift['avg_critical_wait_range'][1]:.2f} | {sift['p95_critical_wait_mean']:.2f} | {sift['human_opened_mean']:.1f} | {sift['auto_handled_share_pct']:.1f}% | {sift['sla_breaches_mean']:.1f} |

Across {simulation['iterations']} runs, average Critical wait changed by {simulation['impact']['critical_wait_reduction_pct']:.1f}% and human workload changed by {simulation['impact']['workload_reduction_pct']:.1f}% under Sift priority. Sift auto-handled {sift['critical_auto_handled_mean']:.1f} complaints labeled Critical per run in this sample. This does not guarantee safe handling on future complaints.

## Method and assumptions

- Evaluation uses the processed test set (`{simulation['sample_size']}` complaints); test labels are used only to score Critical waits.
- Queue order uses the model's predicted severity after the configured Critical threshold and hard rules. Low auto-close is permitted only when the model's Low probability meets the configured threshold and the safety gate is clear.
- Medium tickets are treated as no-human only when the current YAML configuration sends a template and the safety gate is clear. The simulation assumes no customer reply; replies are not available in the test set.
- Arrival times follow a Poisson process with a 2-minute mean interval, there are two agents, handling takes four minutes, and SLA boundaries follow the configured severity limits. Results depend on these assumptions.
- Arrival order is FIFO. Sift uses non-preemptive severity priority among tickets that have arrived; it does not know future arrivals.

## Data and limitations

- The processed CFPB-shaped examples currently appear to come from the repository's synthetic fallback generator (including generated reference IDs); this is not evidence from a live CFPB API export. Do not describe these scores as real CFPB performance.
- The Indian complaints are a small prototype dataset. Critical recall remains below the 95% target and needs further data/review.
- Queue metrics are a simulation, not observed business outcomes. Medium auto-handling assumes no reply, and the simulator does not model changing workloads, variable handling time, staffing schedules, or escalations.
- DistilBERT and LLM comparison scores are omitted because those models were not evaluated in this project. The comparison in `metrics.json` contains only measured baselines.
- Automation is simulated; no real messages, account actions, or external customer-data calls are made.

## Evaluation charts

![CFPB-shaped test confusion matrix](./confusion_matrix_cfpb.png)

![Indian test confusion matrix](./confusion_matrix_indian.png)

![Critical precision-recall curve](./precision_recall_curve_critical.png)

Detailed per-class scores, confusion matrices, and measured baseline comparisons are in [metrics.json](./metrics.json). Raw Monte Carlo outputs and assumptions are in [simulation_results.json](./simulation_results.json).
"""
    report_path = REPORTS_DIR / "PROJECT_REPORT.md"
    report_path.write_text(report, encoding="utf-8")
    return report_path


if __name__ == "__main__":
    results = run_monte_carlo_simulation(iterations=100)
    report_path = write_project_report(results)
    print(json.dumps(results, indent=2))
    print(f"\nProject report saved to {report_path}")
