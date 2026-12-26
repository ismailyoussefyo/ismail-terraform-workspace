import re
from pathlib import Path


def verify():
    url = "git::https://github.com/ismailyoussefyo/ismail-terraform-module.git?ref="
    sources = re.findall(r'^\s*source\s*=\s*"([^"]+)"', Path("main.tf").read_text(), re.M)
    if len(sources) != 1 or not re.fullmatch(re.escape(url) + "[a-f0-9]{40}", sources[0]):
        raise SystemExit("Pin the external alarm module to a full commit SHA")
    return sources[0][-40:]


if __name__ == "__main__":
    print(verify())
