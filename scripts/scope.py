"""Calculate the last permitted release stage for this push."""
import os
import subprocess


def target(paths):
    levels = {"dev": 1, "staging": 2, "prod": 3, "modules": 3,
              "module.lock.json": 3, "policies": 3}
    highest = max((levels.get(path.split("/")[0], 0) for path in paths), default=0)
    return ("none", "dev", "staging", "prod")[highest]


if __name__ == "__main__":
    before, head = os.environ["BEFORE"], os.environ["GITHUB_SHA"]
    base = [] if before == "0" * 40 else [before]
    files = subprocess.check_output(
        ["git", "diff", "--no-renames", "--name-only", "-z", before, head] if base
        else ["git", "ls-tree", "-r", "--name-only", "-z", head])
    print("target=" + target(os.fsdecode(files).split("\0")))
