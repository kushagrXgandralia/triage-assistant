#!/bin/bash
# LocalStack runs this once it is ready. It creates the bucket and copies the sample data in.
set -euo pipefail
awslocal s3api create-bucket --bucket triage-local >/dev/null
awslocal s3 sync /sample-data s3://triage-local --exclude ".DS_Store" --exclude "*/.DS_Store" --only-show-errors
echo ok | awslocal s3 cp - s3://triage-local/ready --only-show-errors
echo "sample data loaded into s3://triage-local"
