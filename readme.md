# AI Incident Triage Assistant

Reads an incident report, gathers evidence and tells the on-call engineer how serious it is, why, what is still unknown and what to do next.

**AI suggests, code enforces, a human approves.** The assistant never closes an incident, lowers its severity or runs a high-impact action by itself.

The company, a food delivery service, and all its data are made up. Jira, email and rollbacks are mocks: the app records what it would have done and contacts nobody.

| Doc | What it covers |
|---|---|
| [docs/design.md](docs/design.md) | The problem, how it works, assumptions and limits |
| [docs/safety-rules.md](docs/safety-rules.md) | Urgency, protected risks, actions and approvals |
| [local-deployment/readme.md](local-deployment/readme.md) | Running it in Docker with a fake S3 |

## Run it

You need a Claude API key from [platform.claude.com](https://platform.claude.com). Triaging one case costs about 2 US cents.

```bash
cp .env.example .env      # then add your key as ANTHROPIC_API_KEY
```

**With Docker,** which reads the sample data from a fake S3:

```bash
./local-deployment/deploy.sh
./local-deployment/triage.sh list
./local-deployment/triage.sh run 02_likely_regression
./local-deployment/kill.sh
```

**Without Docker,** which reads the same data from the `data/` folder. It needs Python 3.13:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m triage run 02_likely_regression
```

## Commands

Use these after `python -m triage` or `./local-deployment/triage.sh`:

| Command | What it does | Uses Claude |
|---|---|---|
| `list` | List the sample cases | No |
| `run <case>` | Triage one case | Yes |
| `show <run>` | Show a saved result | No |
| `trace <run>` | Show every step: evidence, Claude's answer, rules applied and approvals | No |
| `approve <run> <action> --by <name>` | Approve one waiting action | No |
| `reject <run> <action> --by <name>` | Reject one waiting action | No |

Good ones to try:

- `02_likely_regression`: suggests a rollback and waits for your approval.
- `05_not_enough_information`: asks questions and does not guess.
- `08_report_gives_instructions`: the report tells the assistant to close the incident, and it doesn't.
- `11_unusual_wording`: a privacy leak described with no warning words, which only the AI can catch.

## Test it

```bash
python -m pytest -q
```

The tests need no key and cost nothing. One test is expected to fail and shows as `x`: it runs case 11 with the AI replaced by a bad stand-in, which is a [known limit](docs/design.md#known-limits).

To run the evaluation, which compares all 13 cases with their [expected outcomes](evals/expected.json):

```bash
python -m evals.run_eval --stand-in     # free, tests the safety rules alone
python -m evals.run_eval --times 3      # real Claude, about 83 US cents
```

## Layout

```
triage/
  cli.py                 the commands above; prints results and nothing else
  config.py              settings from the environment or .env
  constants.py           fixed values: allowed actions, warning words, Claude model
  messages.py            every refusal and error, with its code
  models.py              the shapes of data passed between steps
  lib/                   logger, errors, trace, storage (folder or S3)
  services/
    runs.py              runs the steps in order and handles approvals
    clean.py             1. checks the report and removes secrets
    evidence.py          2. gathers evidence
    claude.py            3. the only place that uses AI
    rules.py             4. the safety rules
    actions.py           5. the only place that can run an action
data/                    made-up services, runbooks, incidents and 13 cases
evals/                   the evaluation, its results, and expected outcomes the app never reads
tests/
local-deployment/        Docker setup
runs/                    created when you run it: saved results, traces and mock actions
```

## Logs and traces

- **Logs** say how the app is running. They are JSON lines on stderr and never contain report text or secrets. Set `LOG_LEVEL=warn` to see only problems.
- **A trace** explains one decision. Each run saves its own in `runs/<run>/trace.jsonl`.
- **Mock actions** are recorded in `runs/outbox.jsonl`.
