Project: Sift, complaint severity triage for a fintech (prototype).
Always read docs/SPEC.md before starting a task and follow its phase order.
Rules:
- Work on one phase at a time. Stop after each phase and summarise what changed.
- Python 3.11, type hints, small functions, tests for every module in tests/.
- Never use Company response or Timely response? as model inputs (label leakage).
- Critical recall is the priority metric. Never report accuracy alone.
- All automation is simulated. No real emails, SMS or account actions.
- Every automated action and every override goes to the audit log and can be undone.
- Keep config (labeling, automation rules) in configs/*.yaml, not in code.
- Do not invent data or metrics. Print real numbers from real runs.
- Ask before adding a new dependency.

## Kokonut UI

This project installs components from Kokonut UI, a shadcn/ui registry.
The registry is set in `frontend/components.json` as `@kokonutui`.

- Before building an animated or interactive component from scratch, check
  Kokonut UI: https://kokonutui.com/llms.txt lists every component with a
  one-line description.
- Install with the shadcn CLI, never by pasting code:
  `npx shadcn@latest add @kokonutui/<name>`
  It writes `components/kokonutui/<name>.tsx` and installs its dependencies.
- Installed components are project code. Edit them in place rather than
  wrapping them.
- Any docs page is available as Markdown, with the full source, by adding
  `.md` to its URL, for example:
  https://kokonutui.com/docs/buttons/particle-button.md
