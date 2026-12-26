"""Verify the source of each promotion on PRs and again after merging."""
import json
import os
import re
import subprocess
from pathlib import Path

STAGES = {"dev": "dev", "staging": "staging", "main": "prod"}
env = os.environ


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def api(path):
    return json.loads(subprocess.check_output(
        ["gh", "api", "repos/" + env["GITHUB_REPOSITORY"] + "/" + path]))


def rev(expr):
    return subprocess.check_output(["git", "rev-parse", "--verify", expr], text=True).strip()


def proof(branch, sha, mode):
    runs = api("actions/workflows/pipeline.yml/runs?event=push&branch=" + branch +
               "&head_sha=" + sha)["workflow_runs"]
    require(runs, "No deployment for " + branch + " " + sha)
    run = max(runs, key=lambda r: r["id"])
    require(run["head_sha"] == sha and run["head_branch"] == branch and
            run["event"] == "push" and run["status"] == "completed" and
            run["conclusion"] == "success", branch + " deployment incomplete or failed")
    jobs = api(f"actions/runs/{run['id']}/jobs?filter=latest&per_page=100")["jobs"]
    suffix = "(run-[a-zA-Z0-9]+)" if mode == "live" else "(drill)"
    for job in jobs:
        match = re.fullmatch(f"Verified {branch} {mode} " + suffix, job["name"])
        if match and job["conclusion"] == "success":
            return match[1] if mode == "live" else ""
    raise SystemExit("Missing successful " + mode + " verification for " + branch)


def check(target, pr, commit, mode):
    head = pr["head"]
    source = head["ref"]
    require(pr["base"]["ref"] == target, "Wrong target")
    outputs = {"stage": STAGES[target]}
    if target == "dev":
        require(re.fullmatch(r"feature/[^/]+|IEO-[0-9]{3}", source) and
                head["repo"]["full_name"] == env["GITHUB_REPOSITORY"],
                "Only feature/<name> or IEO-123 from this repository can merge to dev")
        return outputs
    expected = "staging" if target == "main" else "dev"
    require(source == expected and head["repo"]["full_name"] == env["GITHUB_REPOSITORY"],
            "Promote only from this repository's " + expected + " branch")
    tree = rev(commit + "^{tree}")
    for branch in (["staging", "dev"] if target == "main" else ["dev"]):
        commit = rev(commit + "^2")
        if branch == expected:
            require(commit == head["sha"], "Unexpected merge parent")
        require(rev(commit + "^{tree}") == tree, "Promotion changes tested contents")
        outputs[branch + "_sha"] = commit
        outputs[branch + "_run_id"] = proof(branch, commit, mode)
    return outputs


def main():
    event = json.loads(Path(env["GITHUB_EVENT_PATH"]).read_text())
    name = env["GITHUB_EVENT_NAME"]
    commit = env["GITHUB_SHA"]
    target = env.get("GITHUB_BASE_REF") or env["GITHUB_REF_NAME"]
    if name == "workflow_dispatch":
        outputs = {"stage": STAGES[target]}
    else:
        if name == "push":
            merged = [p for p in api(
                f"pulls?state=closed&base={target}&sort=updated&direction=desc&per_page=100") if p["merged_at"]
                      and p["merge_commit_sha"] == commit and p["base"]["ref"] == target]
            require(len(merged) == 1, "Expected exactly one merged PR")
            pr = merged[0]
            if env["MODE"] == "live":
                reviews = {}
                for review in api(f"pulls/{pr['number']}/reviews?per_page=100"):
                    if review["state"] in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED"):
                        reviews[review["user"]["id"]] = review
                require(any(uid != pr["user"]["id"] and r["state"] == "APPROVED"
                            and r["commit_id"] == pr["head"]["sha"]
                            and r["author_association"] in ("OWNER", "MEMBER", "COLLABORATOR")
                            for uid, r in reviews.items()), "Missing peer approval on source commit")
        else:
            pr = event["pull_request"]
        outputs = check(target, pr, commit, env["MODE"])
    with open(env["GITHUB_OUTPUT"], "a") as out:
        for key, value in outputs.items():
            print(f"{key}={value}", file=out)


if __name__ == "__main__":
    main()
