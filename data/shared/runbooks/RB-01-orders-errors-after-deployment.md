# RB-01: Orders errors after a deployment

Services: orders

## When to use

Customers cannot place orders, or `orders` returns error 500, and there was a recent deployment.

## Check

1. Compare the time of the first error with the deployment time.
2. Check whether the error in the logs matches what the deployment changed.
3. Check that `auth` and `payments` are healthy, because `orders` depends on both.

## Decide

- If errors began soon after the deployment and match the change, suggest a rollback.
- If errors began before the deployment, look for another cause.
- If `auth` or `payments` is unhealthy, start there.

## Needs approval

Rolling back the deployment.
