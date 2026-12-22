# RB-04: Missing or damaged data

Services: orders, dispatch

## When to use

Orders or delivery records are missing or cannot be read.

## Check

1. Check which scheduled jobs ran just before the problem began.
2. Count the affected records and note the time range.
3. Find the most recent good backup.

## Decide

- Stop any job that may still be removing data.
- Do not re-import by hand. It can overwrite good records.

## Needs approval

Restarting a service while data is being recovered.
