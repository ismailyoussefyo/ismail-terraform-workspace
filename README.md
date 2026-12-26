# Ismail Terraform workspace

The main branch contains three Terraform roots. Each directory maps to a separate HCP Terraform workspace. The module source, infrastructure logic and Git revision are identical across stages. Each workspace has its own variables, state, plan and AWS credentials. The first push tests the delivery process without cloud access. Deployment is off by default.

## First push

Publish the pinned shared workflow commit before pushing this repository. For a private shared repository, enable access for this caller under Settings → Actions → General → Access in ismail-github-action.

Create an empty GitHub repository named ismail-terraform-workspace under ismailyoussefyo if needed. Leave ENABLE_DEPLOYMENTS unset and do not connect HCP Terraform until the live setup below is complete.

```sh
cd ~/Downloads/bimodal/ismail-terraform-workspace
git push -u origin feature/environment-promotion
```

Open [Actions](https://github.com/ismailyoussefyo/ismail-terraform-workspace/actions). The Terraform delivery workflow runs on pushes to main, PRs targeting main and manual dispatch. It calls terraform-workspace.yaml, terraform-drill.yaml and terraform-promote.yaml from ismailyoussefyo/ismail-github-action at a single pinned Git commit. The drill workflow runs with read-only access. Only live promotion requests an OIDC token. This repository owns the calling workflow, scripts, environment configuration and quality gate.

1. Six independent checks run formatting, validation, Terraform tests, TFLint, Checkov and Gitleaks. CI initializes, validates and tests dev/, staging/ and prod/ separately. Terraform 1.13.3 downloads the AWS provider schema. Tests use mock_provider and plan only. They require internet access to the registry but no AWS credentials.
2. Python tests verify release controls, environment boundaries, failure handling and module integrity. The Workspace quality gate requires all CI jobs to succeed.
3. A push to main with deployments off runs Simulate dev → Simulate staging → Simulate prod. Each tests the alarm health predicate using synthetic data. Real deployment jobs should be skipped.
4. Choose Terraform delivery → Run workflow → main → fail_stage = dev and fail_step = apply. Dev must fail and both downstream jobs must be skipped. Repeat with fail_step = health to test the post-apply block. Set fail_stage = staging to block only production, or none to recover. Manual runs never deploy, even when deployment is enabled.

## Test peer review

After the first successful run, import [.github/rulesets/main.json](.github/rulesets/main.json) under Settings → Rules → Rulesets. Confirm Active enforcement, main as the target, and the GitHub Actions status Workspace quality gate. The file alone does not activate enforcement. Assign an independent collaborator with write access for review. Update [.github/CODEOWNERS](.github/CODEOWNERS) for your actual reviewers. Check that the account plan supports rulesets for the selected repository visibility.

Open a test PR with a malformed spacing change in dev/main.tf. A failed format check should prevent merging. Fix it with terraform fmt dev/main.tf and push to the same PR. Verify a green PR stays blocked until another person approves the current revision. Use squash or merge commits. Reject direct pushes to main. For live deployments also require the three speculative HCP Terraform checks once connected.

## Module releases

The CloudWatch alarm implementation lives exclusively in [ismail-terraform-module](https://github.com/ismailyoussefyo/ismail-terraform-module). Each main.tf uses a Git HTTPS source pinned to the same full commit. Publish a reviewed module commit first, then update the three ref values together in one PR. Run python3 scripts/check_roots.py. CI rejects a staging-only change to Terraform logic or a mismatched pin. Only environment.tf defines the fixed stage name. Keep account_id and topic_arn in HCP workspace variables.

The runner and HCP Terraform need read access to the module repository. The HTTPS source works without credentials for public modules. For a private module configure authenticated module access for both systems before testing. Never put tokens in Terraform sources or expose a private module to untrusted PR jobs.

## Live deployment checklist

Keep ENABLE_DEPLOYMENTS unset until the following checks pass. GitHub cannot prevent someone with independent HCP apply rights or direct AWS write access from bypassing the workflow.

### Migration and access control

1. Pause releases and review pending runs. Retain each existing environment's workspace and state. If only dev exists, create separate staging and production workspaces. Never copy dev state into another workspace. Disable auto-apply, run-trigger auto-apply and automatic remediation. Remove other integrations that can confirm runs outside promotion.
2. Connect each workspace to this repository on main using Terraform 1.13.3 and remote execution. Set the working directory exactly as listed. Do not add a leading slash. Set the following plain Terraform string variables. Replace ACCOUNT in the topic with the workspace's 12-digit account_id.

| HCP workspace | Working directory | topic_arn |
|---|---|---|
| ismail-dev | dev | arn:aws:sns:us-east-1:ACCOUNT:ismail-dev-alerts |
| ismail-staging | staging | arn:aws:sns:us-east-1:ACCOUNT:ismail-staging-alerts |
| ismail-prod | prod | arn:aws:sns:us-east-1:ACCOUNT:ismail-prod-alerts |

3. Enable automatic speculative plans. All three workspaces must receive the same main revision for release changes. For the lab choose Always trigger runs on every workspace, or include dev/**, staging/**, prod/** and policies/** in every workspace trigger set. Check each migration plan before any apply. The resource address remains module.alarm.aws_cloudwatch_metric_alarm.errors. Stop on an unexpected replacement, deletion or duplicate.
4. Under HCP workspace Settings → Team Access, give developers at most plan access. Check project and organization grants, owners, user tokens, state writes, workspace administration and policy override permissions. Only protected automation identities should have routine apply permission, one identity per workspace. Use an independent reviewer for staging and production GitHub environments. Protect workflow files, scripts, policies and CODEOWNERS with trusted reviewers. Remove bypasses and direct push access. Restrict AWS role trust to the exact HCP organization, project, workspace and run phase. Developers must not be able to assume apply roles themselves. If your plan cannot enforce this separation, keep live deployments disabled.
5. Test with a developer identity. A pending staging plan may be visible, but manual confirmation must not be available. Verify the developer lacks apply permission without attempting a real write. A workspace administrator remains a privileged exception.

### Promotion contract

All infrastructure changes take the full dev → staging → prod path. CI-only and documentation changes do not release. VCS plans may run concurrently. Each live job requires the previous successful job and its HCP run ID, emitted only after AWS monitoring passes. The controller checks upstream run identity, workspace, exact SHA, final status, and policy results again before confirming the next apply. Production requires evidence for both dev and staging. A completed no-change plan with verified health is accepted. Never reuse a saved plan between workspaces.

A failure, cancellation, timeout, missing run ID or unhealthy alarm blocks downstream confirmation. After a failed deployment, inspect and discard obsolete unconfirmed runs in HCP before starting a new release. Do not approve downstream plans manually. A retry must verify the current revision and earlier stages again.

### AWS prerequisites

- Provision the three Lambda functions and three standard SNS topics separately. These roots create only alarms. Confirm subscriptions and CloudWatch publish permissions. Verify no existing alarms use the target names. Use one account_id and the corresponding topic_arn per workspace.
- Configure HCP Terraform dynamic AWS credentials for plan and apply in each workspace. Limit the apply role to the intended alarm and its tags. No AWS access keys belong in the repository.
- Create read-only GitHub OIDC monitoring roles. Restrict each role to the exact repository environment subject and audience sts.amazonaws.com. Allow lambda:GetFunctionConfiguration for its function and cloudwatch:DescribeAlarms. This role is separate from the HCP execution role.

### HCP Terraform

- Install [alarm-only.sentinel](policies/alarm-only.sentinel) as a hard mandatory policy scoped to these three workspaces using HCP policy evaluations. Run positive and negative test plans in a sandbox before enabling deployment. [sentinel.hcl](policies/sentinel.hcl) is the policy set definition. Publishing this file does not install it. A plan with changes must show a successful Sentinel evaluation. The controller checks the Sentinel evaluation result, not the identity of the installed policy set. Verify the attachment on HCP.
- Commit the same generated provider lock file in all three directories after trusted initialization. Confirm one expected alarm creation or update and no replacements or deletions. Each stage has a different plan and state. Never copy a saved plan between workspaces.

### GitHub configuration

- Set repository variable TFE_ORG and a read-only TFE_READ_TOKEN secret scoped to the three workspaces. Do not use an owner token as a substitute for scoped access. Leave automated deployment off if your account cannot enforce separation.
- Create the dev, staging and prod GitHub environments, restrict them to protected main and require independent review for staging and production. Prevent self-review and bypass. Configure separate environment secrets TFE_APPLY_TOKEN and variables ACCOUNT_ID, TOPIC_ARN, MONITOR_ROLE_ARN. Review the linked HCP run before approval. GitHub environment protection must be activated in the repository settings.
- Set ENABLE_DEPLOYMENTS to true only after verifying the protections. Test a dev-only PR first. The workflow verifies the merged PR, current revision, workspace and run identity. It confirms a matching plan and waits for HCP completion or accepts a verified no-change plan. It refuses targeted, destructive, oversized and failed policy runs.

## Monitoring and recovery

The sibling monitoring project can poll this repository with Actions read access. It uses the six CI job names. The Actions run summary also records live promotion outcomes. The live AWS smoke check confirms account, active function, alarm dimensions, threshold, actions, topic and OK status before promotion. Since missing metrics count as healthy, verify actual invocation, notification delivery and recovery separately. No external messages are sent by the offline drill.

If promotion fails, inspect the exact HCP run before retrying. A GitHub timeout does not stop a remote apply. Discovery checks the most recent 20 runs and times out instead of switching revisions. Discard obsolete pending plans after verifying the commit. Reconcile earlier failures before merging another release. Use a corrective PR for configuration errors. Deletion needs separate review because this pipeline refuses destructive plans.

## Local tests

```sh
python3 scripts/check_roots.py
python3 -m unittest discover -s tests -v
terraform fmt -check -recursive
ruby scripts/check_gates.rb
for stage in dev staging prod; do
  terraform -chdir="$stage" init -backend=false &&
  terraform -chdir="$stage" validate &&
  terraform -chdir="$stage" test || exit 1
done
```
