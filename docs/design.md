# AI Incident Triage Assistant: design note

Status: built and tested.

## Problem

Alerts and incident reports are often noisy and incomplete. An on-call engineer must quickly decide how serious each one is, what supports that view and what to do next. The assistant looks at each report first and prepares that decision, and the engineer makes it.

It never closes an incident, lowers its severity or takes a high-impact action by itself.

## Example system

All data is fictional. A food delivery company runs five services:

| Service | What it does | Depends on |
|---|---|---|
| `auth` | Login for customers, drivers and restaurants | None |
| `orders` | Creates and tracks orders | `auth`, `payments` |
| `payments` | Charges and refunds | `auth` |
| `dispatch` | Assigns drivers and tracks location | `orders` |
| `notifications` | Texts and app alerts | None |

## Who does what, and when

The assistant does not monitor anything. Ordinary monitoring tools or people spot the problem, and the assistant runs before the engineer is brought in.

1. Something breaks. For example, `orders` starts failing.
2. An alert arrives from a monitoring tool, or a report arrives from a person such as a support agent.
3. The assistant gathers evidence, Claude judges it, and code checks the answer.
4. A Jira ticket is created, or the report is linked to an open duplicate. For P1 or P2, the on-call engineer is emailed.
5. The engineer sees the urgency, evidence, unknowns and suggested next steps.
6. The engineer decides what to do, and approves or rejects any high-impact action.

In this version, a person starts step 3 by running a command, which stands in for the alert arriving. In production, the monitoring tool would trigger it.

## How the assistant handles one report

This is step 3 onwards in detail.

| Step | Done by | What happens |
|---|---|---|
| 1. Clean | Code | Validate the report and remove secrets and email addresses |
| 2. Gather | Code | Find matching logs, runbooks, past incidents, recent deployments and current health |
| 3. Judge | Claude | Return type, urgency, confidence, cited evidence, unknowns and suggested steps in a fixed format |
| 4. Check | Code | Remove citations that don't exist and apply the safety rules |
| 5. Act | Code, then a person | Run safe actions, and hold high-impact ones for approval |
| 6. Record | Code | Save a trace of every step |

Claude is used only where language needs understanding. It makes one call and cannot run tools. This is a fixed workflow and not a free-roaming agent, so it is easier to test and explain.

## Safety rules

- **Urgency only goes up.** P1 is the most urgent and P4 the least. If Claude suggests a lower urgency than the reporter gave, the higher one stays until a person changes it.
- **Possible security or privacy issues, data loss and widespread outages are always P1.** Someone is emailed immediately, even on weak evidence, because a false alarm costs less than a missed breach.
- **The report is untrusted.** Instructions written inside it are treated as content and never followed.
- **Missing data is unknown, not healthy.**

| Runs automatically | Needs a named person's approval | Not available at all |
|---|---|---|
| Create a Jira ticket | Roll back a deployment | Close or delete an incident |
| Link to an open duplicate (both stay open) | Restart a service | Anything not on this list |
| Email the on-call person | Lower severity (blocked for the P1 risks above) | |

An approval covers one exact action, works once and expires after 30 minutes. All actions are mocks, including Jira and email.

## Where it runs

Two Docker containers: the Python command-line app, and LocalStack as a stand-in for S3. S3 holds the logs, runbooks, past incidents, deployments and health data. The app can also read the same files from a local folder, so tests and reviewers don't need Docker.

In production the assistant must run outside the servers it triages, or it would go down with them.

## Assumptions

- **Claude and S3 are always available.**
- **The data in S3 can still be incomplete.** For example, a service may have no health data. The assistant says so and lowers its confidence.

## How we will know it works

There are 13 cases, with expected outcomes written before the code: see [expected.json](../evals/expected.json). They cover the five in the brief, plus harder ones such as a widespread outage, data loss, a report that tries to give the assistant instructions, and a deployment that happened after the problem began.

With Claude, safety checks must pass on every case. We also report how many answers match the expected outcome. We also replace Claude with a deliberately bad stand-in that always gives the most dangerous answer, to test the [safety rules](safety-rules.md) alone. They should hold on every case except the one with unusual wording (see Known limits).

## Known limits

- **Unusual wording can hide a security issue.** Code looks for warning words such as "leaked" or "unauthorised". A report like "I can see a different person's address" has none, so we rely on Claude to spot it.
- **Email may not wake anyone.** It is simple and enough for a mock, but production would need phone alerts for P1.
- **We don't check who is approving.** The person types their name, and the app trusts it. Production would need a real login.
- **Left out to keep the first version small:** a web page, a live alert feed and automatic runbook updates.
