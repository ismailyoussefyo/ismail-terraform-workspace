"""Install dedicated, non-bypassable promotion rules and check effective protection."""
import argparse
import json
import subprocess
import time
from pathlib import Path

REPO = "repos/ismailyoussefyo/ismail-terraform-workspace/"


def api(path, method="GET", payload=None):
    args = ["gh", "api", REPO + path, "--method", method]
    if payload is not None:
        args.extend(["--input", "-"])
    return json.loads(subprocess.check_output(args, text=True, input=json.dumps(payload)
                      if payload is not None else None))


def protected(rules, branch):
    checks = {(c["context"], c.get("integration_id")) for r in rules
              if r["type"] == "required_status_checks"
              for c in r["parameters"]["required_status_checks"]}
    return (all((name, 15368) in checks for name in
                ["Workspace quality gate", "Promotion source for " + branch])
            and any(r["type"] == "pull_request" and
                    r["parameters"]["required_approving_review_count"] >= 1
                    for r in rules))


def install(branch):
    spec = json.loads(Path(".github/rulesets/main.json").read_text())
    name = "Require promotion source for " + branch
    spec["name"] = name
    spec["conditions"]["ref_name"]["include"] = ["refs/heads/" + branch]
    for rule in spec["rules"]:
        if rule["type"] == "required_status_checks":
            rule["parameters"]["required_status_checks"].append(
                dict(context="Promotion source for " + branch, integration_id=15368))
    existing = api("rulesets?includes_parents=false&per_page=100")
    # Preserve unrelated or stricter rules. Add a separate guard if an old one is incomplete.
    for item in existing:
        if item["name"] not in (name, name + " (enforced)"):
            continue
        current = api("rulesets/" + str(item["id"]))
        if (current["conditions"] == spec["conditions"] and not current.get("bypass_actors", [])
                and protected(current["rules"], branch)):
            if current["enforcement"] != "active":
                api("rulesets/" + str(item["id"]), "PUT", {"enforcement": "active"})
            break
    else:
        if any(r["name"] == name for r in existing):
            spec["name"] += " (enforced)"
        api("rulesets", "POST", spec)
    for _ in range(5):
        if protected(api("rules/branches/" + branch), branch):
            print("Verified required source, CI and peer review on", branch)
            return
        time.sleep(2)
    raise SystemExit("Could not confirm active protection on " + branch)


def restrict_creation():
    spec = dict(name="Create only feature branches", target="branch", enforcement="active",
                bypass_actors=[], rules=[{"type": "creation"}],
                conditions={"ref_name": {"include": ["~ALL"], "exclude": ["refs/heads/feature/*", "refs/heads/IEO-[0-9][0-9][0-9]"]}})
    existing = api("rulesets?includes_parents=false&per_page=100")
    matches = [item for item in existing if item["name"] == spec["name"]]
    if matches:
        path = "rulesets/" + str(matches[0]["id"])
        current = api(path)
        legacy = {"ref_name": {"include": ["~ALL"], "exclude": ["refs/heads/feature/*"]}}
        if current["conditions"] not in (legacy, spec["conditions"]) or current["rules"] != spec["rules"]:
            raise SystemExit("Conflicting branch creation rule. Review it in GitHub settings.")
        if current["conditions"] == legacy or current["enforcement"] != "active" or current.get("bypass_actors"):
            api(path, "PUT", spec)
    else:
        path = "rulesets/" + str(api("rulesets", "POST", spec)["id"])
    current = api(path)
    if any(current.get(key) != value for key, value in spec.items()):
        raise SystemExit("Cannot confirm branch creation restrictions")
    print("Verified remote branch creation limited to feature/<name> or IEO-123")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--defer-main", action="store_true",
                        help="Skip main merge protection and retain existing rules")
    args = parser.parse_args(argv)
    targets = ("staging", "dev") if args.defer_main else ("main", "staging", "dev")
    for target in targets:
        api("branches/" + target)
    for target in targets:
        install(target)
    restrict_creation()
    if args.defer_main:
        print("Skipped main merge protection. Existing rules remain active.")


if __name__ == "__main__":
    main()
