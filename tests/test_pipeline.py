import subprocess
import sys
import unittest
from pathlib import Path
from scripts.scope import target
from scripts.vendor import verify, STAGES


class Pipeline(unittest.TestCase):
    def test_release_scope(self):
        self.assertEqual(target(["README.md", ".github/workflows/pipeline.yml"]), "none")
        self.assertEqual(target(["dev/main.tf"]), "dev")
        self.assertEqual(target(["dev/main.tf", "staging/main.tf"]), "staging")
        for path in ("prod/providers.tf", "modules/alarm/release/main.tf",
                     "module.lock.json", "policies/alarm-only.sentinel"):
            self.assertEqual(target([path]), "prod")

    def test_single_revision(self):
        verify()

    def test_distinct_environments(self):
        for stage in STAGES:
            root = Path(stage)
            self.assertIn(f'"ismail-{stage}"', (root/"main.tf").read_text())
            self.assertIn(f'ismail-{stage}-alerts"', (root/"variables.tf").read_text())
            self.assertIn(f'"{stage}"', (root/"providers.tf").read_text())

    def test_drill(self):
        for fail in ("none",) + STAGES:
            for stage in STAGES:
                with self.subTest(fail=fail, stage=stage):
                    proc = subprocess.run([sys.executable, "scripts/drill.py", stage, fail],
                                          capture_output=True, text=True)
                    self.assertEqual(proc.returncode, int(stage == fail))
                    if stage == fail:
                        self.assertIn("Promotion stopped", proc.stderr)
                        break
