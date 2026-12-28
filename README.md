# Terraform environments

One long-lived branch (`main`) and one directory per environment. The pipelines are reusable workflows from [ismail-github-action](https://github.com/ismailyoussefyo/ismail-github-action). This repository contains no scripts.

All environments follow the same path: pull request → checks and peer review → merge → saved plan → manual apply → tests and monitoring.

## Make a change

1. Create a short-lived `IEO-1234` or `feature/name` branch from `main`.
2. Change one environment directory and open a pull request to `main`. The checks run when it opens and on every update: fmt, validate, TFLint, Checkov, Gitleaks and Terraform tests. HCP Terraform starts its own plan.
3. After peer review, squash and merge. The merge saves a plan in the **Deploy dev**, **Deploy staging** or **Deploy prod** workflow. Nothing is deployed yet.
4. Read the plan in the run summary. To deploy it, open the same workflow in the Actions tab, select **Run workflow** and choose **apply**.

The apply uses the saved plan and stops if the environment's files changed after it. Choose **plan** to save a new one.

Environments do not depend on each other, so an urgent fix can go straight to `prod`. Copy it to `dev` and `staging` afterwards. Settings that differ between environments belong in `environment.tf`.

## Tests and monitoring after an apply

Each apply runs against [LocalStack](https://docs.localstack.cloud/), a simulated AWS inside the GitHub runner, so the demo needs no AWS account. The run then:

1. checks that the deployed resources match the code
2. calls a sample Lambda function and checks its answer
3. checks that the CloudWatch alarm is `OK`
4. makes the function fail and waits for the alarm to fire
5. checks that the alert arrived

The simulated AWS is deleted when the run ends, so every plan starts from empty.

## Set up

### HCP Terraform

HCP Terraform plans pull requests and needs real AWS credentials. For each workspace:

- Use the **version control workflow** connected to this repository, with VCS branch `main`, remote execution and automatic speculative plans on.
- Set the working directory to `dev`, `staging` or `prod`, and trigger runs only for that directory: `/dev/**/*`, `/staging/**/*` or `/prod/**/*`.
- Turn auto-apply off.
- Set the Terraform variables `environment`, `account_id` and `topic_arn`, and AWS dynamic credentials.
- Enforce the `policies` directory as a Sentinel policy set. It blocks destroys and any change other than the alarm.

### GitHub

1. Enable squash merging and automatic deletion of head branches.
2. Import the rulesets [main](.github/rulesets/main.json), [main-review](.github/rulesets/main-review.json) and [creation](.github/rulesets/creation.json). Import [main-plan](.github/rulesets/main-plan.json) once the HCP plans pass, because it blocks merging until they do.

GitHub does not let authors approve their own pull requests, so `main-review` lets admins bypass only the review. Checks and the ban on direct pushes have no bypass. Remove the review bypass when a second code owner joins.

## Clean up the old layout

Close the old pull requests and delete the `dev` and `staging` branches and the `verified-*` environments.
