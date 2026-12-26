import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, "scripts")
import branch_gate as gate


class Promotion(unittest.TestCase):
    def setUp(self):
        self.repo = "owner/repo"
        env = patch.dict(os.environ, GITHUB_REPOSITORY=self.repo)
        env.start()
        self.addCleanup(env.stop)
        self.run = dict(id=8, head_sha="a"*40, head_branch="dev", event="push",
                        status="completed", conclusion="success")
        self.job = dict(name="Verified dev live run-ABC", conclusion="success")

    def verify(self, mode="live"):
        with patch.object(gate, "api", side_effect=[{"workflow_runs":[self.run]}, {"jobs":[self.job]}]):
            return gate.proof("dev", "a"*40, mode)

    def test_live(self):
        self.assertEqual(self.verify(), "run-ABC")

    def test_bad_runs(self):
        for key, bad in dict(head_sha="x", head_branch="main", event="workflow_dispatch",
                             status="in_progress", conclusion="failure").items():
            with patch.dict(self.run, {key:bad}), self.assertRaises(SystemExit):
                self.verify()
        with patch.object(gate, "api", return_value={"workflow_runs":[]}), self.assertRaises(SystemExit):
            gate.proof("dev", "a"*40, "demo")

    def test_demo_isolation_and_health(self):
        self.job["name"] = "Verified dev demo drill"
        self.assertEqual(self.verify("demo"), "")
        with self.assertRaises(SystemExit):
            self.verify()
        self.job["conclusion"] = "failure"
        with self.assertRaises(SystemExit):
            self.verify("demo")

    def pr(self, target, source, sha):
        return dict(base=dict(ref=target), head=dict(ref=source, sha=sha, repo=dict(full_name=self.repo)))

    def test_feature_only(self):
        pr = self.pr("dev", "feature/example", "x")
        self.assertEqual(gate.check("dev", pr, "x", "demo"), {"stage":"dev"})
        pr["head"]["repo"]["full_name"] = "other/repo"
        with self.assertRaises(SystemExit):
            gate.check("dev", pr, "x", "demo")
        ticket = self.pr("dev", "IEO-123", "x")
        self.assertEqual(gate.check("dev", ticket, "x", "demo"), {"stage":"dev"})
        for target in ("staging", "main"):
            with self.assertRaises(SystemExit):
                gate.check(target, self.pr(target, "IEO-123", "x"), "x", "demo")
        for source in ("IEO-12", "IEO-1234", "IEO-abc", "IEO-123-extra", "fix/example", "feature", "feature/a/b", "staging", "topic"):
            with self.assertRaises(SystemExit):
                gate.check("dev", self.pr("dev", source, "x"), "x", "demo")

    def test_skip_stage(self):
        for target, source in [("main","feature/a"), ("main","dev"), ("staging","feature/a"), ("dev","main")]:
            with self.assertRaises(SystemExit):
                gate.check(target, self.pr(target, source, "x"), "x", "demo")

    def test_real_merge_trees(self):
        with tempfile.TemporaryDirectory() as d:
            def git(*args):
                return subprocess.check_output(["git","-C",d,"-c","user.name=Test",
                    "-c","user.email=test@example.org", *args], text=True).strip()
            git("init","-q")
            tree = git("write-tree")
            base = git("commit-tree", tree, "-m","base")
            blob = git("hash-object","-w",os.path.abspath("main.tf"))
            git("update-index","--add","--cacheinfo","100644",blob,"main.tf")
            changed = git("write-tree")
            dev = git("commit-tree", changed, "-p",base,"-m","dev")
            staging = git("commit-tree",changed,"-p",base,"-p",dev,"-m","staging")
            prod = git("commit-tree",changed,"-p",base,"-p",staging,"-m","prod")
            bad = git("commit-tree",tree,"-p",base,"-p",dev,"-m","changed")
            with patch.object(gate,"rev",lambda expr: git("rev-parse","--verify",expr)), \
                    patch.object(gate,"proof",return_value="run-1") as proof:
                result = gate.check("main",self.pr("main","staging",staging),prod,"live")
                self.assertEqual((result["dev_sha"],result["staging_sha"]),(dev,staging))
                self.assertEqual(proof.call_count,2)
                with self.assertRaises(SystemExit):
                    gate.check("staging",self.pr("staging","dev",dev),bad,"live")
                proof.side_effect = SystemExit("failed dev")
                with self.assertRaises(SystemExit):
                    gate.check("staging",self.pr("staging","dev",dev),staging,"live")
