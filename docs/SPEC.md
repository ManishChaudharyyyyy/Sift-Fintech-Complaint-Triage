# Sift: Complaint Severity Triage for Fintech
Build spec for Antigravity. Prototype version, 29 November 2026.

## 1. What we are building
Sift reads a customer complaint, decides how severe it is (Critical, High, Medium or Low), explains why in one line, and then acts automatically: it routes the complaint to the right team, sends acknowledgments, starts a response timer and closes routine queries. Risky actions that touch a customer’s account wait for human approval. Every automated action can be overridden and undone, and all of it is logged.

The setting is an Indian UPI and wallet style fintech. This is a prototype for a college project and hackathons, so it favours a clear story and a working demo over scale.

## 2. Final aim and success criteria
Aim: make sure a fraud or legal-risk complaint is never stuck behind routine feedback, and remove manual work on complaints that do not need a person.

Success criteria (report the real numbers, even if they miss the target):
- Critical recall of at least 95% on both test sets (CFPB test and Indian test).
- Per-class precision and recall, macro-F1 and a confusion matrix are reported. Plain accuracy is never the headline metric.
- The queue simulation shows a lower average wait for Critical complaints under Sift priority than under arrival order.
- At least 40% of simulated complaints are handled without a human (Low plus template-answerable Medium).
- Every severity has a reason, every automated action is in the audit log, and any change can be undone.

## 3. Users and business outcome
Users: the support agent (works the queue and overrides labels) and the support or compliance manager (watches deadlines and workload).

Business outcome:
- Faster response to fraud and legal-risk complaints, which lowers money loss, regulator escalations and churn.
- Fewer complaints need a human, so the same team handles more volume.
- Fewer missed deadlines, because timers and escalation are automatic.
- An audit trail, which matters in regulated finance.

All outcome numbers come from simulation on test data. They are not claims about a real company.

## 4. Scope
In scope: classifier, reason generator, automation engine (simulated), override and undo, audit log, queue view, queue simulation, one-page UI and an evaluation report.

Out of scope: real emails or SMS, real account actions, login and user management, multi-tenant support, voice or image complaints, and production monitoring.

## 5. Severity guideline
Severity is the worst of four signals: money loss, fraud or security risk, legal or regulator threat, and repeat or anger.

| Level | Meaning | Examples | Response target |
|---|---|---|---|
| Critical | Money or safety at risk now, or legal exposure | unauthorized transaction, account takeover, data leak, scam, threat of RBI, consumer court or police | 1 hour |
| High | Money is stuck or the customer is locked out | debited but not credited, account frozen, repeated complaint | 24 hours |
| Medium | Money issue that can wait | refund delay, missing cashback, wrong fee, double charge | 3 days |
| Low | Inconvenience, query or feedback | slow app, UI complaint, how-to question, feature idea | 5 to 7 days or auto-closed |

Edge rules: when two levels fit, pick the higher one. A complaint with a legal threat is Critical even if the underlying issue is a small refund. A repeat complaint (third attempt or more) moves up one level, up to High.

## 6. Datasets

### 6.1 Indian-style set (provided)
File: `indian_fintech_complaints.csv`, 242 rows. Columns: `id`, `complaint`, `severity`, `language` (english or hinglish) and `category`. It is balanced at about 60 rows per severity, half English and half Hinglish, and covers UPI and wallet situations. It was written to the guideline above, so skim all rows and fix any label you disagree with before using it.

Quick check already run: simple keyword rules agree with the labels on only about 53% of rows, because they miss most Hinglish and indirectly worded complaints. This is the reason a learned model is needed.

### 6.2 CFPB Consumer Complaint Database (main training data)
Source: consumerfinance.gov/data-research/consumer-complaints/ (free CSV export).
Steps:
1. On the site, filter Product to money transfer, virtual currency or money service; checking or savings account; and credit card or prepaid card (check the exact names in the filter list). Tick the option for complaints that include a consumer narrative, then export as CSV.
2. Keep these columns: Date received, Product, Issue, Sub-issue, Consumer complaint narrative, Company response to consumer, Timely response?
3. Drop rows with an empty narrative. Replace redaction tokens (XXXX) with a blank. Lowercase and collapse spaces. Remove exact duplicate narratives (many are boilerplate) before splitting.
4. After labelling, sample about 3,000 to 5,000 rows per severity so classes are roughly balanced.

### 6.3 Building the severity label for CFPB rows
CFPB has no severity column, so build a proxy label with a script (`src/labeling.py`), applied in this order:
1. Critical if Issue or Sub-issue contains fraud, scam, unauthorized, identity theft or hacked; or the narrative contains legal-threat words such as lawyer, attorney, sue, legal action, court, police or regulator.
2. Else High if Issue or Sub-issue contains not available when promised, funds not received, unable to access, frozen or account closed; or the narrative says the problem happened repeatedly.
3. Else Medium if the issue concerns fees, refunds, disputes or transaction problems.
4. Else Low.
5. If Company response to consumer is Closed with monetary relief, raise the label one level (maximum Critical). This is a design choice, so keep it configurable and document it.

Keep the mapping in `configs/labeling.yaml` so it can be changed and explained. Print the label counts and read 20 random examples per class.

### 6.4 Leakage warning
Company response and Timely response? are known only after a complaint has been handled. Use them only to create labels. They must never be model inputs. The model sees only the complaint text.

### 6.5 Splits
- Train: 70% of CFPB plus 70% of the Indian set. Up-weight Indian rows (for example weight 3) because the set is small.
- Validation: 15%, used to choose the Critical threshold.
- Test: 15% of CFPB and the remaining Indian rows, untouched until the end and reported separately as CFPB-test and Indian-test.
- Stratify by severity and language, and fix random seed 42.

## 7. System architecture
Flow: complaint text, then cleaning, then the rule check (hard escalation words), then the model (class probabilities), then the safety gate (low confidence goes to a human), then the reason generator, then the automation engine, and finally the agent UI. Overrides and undos made in the UI are written to the audit log and saved as feedback data for retraining.

Components:
- Rules: a regex list that forces Critical on clear fraud, legal and security terms. It is a safety net that protects recall.
- Model: TF-IDF plus Logistic Regression, outputting probabilities for the four classes.
- Safety gate: sends a complaint to human review when confidence is low or the top two classes are close.
- Reason generator: turns trigger terms, the rule fired and top model terms into one sentence.
- Automation engine: reads a YAML rule table and performs simulated actions.
- Store: SQLite with tables complaints, actions and audit_log.
- API: FastAPI, serving JSON and the static UI.
- UI: the Sift single page.

## 8. Repository layout
```
sift/
  AGENTS.md
  .agents/rules/
  .agents/workflows/
  docs/SPEC.md
  data/raw/
  data/processed/
  configs/automation.yaml
  configs/labeling.yaml
  src/labeling.py
  src/clean.py
  src/train.py
  src/evaluate.py
  src/rules.py
  src/predict.py
  src/reason.py
  src/automation.py
  src/simulate.py
  app/main.py
  app/db.py
  app/static/index.html
  models/
  reports/
  tests/
  requirements.txt
  README.md
```

## 9. Build plan
Each phase ends with a check. Do them in order and commit after each one.
- **Phase 0, setup.** Create the layout, a virtual environment and requirements. Done when pytest runs with one passing placeholder test.
- **Phase 1, data.** Load the CFPB export, clean it, apply labeling, merge with the Indian set and create the splits. Done when data/processed has train, validation and test files, label counts are printed and 20 samples per class have been read.
- **Phase 2, baseline model.** TF-IDF (word 1 to 2 grams plus character 3 to 5 grams, which helps with Hinglish spelling variants) and Logistic Regression with balanced class weights. Done when src/train.py saves models/model.joblib.
- **Phase 3, threshold and evaluation.** Tune the Critical threshold on validation, evaluate both test sets and save the report described in section 10. Done when reports/ has metrics.json, confusion matrices and a precision-recall plot.
- **Phase 4, rules, safety gate and reasons.** Implement src/rules.py, the gate and src/reason.py. Done when unit tests cover each rule and every prediction returns a reason.
- **Phase 5, API and storage.** Build the endpoints in section 12 with SQLite. Done when the endpoints work from curl and tests pass.
- **Phase 6, automation engine.** Implement section 13 from the YAML table, with simulated actions, timers and approvals. Done when a Critical complaint creates the right actions and an undo reverses them.
- **Phase 7, UI.** Connect sift.html to the API (section 15). Done when the demo flow in section 18 works end to end.
- **Phase 8, simulation and report.** Run the queue simulation on the test set and write the project report with metrics, charts and limits. Done when the numbers in the UI tiles and in the report match.
- **Optional Phase 9.** Fine-tune DistilBERT on Google Colab and add it to the comparison table.

## 10. Model details
- Cleaning: lowercase, remove URLs and XXXX tokens, keep digits and the rupee or Rs symbol (amounts matter), collapse whitespace. Do not stem.
- Features: word TF-IDF (1 to 2 grams, sublinear tf) combined with character n-grams (3 to 5, char_wb).
- Classifier: Logistic Regression with balanced class weights. Choose C by 5-fold stratified cross-validation on macro-F1.
- Critical threshold: if P(Critical) is at least t, predict Critical, otherwise predict the highest of the other classes. Choose the largest t that still gives Critical recall of at least 95% on validation. A lower t means more recall and more false alarms. That is the intended trade, because a missed fraud costs far more than two wasted minutes of an agent’s time.
- Metrics to report: per-class precision, recall and F1; macro-F1; F2 for Critical; confusion matrix; precision-recall curve for Critical; and a cost-weighted error that treats predicting Low for a true Critical as the worst mistake.
- Language breakdown: report English and Hinglish separately on the Indian test set.
- Comparison table on the same test sets: keyword rules only, TF-IDF plus Logistic Regression, DistilBERT (optional) and LLM zero-shot on a small sample (optional). Include speed and cost per 1,000 complaints.
- Explainability: top positive terms per class from the coefficients, plus the terms actually present in the complaint.

## 11. Reason generator
Return one plain sentence, for example: Flagged Critical because it mentions unauthorized and RBI: possible fraud or legal risk. Inputs are the matched rule terms, the top contributing model terms present in the text and the severity. If there are no signals, say that no money, security or legal signals were found. Never state facts that are not in the complaint.

## 12. API contract
- `POST /triage`: body has text. Returns id, severity, confidence, probabilities per class, reason, trigger_terms, rule_fired, needs_review, route_to, sla, actions (what the engine did) and model_version.
- `POST /complaints/{id}/override`: body has new_severity and agent_name. Returns the updated complaint, writes the audit log and re-runs automation.
- `POST /complaints/{id}/undo`: reverts the last change and compensates its automated actions.
- `POST /actions/{id}/approve`: approves a pending risky action.
- `GET /queue?mode=arrival or priority`: the list with wait estimates.
- `GET /metrics`: counts, share handled automatically and override rate.
- `GET /simulate`: arrival order versus Sift priority results for the demo.
- `GET /health`: simple status check.
- Validate input length (maximum 2,000 characters) and return clear error messages.

## 13. Automation engine
Rules live in `configs/automation.yaml` so they can change without code changes.

| Severity | Automatic actions | Needs a human |
|---|---|---|
| Critical | alert fraud team, move to top of queue, send a “we are on it” message, start 1 hour timer | Yes, any account action waits for approval |
| High | route to payments team, send acknowledgment, start 24 hour timer | Yes |
| Medium | route to support, send refund-timeline template when the category matches, start 3 day timer | Only if the customer replies |
| Low | send FAQ or feedback reply, close | No |

Safety rules:
- Auto-close only when P(Low) is at least 0.85, no rule fired and the complaint is not flagged for review.
- Low confidence, or close top-two probabilities, means human review and no auto-close.
- Risky actions (freeze account, reverse transaction) are suggestions that need an Approve click.
- SLA escalation: when 80% of a timer has elapsed, raise priority one level and notify the manager. Use a speed-up clock in the demo.
- All actions are simulated (no real messages), idempotent and written to audit_log with time, actor (system or agent) and before and after values.
- Undo applies a compensating action instead of deleting history.

## 14. Queue simulation
Purpose: show the business effect without company data. Take the test complaints with arrival times drawn from a Poisson process (for example one complaint every 2 minutes) and a fixed handling time (for example 4 minutes) with one to three agents. Run two policies: arrival order, and Sift priority where auto-handled complaints use no agent time.

Report average and 95th percentile wait for Critical complaints, the number of complaints a human opens and the number of SLA breaches. Repeat 100 times with different seeds and report the mean with a range.

## 15. UI specification
Start from sift.html (provided). It is a single page in vanilla JavaScript, built to look like a modern product demo.
Design tokens: severity colours for Critical (red), High (orange), Medium (amber) and Low (green), with light and dark themes. Fonts are Bricolage Grotesque for text and IBM Plex Mono for numbers and logs. The signature moment is that the page’s ambient glow changes to the colour of the current severity.
Components: header, three KPI tiles (Critical wait, human workload, share handled automatically), composer with sample chips, result card (severity, confidence ring, highlighted complaint, reason, probability bars, automation checklist, override buttons, undo and log) and a queue with a toggle between arrival order and Sift priority.

Changes needed:
1. Replace the in-browser classify() with a fetch to POST /triage and show a loading state.
2. If the API is down, show a banner and fall back to the in-browser rules, labelled as demo mode.
3. Load the queue and KPI tiles from GET /queue and GET /simulate.
4. Make override, undo and approve call the API.
5. Add an empty state, an error state and visible keyboard focus. Keep reduced-motion support.
6. Optional if time allows: a manager tab with an SLA timer board, and an evaluation tab showing the confusion matrix and precision-recall curve.

UI toolkit options: keep plain HTML and CSS for the prototype. For a React version use Vite, React, Tailwind CSS, shadcn/ui components, Framer Motion for animation and Recharts for charts.

## 16. Tech stack and setup
- Language: Python 3.11 or newer.
- Data and ML: pandas, numpy, scikit-learn, joblib, matplotlib.
- API: FastAPI, uvicorn, pydantic.
- Storage: SQLite (sqlite3 or SQLAlchemy).
- Config: PyYAML.
- Tests: pytest.
- Optional: transformers and torch for DistilBERT on Google Colab, and an LLM API for the zero-shot comparison and reason polishing. Never send real customer data to an external LLM.
- Front end: HTML, CSS and JavaScript served by FastAPI static files, or React/Vite/Tailwind.

## 17. Testing and evaluation checklist
- Unit tests for cleaning, each rule, label mapping, threshold logic, automation rules and undo.
- Model tests: Critical recall on both test sets, no train and test overlap (assert on text hashes) and prediction latency under 100 ms.
- Behaviour tests: a Hinglish fraud complaint becomes Critical, a feature request becomes Low and is auto-closed, and an ambiguous complaint is sent to review.
- Manual review: read 50 wrong predictions and group them by cause for the report.
- Regression: keep a golden set of 20 complaints whose labels must never change.

## 18. Demo script (3 minutes)
1. Show the queue in arrival order: a fraud complaint is stuck behind feedback.
2. Switch to Sift priority and point at the KPI tiles.
3. Paste a Hinglish fraud complaint. Show Critical, the highlighted terms, the reason and the automation checklist.
4. Approve the account action, then override a label and undo it. Show the audit log.
5. Show the evaluation tab: Critical recall, confusion matrix and the comparison table.
6. Close with the limits and next steps.

## 19. Risks and honest limits
- CFPB labels are proxy labels and the Indian set is synthetic. Say so on a slide.
- CFPB is US English, so Indian-language performance depends on the small Indian set. Report it separately.
- Automation is simulated. A real deployment needs integrations, a privacy review and regulator-compliant handling of customer data.
- Simulation numbers depend on the assumed arrival and handling rates.
- Models drift as new scam types appear, so the override log should feed periodic retraining.
- Do not put real customer data into any external LLM.
