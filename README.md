# Sift — Fintech Complaint Severity Triage

Sift is a fintech complaint-triage prototype built for hackathon and college-project demos. It reads a customer complaint, classifies its severity, explains the decision, prioritizes the queue, and records simulated follow-up actions in an auditable trail.

> **Prototype safety note:** Sift does not send real emails or SMS messages, freeze accounts, reverse payments, or touch customer accounts. All automation is simulated; risky actions require an approval step and every automated action or override is recorded for undo/audit.

## What it does

- Assigns one of four severities: **Critical**, **High**, **Medium**, or **Low**.
- Protects Critical recall with hard fraud, security, legal-risk, and regulatory escalation rules.
- Generates a plain-language reason, route, and response target for every prediction.
- Sends uncertain predictions to human review using confidence and top-two probability-margin checks.
- Creates simulated routes, acknowledgements, timers, approvals, overrides, undo actions, and audit entries.
- Compares arrival-order handling with Sift-priority queue simulation.
- Supports bulk triage for CSV, XLSX, XLS, TXT, and text-based PDF files (10 MB / 5,000-row prototype limits), with a sorted Excel export.

## Interface

The Vite/React interface is a dark, red-accented product experience with:

- A SideRays animated hero and floating split navigation.
- A Triage workspace with sample complaints, explanations, probability outputs, action approvals, and audit-aware results.
- Swipeable **Triage**, **Priority Queue**, and **Simulation** views.
- Simulation cards and charts based on the current Monte Carlo output.
- A bulk-upload panel that detects the complaint column, previews rows, tracks triage progress, and provides a downloadable workbook.

## Architecture

```text
Complaint text / uploaded rows
        │
        ▼
cleaning → hard safety rules → TF-IDF + Logistic Regression
        │                         │
        └──── safety gate ◀───────┘
        │
        ▼
reason + route + SLA → simulated automation → SQLite audit log → React UI
```

## Datasets and honesty about evaluation

### Indian fintech complaints

`data/raw/indian_fintech_complaints.csv` is the Indian UPI/wallet-style prototype dataset used by the pipeline. It contains 242 labelled complaints with `id`, `complaint`, `severity`, `language`, and `category` fields. It is small and synthetic/prototype data, not a representative sample of real customers.

### CFPB-shaped benchmark

The real CFPB export was not available in this workspace. The project therefore generates a template-based, CFPB-schema-shaped substitute for the benchmark. It must be described as a **synthetic CFPB-schema benchmark**, never as a real CFPB dataset or real CFPB evaluation. Its recurring templates make the classes unusually easy to distinguish.

The model sees complaint text only. `Company response` and `Timely response?` are never model inputs; the former may be used only for configurable proxy-label construction.

## Current measured results

Results below are read from `reports/metrics.json` and must be interpreted with the dataset limitations above.

| Evaluation set | Samples | Critical recall | Critical precision | Macro F1 |
| --- | ---: | ---: | ---: | ---: |
| Synthetic CFPB-schema test | 600 | 1.0000 | 1.0000 | 1.0000 |
| Indian test | 37 | 0.8750 | 0.7000 | 0.6472 |
| Combined test | 637 | 0.9957 | 0.9872 | 0.9774 |

Critical recall is the primary safety metric. The Indian result is **7/8 Critical complaints correctly identified** (0.875), which is below the project target of 0.95 and should not be hidden behind aggregate metrics.

The simulation report uses 100 runs over 637 test complaints. Under its documented assumptions, Sift priority reduced mean Critical wait from **23.94 minutes** to **0.71 minutes**, with a simulated workload reduction of **40.8%**. These are simulation outputs, not business claims.

## Quick start

### Prerequisites

- Python 3.11+
- Node.js 20+

### Backend

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### Frontend

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`.

The frontend proxies API requests to `http://localhost:8000`. Keep the backend running before using single or bulk triage.

## API highlights

| Endpoint | Purpose |
| --- | --- |
| `POST /triage` | Triage one complaint. |
| `GET /queue?mode=arrival\|priority` | Retrieve an ordered complaint queue. |
| `GET /metrics` | Current complaint, automation, and override counts. |
| `GET /simulate` | Queue simulation output. |
| `GET /api/dataset` | Browse the Indian dataset with pagination, filters, and search. |
| `POST /uploads` | Inspect an upload and detect the complaint column. |
| `POST /uploads/{job_id}/confirm` | Begin simulated bulk triage after column confirmation. |
| `GET /uploads/{job_id}` | Poll bulk-job progress. |
| `GET /uploads/{job_id}/download` | Download the sorted Excel results. |

## Repository layout

```text
app/          FastAPI endpoints, SQLite helpers, generated static output
configs/      Configurable labelling and automation rules
data/         Raw and processed train/validation/test datasets
frontend/     Vite + React + Tailwind interface
models/       Saved TF-IDF + Logistic Regression bundle
reports/      Metrics, simulation output, plots, and reports
src/          Cleaning, labelling, model, rules, reasons, automation, simulation
tests/        Unit and behaviour tests
```

## Verification

```powershell
python -m pytest -q
cd frontend
npm run build
npm run lint
```

## Limits and next steps

- The Indian test set is small, with only eight Critical examples.
- The CFPB-shaped benchmark is synthetic and should not be used for external performance claims.
- OCR for scanned PDFs and images is intentionally not included in the prototype.
- The in-memory bulk-job store is suitable for a demo, not production durability.
- A production implementation needs real data governance, privacy review, monitoring, authentication, durable jobs, and regulated integrations.

## License

This repository is shared for educational and prototype use. Add a formal license before broader distribution.
