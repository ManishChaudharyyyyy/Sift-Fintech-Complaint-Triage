# Sift: Phase 8 Simulation and Evaluation Report

## Results

| Test set | Samples | Critical recall | Macro-F1 |
|---|---:|---:|---:|
| CFPB-shaped test set | 600 | 100.0% | 1.000 |
| Indian test set | 37 | 87.5% | 0.647 |

Critical recall target: 95% on each test set. The result above is the measured outcome; the Indian test currently misses that target.

| Queue policy | Mean Critical wait (min) | Range (min) | Mean p95 Critical wait (min) | Human opened | Handled without a human | SLA breaches |
|---|---:|---:|---:|---:|---:|---:|
| Arrival order | 23.94 | 5.63–57.82 | 49.77 | 637.0 | 0.0% | 16.1 |
| Sift priority | 0.71 | 0.42–1.14 | 3.17 | 377.0 | 40.8% | 0.0 |

Across 100 runs, average Critical wait changed by 97.0% and human workload changed by 40.8% under Sift priority. Sift auto-handled 0.0 complaints labeled Critical per run in this sample. This does not guarantee safe handling on future complaints.

## Method and assumptions

- Evaluation uses the processed test set (`637` complaints); test labels are used only to score Critical waits.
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
