"""Copy the module's committed Terraform files from a sibling checkout."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent / 'ismail-terraform-module'
LOCK = ROOT / 'module.lock.json'
STAGES = ('dev', 'staging', 'prod')


def git(*args):
    return subprocess.check_output(['git', '-C', str(REPO), *args])


def digest(path):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(path.iterdir())}


def verify():
    lock = json.loads(LOCK.read_text())
    sha = lock['commit']
    if not re.fullmatch('[0-9a-f]{40}', sha):
        raise ValueError('Expected full module SHA')
    path = ROOT / 'modules' / 'alarm' / sha
    if not lock['files'] or digest(path) != lock['files']:
        raise ValueError('Module content differs from lock')
    for stage in STAGES:
        source = re.findall(r'(?m)^\s*source\s*=\s*"([^"]+)"', (ROOT/stage/'main.tf').read_text())
        if source != ['../modules/alarm/'+sha]:
            raise ValueError('Unexpected module revision in '+stage)
    print('All three roots reference', sha)


def update(ref):
    sha = git('rev-parse', '--verify', '--end-of-options', ref+'^{commit}').decode().strip()
    files = [name for name in git('ls-tree', '--name-only', sha).decode().splitlines()
             if name.endswith(('.tf', '.tf.json'))]
    if not files or 'main.tf' not in files:
        raise ValueError('Expected a flat Terraform module')
    path = ROOT/'modules'/'alarm'/sha
    path.mkdir(exist_ok=True)
    for name in files:
        (path/name).write_bytes(git('show', sha+':'+name))
    if set(files) != {p.name for p in path.iterdir()}:
        raise ValueError('Unexpected files in module directory')
    LOCK.write_text(json.dumps(dict(repository='ismailyoussefyo/ismail-terraform-module',
                                    commit=sha, files=digest(path)), indent=2)+'\n')
    for stage in STAGES:
        p = ROOT/stage/'main.tf'
        p.write_text(re.sub(r'"../modules/alarm(?:/[a-f0-9]+)?"', '"../modules/alarm/'+sha+'"', p.read_text()))


if __name__ == '__main__':
    if len(sys.argv) == 2:
        update(sys.argv[1])
    verify()
