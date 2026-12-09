# Jenkins setup for AMY

Status: the pipeline is **written but not yet run on a real Jenkins**. Shell
stage scripts were checked with `bash -n`, and their commands were run locally.

## 1. Agent requirements

The Jenkins agent (or controller) needs these tools:

* Docker Engine with Compose v2
* Python 3.12
* Node.js 22 with npm
* git, bash, ssh

## 2. Plugins

Install these plugins:

* Pipeline
* Multibranch Pipeline
* Git
* Credentials Binding
* SSH Agent
* JUnit
* Timestamper

## 3. Credentials (Manage Jenkins → Credentials)

Never put the values in the repository.

| ID | Kind | Used for |
|---|---|---|
| `amy-registry` | Username with password | `docker login` to the container registry |
| `amy-deploy-ssh` | SSH username with private key | deploy user on the target hosts |
| `amy-dev-env` | Secret file | full `.env` for DEV (from `environments/dev/.env.example`) |
| `amy-stage-env` | Secret file | `.env` for STAGE |
| `amy-prod-env` | Secret file | `.env` for PROD |

## 4. Global variables (Manage Jenkins → System → Global properties)

Set these environment variables:

* `AMY_REGISTRY`: the registry/namespace, for example `registry.example.com/amy`
* `AMY_DEV_HOST`, `AMY_STAGE_HOST`, `AMY_PROD_HOST`: `user@host` of each target

## 5. Job

1. Go to **New Item → Multibranch Pipeline**.
2. Branch source: GitHub over HTTPS, using a GitHub App or a token stored as a Jenkins credential.
3. Script path: `AMY-Deployment/jenkins/Jenkinsfile`.
4. Discover branches: `dev`, `stage`, `prod`, `feature/*`, plus pull requests.
5. Create the group or user `amy-release-managers`. Only its members can approve production.

## 6. What each branch does

| Branch | Tests | Images | Push | Deploy |
|---|---|---|---|---|
| `feature/*`, PR | yes | build | no | no |
| `dev` | yes | build | yes | DEV, automatic |
| `stage` | yes | build | yes | STAGE, automatic |
| `prod` | yes | build | yes | PROD, **after manual approval** (times out after 24 h) |

## 7. Target hosts

Each target host needs Docker and Compose v2, plus a deploy user in the
`docker` group. `scripts/deploy.sh` copies the compose files and the
environment's `.env` to `~/amy/`, pulls the tagged images, runs
`docker compose up -d`, and waits on the health check.
