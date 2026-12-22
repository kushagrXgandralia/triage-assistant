# RB-05: Slow driver location updates

Services: dispatch

## When to use

Driver locations on the map are more than 30 seconds behind.

## Check

1. Check whether it is the lunch peak, 12:00 to 14:00 UTC.
2. Check whether the delay is falling.
3. Check that drivers are still being assigned to orders.

## Decide

- During the lunch peak, a delay under 60 seconds is known and clears by itself.
- If the delay passes 60 seconds or continues after 14:00, treat it as a new problem.

## Needs approval

Restarting `dispatch`, because drivers lose their current route.
