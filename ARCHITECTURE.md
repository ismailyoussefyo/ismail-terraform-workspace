# CI/CD architecture

How a Terraform change moves from a branch to an environment, and what protects each step.

## Overview

```mermaid
flowchart TD
    A[Create branch IEO-xxxx] --> B[Open pull request to main]
    B --> C[GitHub Actions: checks]
    B --> D[HCP Terraform: plan]
    C --> E{"Checks and plan pass,<br/>code owner approves?"}
    D --> E
    E -- No --> F[Fix and push again]
    F --> B
    E -- Yes --> G[Merge to main with a merge commit]
    G --> H[HCP Terraform: plan again]
    H --> I["A person selects Confirm & Apply"]
    I --> J[Apply]
    J --> K[CloudWatch alarm watches the function]
```

| Step | Runs in | What happens |
|---|---|---|
| Pull request | GitHub Actions | Format, validation, tests, lint and security scans |
| Pull request | HCP Terraform | Plan against the environment's real state. It cannot be applied. |
| Merge | GitHub | Allowed only when the rulesets below are satisfied |
| After merge | HCP Terraform | New plan from `main`, then waits |
| Apply | HCP Terraform | A person selects **Confirm & Apply**. No environment applies automatically. |

GitHub Actions never holds AWS or HCP credentials. Only HCP Terraform can change infrastructure.

## Repositories

| Repository | Responsibility |
|---|---|
| [ismail-terraform-workspace](https://github.com/ismailyoussefyo/ismail-terraform-workspace) | The environments, rulesets, code owners and Sentinel policy |
| [ismail-terraform-module](https://github.com/ismailyoussefyo/ismail-terraform-module) | The Lambda error alarm module, with its own tests |
| [ismail-github-action](https://github.com/ismailyoussefyo/ismail-github-action) | The reusable workflows that the other two repositories call |

This repository has one long-lived branch, `main`, and one directory per environment:

| Directory | HCP workspace | State |
|---|---|---|
| `dev/` | `ismail-dev` | Separate |
| `staging/` | `ismail-staging` | Separate |
| `prod/` | `ismail-prod` | Separate |

`environment.tf` holds what is specific to an environment. The other `.tf` files are meant to be the same in all three.

## Reusable workflows

The pipeline logic is not in this repository. It is managed in `ismail-github-action`, under `.github/workflows/`:

| Caller | Reusable workflow |
|---|---|
| `ci.yml` in this repository | `terraform-workspace.yaml` |
| `ci.yaml` in the module repository | `terraform-module.yaml` |

`ci.yml` only starts the shared workflow and adds `Quality gate`, a single result that the ruleset can require.

Callers pin the shared workflow to a full commit SHA, so a change there cannot affect this repository by surprise. To update it:

1. Change the workflow in `ismail-github-action` through a reviewed pull request.
2. Copy the merged commit SHA.
3. Replace the SHA in `.github/workflows/ci.yml` through a pull request here, which runs the new version before it is merged.

## Testing

Tests run before merge. All six checks run in parallel and cover all three environments.

| Check | What it catches |
|---|---|
| `terraform fmt -check` | Inconsistent formatting |
| `terraform validate` | Invalid configuration |
| `terraform test` | Broken rules. Five tests per environment reject the wrong account, region or environment. AWS is mocked. |
| TFLint | Terraform mistakes and bad practices |
| Checkov | Insecure configuration |
| Gitleaks | Secrets in the files |

Three more layers cover what those checks cannot:

- **Module tests:** seven tests in the module repository check the alarm's defaults and reject invalid input.
- **HCP plan:** shows the real change against the current state. Reviewers read it before approving.
- **Sentinel policy:** `policies/alarm-only.sentinel` runs between plan and apply. It blocks deletions and any change other than the expected alarm.

## Monitoring

Monitoring is deployed as code, by the same pipeline. Each environment gets a CloudWatch alarm for its Lambda function:

```mermaid
flowchart LR
    A[Lambda ismail-env] -- Errors metric --> B[CloudWatch alarm<br/>ismail-env-errors]
    B -- ALARM and OK --> C[SNS topic<br/>ismail-env-alerts]
    C --> D[Subscribers]
```

- One error or more within five minutes raises the alarm.
- The SNS topic is notified when the alarm fires and when it recovers.
- The Lambda function, the SNS topic and its subscribers are created outside this repository.

After an apply, check that the HCP run succeeded and that the alarm is `OK` in CloudWatch. This is a manual step: no automatic test runs after an apply.

The alarm only sees errors. If the function stops being called at all, the alarm stays `OK`.

## Promotion

A change moves through the environments as separate pull requests:

```mermaid
flowchart LR
    A["Pull request: dev"] --> B["Merge, plan, apply"]
    B --> C["Pull request: staging"] --> D["Merge, plan, apply"]
    D --> E["Pull request: prod"] --> F["Merge, plan, apply"]
```

1. Change `dev/`, merge, apply and check the result.
2. Copy the changed files to `staging/`, except `environment.tf` and `tests/`. Open a new pull request.
3. Repeat from `staging/` to `prod/`.

Each environment therefore has its own review, plan and manual apply.

The order is a team convention and is not enforced. That is deliberate: in an emergency, a fix can go straight to `prod/` through the same checks and review. Copy it to `dev/` and `staging/` afterwards.

## Rulesets

The rulesets are stored in `.github/rulesets/`. **Storing them does not activate them.** Import each file in GitHub under **Settings → Rules → Rulesets → New ruleset → Import a ruleset**.

| Requirement | Ruleset | How it is enforced |
|---|---|---|
| Protect `main` | [`main.json`](.github/rulesets/main.json) | Changes need a pull request. Direct pushes, force pushes and deletion are blocked. Nobody can bypass it. |
| Checks must pass | [`main.json`](.github/rulesets/main.json) | Requires `Quality gate`, on a branch that is up to date with `main` |
| Peer review | [`main-review.json`](.github/rulesets/main-review.json) | One approval from a code owner. New commits need a new approval. |
| Review for `prod/` | [`main-review.json`](.github/rulesets/main-review.json) and [`CODEOWNERS`](.github/CODEOWNERS) | The owners listed for `/prod/` must approve changes to it |
| Terraform plan must succeed | [`main-plan.json`](.github/rulesets/main-plan.json) | Requires the check that HCP Terraform reports. Nobody can bypass it. |
| Only `IEO-xxxx` branches | [`creation.json`](.github/rulesets/creation.json) | Only names starting with `IEO-` and a number can be created, such as `IEO-1234` |

### Order to activate them

1. Check that **Allow merge commits** is on under **Settings → General → Pull Requests**. The rulesets accept only merge commits, so squash and rebase merges are blocked.
2. Import `main.json`, `main-review.json` and `creation.json`.
3. Import `main-plan.json` after an HCP plan has passed on a pull request. Until then it would block every merge.

### Working alone

GitHub does not let authors approve their own pull requests. While there is only one maintainer, `main-review.json` lets a repository admin bypass the review from the pull request page. It does not bypass the checks, the plan or the protection of `main`.

To make peer review mandatory for everyone, add a second person with write access, list them in `CODEOWNERS`, and remove the entry in `bypass_actors`.

## HCP Terraform settings

The plan and the manual apply depend on these settings in each workspace:

| Setting | Value |
|---|---|
| Workflow | Version control, connected to this repository |
| VCS branch | `main` |
| Working directory | `dev`, `staging` or `prod` |
| Trigger pattern | `/dev/**/*`, `/staging/**/*` or `/prod/**/*` |
| Automatic speculative plans | On |
| Auto-apply | Off |
| Variables | `environment`, `account_id`, `topic_arn` and AWS credentials |
| Policy set | The `policies` directory |

With trigger patterns, a pull request that does not touch an environment still gets a passing HCP check, so it is not blocked.
