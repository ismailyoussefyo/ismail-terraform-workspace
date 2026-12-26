"""Confirm only reviewed, non-destructive VCS runs in dedicated TFE workspaces."""
import json
import os
import re
import sys
import time
from urllib.request import Request, urlopen

env = os.environ
BRANCH = {"dev":"dev", "staging":"staging", "prod":"main"}


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def api(path, body=None):
    token = env["TFE_TOKEN"] if body is not None else env["TFE_READ_TOKEN"]
    require(token, "Missing scoped HCP token")
    req = Request("https://" + env["TFE_HOST"] + "/api/v2/" + path,
                  data=None if body is None else json.dumps(body).encode(),
                  headers={"Authorization": "Bearer " + token,
                           "Content-Type": "application/vnd.api+json"})
    with urlopen(req, timeout=30) as response:
        content = response.read()
    return json.loads(content)["data"] if content else None


def workspace(stage):
    require(stage in ("dev", "staging", "prod"), "Invalid stage")
    require(env["TFE_HOST"] == "app.terraform.io", "Expected HCP Terraform")
    require(re.fullmatch(r"[a-zA-Z0-9._-]+", env["TFE_ORG"]), "Invalid organization")
    ws = api(f"organizations/{env['TFE_ORG']}/workspaces/ismail-{stage}")
    a = ws["attributes"]
    vcs = a.get("vcs-repo") or {}
    require(a["auto-apply"] is False and not a.get("auto-apply-run-trigger")
            and a["working-directory"] in ("", None, ".")
            and vcs.get("identifier") == env["GITHUB_REPOSITORY"]
            and vcs.get("branch") == BRANCH[stage],
            "Check VCS, branch, working directory, auto-apply and trigger settings")
    return ws["id"]


def matching(ws, run, stage=None, sha=None):
    a = run["attributes"]
    if a.get("replace-addrs") or a.get("plan-only") or a.get("is-destroy") or a.get("target-addrs") or a.get("refresh-only"):
        return False
    cv = run["relationships"]["configuration-version"]["data"]["id"]
    info = api(f"configuration-versions/{cv}/ingress-attributes")["attributes"]
    return (info["commit-sha"] == (sha or env["GITHUB_SHA"])
            and info["branch"] == BRANCH[stage or env["STAGE"]]
            and info["is-pull-request"] is False and info["identifier"] == env["GITHUB_REPOSITORY"]
            and run["relationships"]["workspace"]["data"]["id"] == ws)


def state(a):
    status = a["status"]
    if status == "applied":
        return "done"
    if status == "planned_and_finished" and a.get("has-changes") is False:
        return "done"
    require(status not in {"errored", "canceled", "force_canceled", "discarded",
                           "planned_and_finished", "policy_override", "policy_soft_failed"},
            "TFE blocked or stopped the run: " + status)
    if a.get("actions", {}).get("is-confirmable"):
        return "ready"
    return "waiting"


def review(run):
    plan = api("plans/" + run["relationships"]["plan"]["data"]["id"])["attributes"]
    counts = [plan[k] for k in ("resource-additions", "resource-changes", "resource-destructions")]
    require(counts[2] == 0 and sum(counts) <= 1, "Unexpected change count or destruction")
    if sum(counts):
        require(run["attributes"].get("has-changes") is True, "Inconsistent plan summary")
        stages = run["relationships"].get("task-stages", {}).get("data", [])
        checks = []
        for stage in stages:
            for evaluation in api("task-stages/" + stage["id"] + "/policy-evaluations"):
                attributes = evaluation["attributes"]
                if attributes["policy-kind"] == "sentinel":
                    checks.append(attributes)
        require(checks and all(check["status"] == "passed" and
                               check["result-count"]["passed"] > 0 and
                               not check["result-count"]["mandatory-failed"] and
                               not check["result-count"]["errored"] for check in checks),
                "Missing or unsuccessful HCP Sentinel evaluation")
    else:
        require(run["attributes"].get("has-changes") is False, "Unexpected output-only change")
    return counts


def verify_upstream(stage):
    # Job outputs are created only after the corresponding AWS health check.
    # Re-read HCP after approval, rather than trusting a supplied run ID alone.
    for previous in {"dev": (), "staging": ("dev",), "prod": ("dev", "staging")}[stage]:
        rid = env.get(previous.upper() + "_RUN_ID", "")
        require(re.fullmatch(r"run-[a-zA-Z0-9]+", rid), "Missing verified " + previous + " run")
        sha = env.get(previous.upper() + "_SHA", "")
        require(re.fullmatch("[0-9a-f]{40}", sha), "Missing source SHA")
        ws = workspace(previous)
        run = api("runs/" + rid)
        require(run["id"] == rid and matching(ws, run, previous, sha), "Mismatched " + previous + " release")
        require(state(run["attributes"]) == "done", previous + " did not finish successfully")
        review(run)


def main(apply):
    stage = env["STAGE"]
    require(env["GITHUB_REF_NAME"] == BRANCH[stage], "Wrong branch")
    ws = workspace(stage)
    verify_upstream(stage)
    rid = env.get("RUN_ID") if apply else None
    if apply:
        require(re.fullmatch("run-[a-zA-Z0-9]+", rid or ""), "Missing approved run")
    sent = False
    for _ in range(120):
        if not rid:
            runs = api(f"workspaces/{ws}/runs?page%5Bsize%5D=20")
            rid = next((r["id"] for r in runs if matching(ws, r)), None)
        if rid:
            run = api("runs/" + rid)
            require(run["id"] == rid and matching(ws, run), "Run does not match workspace and revision")
            phase = state(run["attributes"])
            if phase != "waiting":
                counts = review(run)
                url = f"https://{env['TFE_HOST']}/app/{env['TFE_ORG']}/workspaces/ismail-{env['STAGE']}/runs/{rid}"
                if not apply or phase == "done":
                    with open(env["GITHUB_STEP_SUMMARY"], "a") as out:
                        print(f"[{rid}]({url}) · {env['GITHUB_SHA']} · {phase} · add/change/destroy {counts}", file=out)
                    with open(env["GITHUB_OUTPUT"], "a") as out:
                        print("run_id=" + rid, file=out)
                        print("url=" + url, file=out)
                    return
                if not sent:
                    verify_upstream(stage)
                    api(f"runs/{rid}/actions/apply", {"comment": "Approved via GitHub environment"})
                    sent = True
        time.sleep(15)
    raise SystemExit("Timed out. Inspect the TFE run before retrying.")


if __name__ == "__main__":
    require(sys.argv[1:] in (["plan"], ["apply"]), "Use plan or apply")
    main(sys.argv[1] == "apply")
