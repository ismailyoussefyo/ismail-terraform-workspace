#!/bin/sh
# Create missing branch rules only. Never overwrite existing protections.
set -eu
cd "$(dirname "$0")/.."
repo=ismailyoussefyo/ismail-terraform-workspace
endpoint="repos/$repo/rulesets"
existing=$(gh api --paginate "$endpoint?per_page=100" --jq '.[].name')
for branch in staging main; do
    name="Require promotion source for $branch"
    if printf '%s\n' "$existing" | grep -Fxq "$name"; then
        echo "Existing $name left unchanged"
        continue
    fi
    python3 - "$branch" "$name" <<'PY' | gh api --method POST "$endpoint" --input - --jq '.html_url // .name'
import json, sys
branch, name = sys.argv[1:]
with open(".github/rulesets/main.json") as f:
    ruleset = json.load(f)
ruleset["name"] = name
ruleset["conditions"]["ref_name"]["include"] = ["refs/heads/" + branch]
for rule in ruleset["rules"]:
    if rule["type"] == "required_status_checks":
        rule["parameters"]["required_status_checks"].append(
            {"context":"Promotion source for " + branch, "integration_id":15368})
print(json.dumps(ruleset))
PY
done
