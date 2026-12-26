import subprocess
import sys
import unittest
from pathlib import Path
from scripts.scope import target
import shutil
import tempfile
from scripts.check_roots import verify, STAGES


class Pipeline(unittest.TestCase):
    def test_release_scope(self):
        self.assertEqual(target(["README.md", ".github/workflows/pipeline.yml"]), "none")
        for path in ("dev/main.tf", "staging/main.tf", "prod/providers.tf",
                     "prod/.terraform.lock.hcl", "policies/alarm-only.sentinel"):
            self.assertEqual(target([path]), "all")

    def test_single_revision(self):
        self.assertEqual(len(verify()), 40)

    def test_distinct_environments(self):
        for stage in STAGES:
            self.assertIn(f'ismail-{stage}-alerts',Path(f"{stage}/tests/plan.tftest.hcl").read_text())

    def test_staging_only_edit_blocked(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for stage in STAGES:
                shutil.copytree(stage, root / stage, ignore=shutil.ignore_patterns(".terraform"))
            with (root / "staging/main.tf").open("a") as f:
                f.write('locals { staging_only = true }')
            with self.assertRaisesRegex(ValueError, "staging differs"):
                verify(root)

    def test_drill(self):
        for step in ("apply", "health"):
            for fail in ("none",) + STAGES:
                for stage in STAGES:
                    with self.subTest(fail=fail, stage=stage, step=step):
                        proc = subprocess.run([sys.executable, "scripts/drill.py", stage, fail, step],
                                              capture_output=True, text=True)
                        self.assertEqual(proc.returncode, int(stage == fail))
                        if stage == fail:
                            self.assertIn("Promotion stopped", proc.stderr)
                            self.assertEqual("apply succeeded" in proc.stdout, step == "health")
                            break
