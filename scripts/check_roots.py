"""Reject environment-specific changes to the shared infrastructure contract."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGES = ("dev", "staging", "prod")
SOURCE = "git::https://github.com/ismailyoussefyo/ismail-terraform-module.git?ref="


def verify(root=ROOT):
    if list(root.glob("*.tf")) or list(root.glob("*.tf.json")) or (root/"modules").exists():
        raise ValueError("Use only the environment roots and the separate module repository")
    common = None
    for stage in STAGES:
        directory = root / stage
        expected = 'locals {\n  environment = "' + stage + '"\n}\n'
        if (directory / "environment.tf").read_text() != expected:
            raise ValueError("Invalid stage identity in " + stage)
        files = {p.name: p.read_bytes() for p in directory.iterdir()
                 if p.is_file() and p.name != "environment.tf" and
                 p.name.endswith((".tf", ".tf.json", ".tfvars", ".tfvars.json", ".terraform.lock.hcl"))}
        if common is not None and files != common:
            raise ValueError(stage + " differs from dev. Promote identical Terraform code and module pins.")
        common = files
    sources = re.findall(r'(?m)^\s*source\s*=\s*"([^"]+)"', common["main.tf"].decode())
    if len(sources) != 1 or not re.fullmatch(re.escape(SOURCE) + r"[0-9a-f]{40}", sources[0]):
        raise ValueError("Pin the alarm module to a full commit in ismail-terraform-module")
    return sources[0].split("=")[-1]


if __name__ == "__main__":
    print("All three roots use ismail-terraform-module at", verify())
