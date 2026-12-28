# Terraform branch promotion

Production uses the `main` branch and the `prod` environment. Open a pull request at each stage and choose **Create a merge commit**. Passing checks allows a merge. It does not automatically merge the PR.

| Source | Target | Peer approvals | Required evidence |
|---|---|---:|---|
| `IEO-123` or `feature/name` | `dev` | 0 | Allowed source and passing CI |
| `dev` | `staging` | 0 | Passing CI and successful `verified-dev` deployment |
| `staging` | `main` | 1 | Passing CI and successful `verified-staging` deployment |

Ticket branches use exactly three digits. The [workflow](.github/workflows/pipeline.yml) checks the source and rejects forks. GitHub branch rulesets enforce PRs, approvals and required checks. Keep dev and staging after merging. All branches use the same pinned Terraform module and separate HCP workspaces named `ismail-dev`, `ismail-staging` and `ismail-prod`.

## Activate GitHub rules once
kkx
Committing JSON alone does not activate repository settings. An administrator can use GitHub's built-in controls.
dd
1. Under **Settings → General**, enable merge commits and disable automatic deletion of head branches. Keep `main` as default. Ensure `dev`, `staging` and `main` exist.
2. Under **Settings → Environments**, create `verified-dev`, `verified-staging` and `verified-prod`. Restrict each to its matching branch (`dev`, `staging`, `main`). These are status markers. Leave secrets and reviewers empty. Use separate environments for real credentials.
3. Open **Settings → Rules → Rulesets → New ruleset → Import a ruleset**. Import [dev](.github/rulesets/dev.json), [staging](.github/rulesets/staging.json) and [main](.github/rulesets/main.json) separately. Check the target, set enforcement to **Active**, and save each. The optional [creation rule](.github/rulesets/creation.json) limits new branch names to ticket and feature patterns.
4. Confirm each target requires `Workspace quality gate` and its own `Promotion source for <branch>` from GitHub Actions. Check for overlapping classic protection or organization rules. A zero-approval rule cannot override another rule requiring a reviewer. Leave bypass disabled. On main the PR author cannot provide the required independent approval.
5. Leave `ENABLE_DEPLOYMENTS` unset for the demo. Merge the workflow change through a PR into dev first. Wait for the successful dev push and its deployment marker. Then open dev → staging, wait for staging verification, and finally open staging → main. A previous failed push does not create a marker.

## Resolving a promotion conflict

If GitHub reports a conflict between staging and main, start a feature branch
from the current dev tip and reconcile main there. Review the resulting diff
against dev, including any production-only fixes. Merge the feature PR into
dev, verify its push, then promote dev to staging using a merge commit.
The open staging → main PR updates automatically. This keeps conflict
resolution in the tested path and preserves the staging merge's dev parent.

## How a promotion is checked

The source check runs before the reusable Terraform CI workflow. The quality gate requires CI and repository tests. A promotion must preserve the source tree. After a successful push drill or live deployment, the verification job records a GitHub deployment for that revision. The next branch's ruleset requires this deployment. Manual drills do not create markers.

For a failure demo, set `DEMO_FAIL_STAGE=dev` and `DEMO_FAIL_STEP=health` before merging a ticket PR. The failed dev push leaves staging blocked. Clear the variables and merge a passing fix through dev. Check the new deployment under **Actions**. Avoid direct pushes and squash or rebase merges.

## Live setup after the demo

- Connect each HCP workspace to its listed branch. Set the branch explicitly,
  leave the working directory blank, enable speculative plans and run on all changes.
  Disable auto-apply and run-trigger auto-apply. Set environment, account_id and
  topic_arn as Terraform variables. Configure AWS dynamic credentials separately
  per workspace, the existing Lambda and regional SNS topic, and enforce the
  policies directory as a Sentinel policy set. Check existing state before migration.
- Set TFE_ORG and repository secret TFE_READ_TOKEN for read access across the
  three workspaces. Restrict GitHub environments dev, staging and prod to dev,
  staging and main respectively. Leave dev and staging without deployment reviewers. The production PR already requires one approval. Adding a reviewer to the prod environment creates a second approval step. Each environment needs its own scoped TFE_APPLY_TOKEN
  secret and MONITOR_ROLE_ARN, ACCOUNT_ID and TOPIC_ARN variables.
  Restrict AWS OIDC monitoring roles to read-only access for that environment.
  Developers must lack direct HCP apply, AWS write and protection bypass rights.
- Set ENABLE_DEPLOYMENTS to true only after setup. Start with a fresh dev PR.
  For live promotions the workflow uses the GitHub CLI to retrieve upstream HCP run IDs from verified push jobs. Demo runs cannot authorize real applies. The controller verifies HCP run metadata,
  plan and policy results, then rechecks upstream runs after approval. AWS alarm
  health must pass before the verification job succeeds. Watch Actions push runs
  per branch for failed applies and health checks. No StatsD dependency.
