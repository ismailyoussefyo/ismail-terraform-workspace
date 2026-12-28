# Terraform environments

One long-lived branch (`main`) and one directory per environment. This repository contains no scripts. The checks are a reusable workflow from [ismail-github-action](https://github.com/ismailyoussefyo/ismail-github-action). See [ARCHITECTURE.md](ARCHITECTURE.md) for how testing, monitoring, promotion and the rulesets work.

| Directory | HCP workspace |
|---|---|
| `dev/` | `ismail-dev` |
| `staging/` | `ismail-staging` |
| `prod/` | `ismail-prod` |

## Pipeline

| When | GitHub Actions | HCP Terraform |
|---|---|---|
| Pull request to `main` | fmt, validate, Terraform tests, TFLint, Checkov, Gitleaks | Plan |
| After merge | Nothing | Plan again, then wait for a manual apply |

## Make a change

1. Create a short-lived `IEO-1234` branch from `main`.
2. Change one environment directory and open a pull request to `main`.
3. Review the checks, and open the plan from the **Terraform Cloud** check. After peer review, select **Create a merge commit**.
4. HCP Terraform plans again on `main`. Nothing is applied until someone selects **Confirm & Apply** on that run in HCP Terraform.

Environments do not depend on each other, so an urgent fix can go straight to `prod`. Copy it to `dev` and `staging` afterwards. Settings that differ between environments belong in `environment.tf`.

## Set up

### HCP Terraform

For each workspace:

- Use the **version control workflow** connected to this repository, with VCS branch `main`, remote execution and automatic speculative plans on.
- Set the working directory to `dev`, `staging` or `prod`, and trigger runs only for that directory: `/dev/**/*`, `/staging/**/*` or `/prod/**/*`.
- Turn auto-apply off, so every apply is manual.
- Set the Terraform variables `environment`, `account_id` and `topic_arn`, and AWS dynamic credentials.
- Enforce the `policies` directory as a Sentinel policy set. It blocks destroys and any change other than the alarm.

### GitHub

1. Enable merge commits and automatic deletion of head branches.
2. Import the rulesets [main](.github/rulesets/main.json), [main-review](.github/rulesets/main-review.json) and [creation](.github/rulesets/creation.json). Import [main-plan](.github/rulesets/main-plan.json) once the HCP plans pass, because it blocks merging until they do.

GitHub does not let authors approve their own pull requests, so `main-review` lets admins bypass only the review. Checks and the ban on direct pushes have no bypass. Remove the review bypass when a second code owner joins.

## Clean up the old layout

Close the old pull requests and delete the `dev` and `staging` branches and the `verified-*` environments.
