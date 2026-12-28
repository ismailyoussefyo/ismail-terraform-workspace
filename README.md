# Terraform environments

One long-lived branch (`main`) and one directory per environment. The pipelines are reusable workflows from [ismail-github-action](https://github.com/ismailyoussefyo/ismail-github-action). This repository contains no scripts.

| Directory | HCP workspace | After merge |
|---|---|---|
| `dev/` | `ismail-dev` | Fresh plan → apply → test |
| `staging/` | `ismail-staging` | Fresh plan → apply → test |
| `prod/` | `ismail-prod` | Fresh plan → manual approval → apply → health checks |

## Make a change

1. Create a short-lived `feature/name` or `IEO-123` branch from `main`.
2. Change one environment directory and open a pull request to `main`.
3. Review the plan posted as a comment, then squash and merge.
4. For production, read the fresh plan in the **Deploy prod** run and approve the deployment.

To promote, copy all files from the previous environment except `environment.tf` and `tests/`. Staging must match the version successfully deployed to dev, and prod the one in staging. Settings that differ between environments belong in `environment.tf`.

## Set up

### HCP Terraform

For each workspace:

- Use the **CLI-driven workflow** (disconnect version control) with remote execution. Saved plans do not work in workspaces connected to a repository.
- Leave the working directory blank and turn auto-apply off.
- Set the Terraform variables `environment`, `account_id` and `topic_arn`, and AWS dynamic credentials.
- Enforce the `policies` directory as a Sentinel policy set. It blocks destroys and any change other than the alarm.

### GitHub

1. Add the repository variable `TFE_ORG` and the repository secret `TFE_PLAN_TOKEN`, which can plan but not apply.
2. Create the environments `dev`, `staging` and `prod`, restricted to the `main` branch. Give each a `TFE_APPLY_TOKEN` secret and the variables `MONITOR_ROLE_ARN` (read-only) and `ACCOUNT_ID`.
3. Add yourself as a required reviewer on `prod`. Leave **Prevent self-review** off while you are the only maintainer.
4. Enable squash merging and automatic deletion of head branches.
5. Import the rulesets [main](.github/rulesets/main.json), [main-review](.github/rulesets/main-review.json) and [creation](.github/rulesets/creation.json).

GitHub does not let authors approve their own pull requests, so `main-review` lets admins bypass only the review. Checks and the ban on direct pushes have no bypass. Remove the review bypass when a second code owner joins.

## Migrate from the dev and staging branches

1. Merge the new workflows into `ismail-github-action`, then set the commit SHA in `.github/workflows` to the merged commit.
2. Complete the setup above, except the rulesets. Discard any HCP run waiting for confirmation.
3. Open the migration pull request. Each plan should show no unexpected changes.
4. Delete the old rulesets, including `Require Terraform Cloud plan`, and import the new ones. Then merge.
5. The merge starts all three deployments. Staging and prod stop until the previous environment is deployed. Run **Deploy staging**, then **Deploy prod**, from the Actions tab.
6. Close the old pull requests and delete the `dev` and `staging` branches and the `verified-*` environments.
