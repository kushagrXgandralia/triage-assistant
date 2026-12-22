# Local deployment

Runs the assistant in Docker with a fake S3. You need Docker with Compose, and a `.env` file in the folder above (see the [main readme](../readme.md#run-it)).

```bash
./deploy.sh                       # build, start the fake S3 and load the sample data
./triage.sh list                  # run any app command
./triage.sh run 02_likely_regression
./kill.sh                         # stop and remove everything except your saved runs
```

All four work from any folder and are safe to run again.

## What runs

| Container | Job |
|---|---|
| `localstack` | A fake AWS that offers only S3. It keeps running until you use `kill.sh` |
| `triage` | The app. It starts for one command, then stops |

- **The data** comes from `../data`. After changing a file there, run `./deploy.sh` again to reload it.
- **Results** are saved to `../runs`, so an action suggested in one command can be approved in the next.
- **The app uses the normal AWS library.** `AWS_ENDPOINT_URL` in [docker-compose.yml](docker-compose.yml) points it at the fake S3. The AWS credentials there are dummies.

## Look inside the fake S3

```bash
docker compose exec localstack awslocal s3 ls s3://triage-local --recursive
```

## If something goes wrong

| Problem | Try |
|---|---|
| "Docker is not running" | Start Docker Desktop, then run `./deploy.sh` again |
| `E-201` or `E-202` | Check `ANTHROPIC_API_KEY` in `.env` |
| `E-204`, S3 could not be read | Run `./deploy.sh` again |
| `deploy.sh` waits and then fails | `docker compose logs localstack` |
