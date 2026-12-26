"""A release always goes through all three stages or none."""
import os
import subprocess


def target(paths):
    if any(path.startswith(("dev/", "staging/", "prod/", "policies/"))
           or path == ".terraformignore" for path in paths):
        return "all"
    return "none"


if __name__ == "__main__":
    before, head = os.environ["BEFORE"], os.environ["GITHUB_SHA"]
    files = subprocess.check_output(
        ["git", "diff", "--no-renames", "--name-only", "-z", before, head] if before != "0"*40
        else ["git", "ls-tree", "-r", "--name-only", "-z", head])
    print("target=" + target(os.fsdecode(files).split("\0")))
