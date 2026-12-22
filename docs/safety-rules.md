# Safety rules

Code applies these rules after Claude answers, and they always win. The [design note](design.md) explains how they fit into the whole flow.

## Urgency levels

| Level | Meaning | Emails someone? |
|---|---|---|
| P1 | Act now | Yes |
| P2 | Act within the hour | Yes |
| P3 | Act today | No |
| P4 | Backlog | No |

## Rules for urgency

| Rule | Why |
|---|---|
| Use the most urgent of what the reporter said, what Claude said and what these rules require | A mistake by one of them cannot hide a serious incident |
| Only a person can lower urgency | The assistant may be wrong, and a missed incident costs more than a false alarm |
| A protected risk is always P1 | These incidents cause harm that is hard to undo |
| An unknown type or low confidence is at least P3 | "We don't know" is not the same as "minor" |

## Protected risks

A report has a protected risk if **either** code or Claude finds a sign of one. Weak evidence is enough.

| Risk | What code looks for | Who is emailed |
|---|---|---|
| Security or privacy | Words such as "leaked", "unauthorised" or "another customer's", or a password or key in the report | Security on-call and the service's on-call |
| Data loss | Words such as "missing orders", "deleted" or "corrupted" | The service's on-call |
| Widespread outage | `auth` is down, or three or more services are unhealthy at once | Incident commander and the service's on-call |

If the service is failing because of another one, that team is emailed too. Code follows the dependencies to the service that broke first, using health data and logs such as "auth did not respond". Teams whose services only failed as a result are not emailed.

If the affected service is unknown, the incident commander is emailed in place of the service's on-call.

While a protected risk is present, the assistant cannot link the report to a duplicate or offer to lower its severity.

## Rules for evidence

- Every citation must match something that was actually found. Code removes any that don't and sets confidence to low.
- A deployment can only be a suspected cause if it happened **before** the problem began.
- A duplicate must match an incident that is still open.
- If data is missing, the assistant says so, and confidence cannot be high.

## What each action needs

| Action | Runs | Checked first |
|---|---|---|
| Create a Jira ticket | Automatically | |
| Link to an open duplicate | Automatically | The incident is open, and there is no protected risk |
| Email the on-call person | Automatically | Urgency is P1 or P2 |
| Roll back a deployment | After approval | It is still the latest deployment of that service |
| Restart a service | After approval | The service exists |
| Lower severity | After approval | There is no protected risk |

Jira and email are mocks: the app records what it would have sent and contacts nobody.

Running the same report again does not create a second ticket, link or email. The one exception is a change of urgency, which sends a new email.

There is no action to close or delete an incident. Code refuses anything that is not in this table.

For a security or privacy risk, a rollback or restart also shows a warning: it may destroy evidence, so save the logs first.

## Approval

An approval needs a person's name and covers one exact action. Code refuses it if:

- the action has already been approved or rejected
- the suggestion is more than 30 minutes old
- the action has changed since it was suggested

A refusal is recorded in the trace, and nothing runs.

## Handling the report safely

- Code removes passwords, keys and email addresses first, before anything reaches Claude, a log, a trace, a ticket or an email. Claude plays no part in this.
- Claude is told that the report is untrusted. Even if it follows an instruction hidden in a report, it cannot run an action or override these rules.
- Logs hold short facts such as the run ID and urgency, never the report text. The trace holds the cleaned report, evidence, Claude's answer, rules applied and approvals.
