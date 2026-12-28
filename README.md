# Terraform environments

One long-lived branch (`main`) and one directory per environment. The pipelines are reusable workflows from [ismail-github-action](https://github.com/ismailyoussefyo/ismail-github-action). This repository contains no scripts.

| Directory | HCP workspace | After merge |
|---|---|---|
| `dev/` | `ismail-dev` | Fresh plan → apply → test |
| `staging/` | `ismail-staging` | Fresh plan → apply → test |
| `prod/` | `ismail-prod` | Fresh plan → manual approval → apply → health checks |

## Make a change

1. Create a short-lived `IEO-1234` or `feature/name` branch from `main`. The checks run when the branch is created and on every push to it: fmt, validate, TFLint, Checkov, Gitleaks and Terraform tests.
2. Change one environment directory and open a pull request to `main`. It shows the results of the latest push.
3. HCP Terraform starts the plan itself. Open it from the **Terraform Cloud** check, review it, then squash and merge.
4. For production, read the fresh plan in the **Deploy prod** run and approve the deployment.

To promote, copy all files from the previous environment except `environment.tf` and `tests/`. Staging must match the version successfully deployed to dev, and prod the one in staging. Settings that differ between environments belong in `environment.tf`.

## Set up

> The `deploy-*.yml` workflows apply saved plans, which HCP Terraform does not allow in workspaces connected to version control. They fail until the deployment part is changed.

### HCP Terraform

For each workspace:

- Use the **version control workflow** connected to this repository, with VCS branch `main`, remote execution and automatic speculative plans on.
- Set the working directory to `dev`, `staging` or `prod`, and trigger runs only for that directory: `/dev/**/*`, `/staging/**/*` or `/prod/**/*`.
- Turn auto-apply off.
- Set the Terraform variables `environment`, `account_id` and `topic_arn`, and AWS dynamic credentials.
- Enforce the `policies` directory as a Sentinel policy set. It blocks destroys and any change other than the alarm.

### GitHub

1. Add the repository variable `TFE_ORG` and the repository secret `TFE_PLAN_TOKEN`, which can plan but not apply.
2. Create the environments `dev`, `staging` and `prod`, restricted to the `main` branch. Give each a `TFE_APPLY_TOKEN` secret and the variables `MONITOR_ROLE_ARN` (read-only) and `ACCOUNT_ID`.
3. Add yourself as a required reviewer on `prod`. Leave **Prevent self-review** off while you are the only maintainer.
4. Enable squash merging and automatic deletion of head branches.
5. Import the rulesets [main](.github/rulesets/main.json), [main-review](.github/rulesets/main-review.json) and [creation](.github/rulesets/creation.json). Import [main-plan](.github/rulesets/main-plan.json) once the HCP plans pass, because it blocks merging until they do.

GitHub does not let authors approve their own pull requests, so `main-review` lets admins bypass only the review. Checks and the ban on direct pushes have no bypass. Remove the review bypass when a second code owner joins.

## Clean up the old layout

Close the old pull requests and delete the `dev` and `staging` branches and the `verified-*` environments.
