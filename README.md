#
,sdl
Ismail Terraform workspace

Three Terraform roots share one pinned alarm module. Each manages one CloudWatch error alarm in an independent HCP Terraform workspace. The first push tests the delivery process without cloud access. Deployment is off by default.

## First push

Publish the pinned shared workflow commit before pushing this repository. For a private shared repository, enable access for this caller under Settings → Actions → General → Access in ismail-github-action.

Create an empty GitHub repository named ismail-terraform-workspace under ismailyoussefyo if needed. Leave ENABLE_DEPLOYMENTS unset and do not connect HCP Terraform until the live setup below is complete.

```sh
cd ~/Downloads/bimodal/ismail-terraform-workspace
git push -u origin main
```

Open [Actions](https://github.com/ismailyoussefyo/ismail-terraform-workspace/actions). The Terraform delivery workflow runs on pushes to main, PRs targeting main and manual dispatch. It calls terraform-workspace.yaml, terraform-drill.yaml and terraform-promote.yaml from ismailyoussefyo/ismail-github-action at a single pinned Git commit. The drill workflow runs with read-only access. Only live promotion requests an OIDC token. This repository owns the calling workflow, scripts, environment configuration and quality gate.

1. Six independent checks run formatting, validation, Terraform tests, TFLint, Checkov and Gitleaks. All three roots get validated and tested. Terraform 1.13.3 downloads the AWS provider schema. Tests use mock_provider and plan only. They require internet access to the registry but no AWS credentials.
2. Python tests verify release controls, environment boundaries, failure handling and module integrity. The Workspace quality gate requires all CI jobs to succeed.
3. A push to main with deployments off runs Simulate dev → Simulate staging → Simulate prod. Each tests the alarm health predicate using synthetic data. Real deployment jobs should be skipped.
4. Choose Terraform delivery → Run workflow → main → fail_stage = staging. Dev should pass, staging should fail and production should be skipped. Repeat with none to recover. Manual runs never deploy, even when deployment is enabled.

## Test peer review

After the first successful run, import [.github/rulesets/main.json](.github/rulesets/main.json) under Settings → Rules → Rulesets. Confirm Active enforcement, main as the target, and the GitHub Actions status Workspace quality gate. The file alone does not activate enforcement. Assign an independent collaborator with write access for review. Update [.github/CODEOWNERS](.github/CODEOWNERS) for your actual reviewers. Check that the account plan supports rulesets for the selected repository visibility.

Open a test PR with a malformed spacing change in dev/main.tf. A failed format check should prevent merging. Fix it with terraform fmt dev and push to the same PR. Verify a green PR stays blocked until another person approves the current revision. Use squash or merge commits. Reject direct pushes to main. For live deployments also require the three speculative HCP Terraform checks once connected.

## Module releases

[module.lock.json](module.lock.json) records the source repository, full Git revision and SHA-256 of each module file. The versioned directory under modules/alarm is the exact source snapshot for that revision. No release tag or cross-repository credentials are required for CI. Do not edit the snapshot directly.

After a module release, fetch the reviewed tag in the sibling module repository and run the following from this repository. Replace the example tag with an actual reviewed tag or commit.

```sh
git -C ../ismail-terraform-module fetch --tags
python3 scripts/vendor.py v1.0.0
python3 scripts/vendor.py
terraform fmt -check -recursive
```

Review the module diff and retire superseded snapshots in the same PR. The importer supports the current flat Terraform module. The lock detects drift between files and the reviewed manifest. It cannot authenticate changes to the manifest itself.

## Live deployment checklist

| Root | HCP workspace and Lambda | SNS topic | Highest stage reached for a root-only change |
|---|---|---|---|
| dev | ismail-dev | ismail-dev-alerts | dev |
| staging | ismail-staging | ismail-staging-alerts | staging, after dev |
| prod | ismail-prod | ismail-prod-alerts | prod, after dev and staging |

Shared module, lock or policy changes trigger all three stages. Other paths, including documentation and pipeline scripts, run checks without live applies. All roots always get CI coverage. Separate state and names allow a single AWS account in us-east-1. Never point these workspaces at existing shared infrastructure.

### AWS prerequisites

- Provision the three Lambda functions and three standard SNS topics separately. These roots create only alarms. Confirm subscriptions and CloudWatch publish permissions. Verify no existing alarms use the target names. Use one account_id and the corresponding topic_arn per root.
- Configure HCP Terraform dynamic AWS credentials for plan and apply in each workspace. Limit the apply role to the intended alarm and its tags. No AWS access keys belong in the repository.
- Create read-only GitHub OIDC monitoring roles. Restrict each role to the exact repository environment subject and audience sts.amazonaws.com. Allow lambda:GetFunctionConfiguration for its function and cloudwatch:DescribeAlarms. This role is separate from the HCP execution role.

### HCP Terraform

- Use remote execution with Terraform 1.13.3, the exact working directory from the table, explicit VCS branch main and PR speculative plans. Turn off auto-apply and run-trigger auto-apply. Restrict manual apply permissions. HCP VCS runs are independent of the GitHub deployment switch.
- Configure VCS trigger paths to include modules, module.lock.json and policies for all three roots. Dev also watches dev, staging and prod. Staging also watches staging and prod. Prod also watches prod. Include the entire matching directories. This ensures lower environments get a run for the same commit even when their plan is empty. If using all-commit triggers, watch for queued unconfirmed runs.
- Install [alarm-only.sentinel](policies/alarm-only.sentinel) as a hard mandatory policy scoped to these three workspaces using HCP policy evaluations. Run positive and negative test plans in a sandbox before enabling deployment. [sentinel.hcl](policies/sentinel.hcl) is the policy set definition. Publishing this file does not install it. A plan with changes must show a successful Sentinel evaluation. The controller checks the Sentinel evaluation result, not the identity of the installed policy set. Verify the attachment on HCP.
- Commit generated provider lock files for each root after trusted initialization. Confirm one expected alarm creation or update and no replacements or deletions. Each stage has a different plan and state. Never copy a saved plan between workspaces.

### GitHub configuration

- Set repository variable TFE_ORG and a read-only TFE_READ_TOKEN secret scoped to the three workspaces. Do not use an owner token as a substitute for scoped access. Leave automated deployment off if your account cannot enforce separation.
- Create the dev, staging and prod GitHub environments, restrict them to protected main and require independent review for production. Prevent self-review and bypass. Configure separate environment secrets TFE_APPLY_TOKEN and variables ACCOUNT_ID, TOPIC_ARN, MONITOR_ROLE_ARN. Review the linked HCP run before approval. GitHub environment protection must be activated in the repository settings.
- Set ENABLE_DEPLOYMENTS to true only after verifying the protections. Test a dev-only PR first. The workflow verifies the merged PR, current revision, workspace and run identity. It confirms a matching plan and waits for HCP completion or accepts a verified no-change plan. It refuses targeted, destructive, oversized and failed policy runs.

## Monitoring and recovery

The sibling monitoring project can poll this repository with Actions read access. It uses the six CI job names. The Actions run summary also records live promotion outcomes. The live AWS smoke check confirms account, active function, alarm dimensions, threshold, actions, topic and OK status before promotion. Since missing metrics count as healthy, verify actual invocation, notification delivery and recovery separately. No external messages are sent by the offline drill.

If promotion fails, inspect the exact HCP run before retrying. A GitHub timeout does not stop a remote apply. Discovery checks the most recent 20 runs and times out instead of switching revisions. Discard obsolete pending plans after verifying the commit. Reconcile earlier failures before merging another release. Use a corrective PR for configuration errors. Deletion needs separate review because this pipeline refuses destructive plans.

## Local tests

```sh
python3 scripts/vendor.py
python3 -m unittest discover -s tests -v
terraform fmt -check -recursive
for stage in dev staging prod; do
  terraform -chdir="$stage" init -backend=false &&
  terraform -chdir="$stage" validate &&
  terraform -chdir="$stage" test || exit 1
done
```
