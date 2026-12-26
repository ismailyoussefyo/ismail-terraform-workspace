# Terraform branch promotion

Use merge commits throughout. Feature PRs target dev. Open the next PR only after
the source branch's push workflow succeeds. Each merge deploys one environment.

| PR | HCP workspace | environment variable in Terraform |
|---|---|---|
| feature/* or IEO-123 → dev | ismail-dev | dev |
| dev → staging | ismail-staging | staging |
| staging → main | ismail-prod | prod |

All branches use the repository root and the same separately versioned Git module.
Promote a module update by changing the pinned commit in main.tf on a feature branch.
Each HCP workspace keeps its own state. Never merge main back into staging to update it.

## Staged setup

Publish the migration branch before installing rules. Run
`sh scripts/require_promotion.sh --defer-main` to install dev and staging merge
protections and the repository-wide new branch naming rule. Existing main
protections stay in place. The workflow still checks PRs targeting main.
After promotion, run `sh scripts/require_promotion.sh` to include main.

## Before the first PR

1. Keep ENABLE_DEPLOYMENTS unset. Disable automatic head branch deletion, enable
   merge commits and seed missing dev and staging branches from main. Keep main as default.
2. As a GitHub repository administrator run `sh scripts/require_promotion.sh`.
   This uses .github/rulesets/main.json as a template for three target-specific
   rulesets and restricts new remote branch names to `feature/<name>` or `IEO-` followed by exactly three digits. Local branches
   and existing remote branches are unaffected. Use same-repository PRs only.
   Check the four rulesets in Settings → Rules → Rulesets.
   Confirm all three branches require Workspace quality gate and one independent
   approving review. Remove incompatible legacy rules requiring promotion branches
   to be up to date. Keep force pushes and bypass disabled. Add a trusted independent
   reviewer to CODEOWNERS and enforce code owner review before using real credentials.
   Protect the central workflow repository too. No file here activates GitHub settings.
3. Open feature/branch-promotion → dev. CI runs fmt, validate, mocked Terraform tests,
   TFLint, Checkov, Gitleaks and branch and controller tests. Merge after peer review.
   Check the push run for Verified dev demo drill. Then promote with merge PRs
   dev → staging and staging → main. Keep both source branches after merging.

## Demonstrate a blocked promotion

Set repository variable DEMO_FAIL_STAGE to dev before merging a feature PR.
Use DEMO_FAIL_STEP set to apply or health. The dev push fails. Open dev → staging
and inspect the failed Workspace quality gate. Remove the failure variables and merge
a new reviewed change to dev. Wait for its successful push and rerun the PR checks
if they ran too soon. A manual Actions drill never supplies deployment evidence.

The gate checks the source SHA, merge parents, exact Git tree and latest matching
push result on PR and again on push. Production checks both upstream branches.
Only successful verification jobs count. Live evidence includes the HCP run ID.
Missing evidence, expired Actions history or a merge absent from the 100 most
recently updated closed PRs for that base blocks deployment. Review API results
are limited to 100 reviews. Enforce reviewer eligibility through branch rules.

## Live setup after the demo

- Connect each HCP workspace to its listed branch. Set the branch explicitly,
  leave the working directory blank, enable speculative plans and run on all changes.
  Disable auto-apply and run-trigger auto-apply. Set environment, account_id and
  topic_arn as Terraform variables. Configure AWS dynamic credentials separately
  per workspace, the existing Lambda and regional SNS topic, and enforce the
  policies directory as a Sentinel policy set. Check existing state before migration.
- Set TFE_ORG and repository secret TFE_READ_TOKEN for read access across the
  three workspaces. Restrict GitHub environments dev, staging and prod to dev,
  staging and main respectively. Require independent deployment reviewers and
  prevent self-review. Each environment needs its own scoped TFE_APPLY_TOKEN
  secret and MONITOR_ROLE_ARN, ACCOUNT_ID and TOPIC_ARN variables.
  Restrict AWS OIDC monitoring roles to read-only access for that environment.
  Developers must lack direct HCP apply, AWS write and protection bypass rights.
- Set ENABLE_DEPLOYMENTS to true only after setup. Start with a fresh dev PR.
  Demo runs cannot authorize real applies. The controller verifies HCP run metadata,
  plan and policy results, then rechecks upstream runs after approval. AWS alarm
  health must pass before the verification job succeeds. Watch Actions push runs
  per branch for failed applies and health checks. No StatsD dependency.
