# RB-02: Widespread outage

Services: all

## When to use

Three or more services are unhealthy at once, or `auth` is down.

## Check

1. Find the service that the failing services all depend on.
2. Look for the earliest error across all services.
3. For `auth`, check whether its certificate has expired.

## Decide

- Treat it as one incident, not one for each service.
- Fix the shared service first. Restarting the others does not help while it is down.

## Needs approval

Restarting any service.
