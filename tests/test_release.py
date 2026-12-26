import os
from copy import deepcopy
import tempfile
import unittest
from unittest.mock import patch
from scripts import promote as p
from scripts.monitor import healthy


class Release(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        cfg = dict(STAGE="dev", GITHUB_SHA="abc", GITHUB_REF_NAME="dev",
                   GITHUB_REPOSITORY="org/repo", TFE_HOST="app.terraform.io", TFE_ORG="org",
                   RUN_ID="run-1", GITHUB_STEP_SUMMARY=temp.name+"/summary",
                   GITHUB_OUTPUT=temp.name+"/output")
        self.enter(patch.dict(os.environ, cfg))
        self.enter(patch.object(p.time, "sleep"))
        self.ws = {"id": "ws-1", "attributes": {"auto-apply": False,
                   "working-directory": "", "file-triggers-enabled": False,
                   "vcs-repo": {"identifier": "org/repo", "branch": "dev"}}}
        self.info = dict(attributes={"commit-sha": "abc", "branch": "dev",
                         "is-pull-request": False, "identifier": "org/repo"})
        self.run_data = {"id": "run-1", "attributes": {"status": "planned", "has-changes": True,
                         "actions": {"is-confirmable": True}},
                         "relationships": {k: {"data": {"id": v}} for k,v in
                          [("workspace","ws-1"),("configuration-version","cv-1"),("plan","plan-1")]}}
        self.run_data["relationships"]["task-stages"] = {"data": [{"id":"ts-1"}]}
        self.policy = {"policy-kind":"sentinel", "status":"passed",
                       "result-count":{"passed":1, "mandatory-failed":0, "errored":0}}
        self.counts = {"resource-additions": 1, "resource-changes": 0, "resource-destructions": 0}
        self.applies = 0
        self.previous = {}
        self.enter(patch.object(p, "api", self.api))

    def enter(self, patcher):
        patcher.start()
        self.addCleanup(patcher.stop)

    def api(self, path, body=None):
        if path.endswith("/actions/apply"):
            self.assertEqual(path, "runs/run-1/actions/apply")
            self.applies += 1
            self.run_data["attributes"]["status"] = "applied"
            return
        if path == "task-stages/ts-1/policy-evaluations":
            return [{"attributes": self.policy}]
        if path in self.previous:
            return self.previous[path]
        if path.startswith("organizations/"):
            self.info["attributes"]["branch"] = os.environ["GITHUB_REF_NAME"]
            if os.environ["STAGE"] != "dev":
                ws = deepcopy(self.ws)
                ws["attributes"]["vcs-repo"]["branch"] = os.environ["GITHUB_REF_NAME"]
                return ws
            return self.ws
        if path.startswith("workspaces/"):
            return [self.run_data]
        return {"runs/run-1": self.run_data, "plans/plan-1": {"attributes": self.counts},
                "configuration-versions/cv-1/ingress-attributes": self.info}[path]

    def test_plan_then_approved_apply(self):
        p.main(False)
        self.assertEqual(self.applies, 0)
        p.main(True)
        self.assertEqual(self.applies, 1)

    def blocked(self):
        with self.assertRaises(SystemExit):
            p.main(True)
        self.assertEqual(self.applies, 0)

    def test_wrong_revision(self):
        self.info["attributes"]["commit-sha"] = "stale"
        self.blocked()

    def test_auto_apply(self):
        self.ws["attributes"]["auto-apply"] = True
        self.blocked()

    def test_destroy(self):
        self.counts["resource-destructions"] = 1
        self.blocked()

    def test_override(self):
        self.run_data["attributes"]["status"] = "policy_override"
        self.blocked()

    def test_no_changes(self):
        self.run_data["attributes"] = {"status":"planned_and_finished","has-changes":False}
        self.counts["resource-additions"] = 0
        p.main(True)
        self.assertEqual(self.applies, 0)

    def test_pr_run(self):
        self.info["attributes"]["is-pull-request"] = True
        self.blocked()

    def test_monitor(self):
        a = dict(StateValue="OK", ActionsEnabled=True, AlarmActions=["topic"], OKActions=["topic"],
                 Namespace="AWS/Lambda", MetricName="Errors", Threshold=1, Period=300,
                 Statistic="Sum", EvaluationPeriods=1, ComparisonOperator="GreaterThanOrEqualToThreshold",
                 TreatMissingData="notBreaching", Dimensions=[{"Name":"FunctionName","Value":"ismail-dev"}])
        self.assertTrue(healthy(a, "topic", "ismail-dev"))
        self.assertFalse(healthy(a, "wrong", "ismail-dev"))
        self.assertFalse(healthy(dict(a, StateValue="ALARM"), "topic", "ismail-dev"))

    def test_sentinel_not_configured(self):
        del self.run_data["relationships"]["task-stages"]
        self.blocked()

    def test_failed_sentinel(self):
        self.policy["status"] = "failed"
        self.blocked()

    def test_wrong_workspace(self):
        self.ws["id"] = "ws-other"
        self.blocked()

    def test_multiple_resources(self):
        self.counts["resource-additions"] = 2
        self.blocked()

    def test_targeted_plan(self):
        self.run_data["attributes"]["target-addrs"] = ["module.alarm"]
        self.blocked()

    def upstream(self, stage, status="applied", sha="a"*40):
        self.enter(patch.dict(os.environ, {stage.upper()+"_RUN_ID": "run-"+stage}))
        self.enter(patch.dict(os.environ, {stage.upper()+"_SHA":"a"*40}))
        ws = deepcopy(self.ws)
        ws["id"] = "ws-"+stage
        ws["attributes"]["vcs-repo"]["branch"] = stage
        self.previous["organizations/org/workspaces/ismail-"+stage] = ws
        run = deepcopy(self.run_data)
        run["id"] = "run-"+stage
        run["attributes"] = {"status":status, "has-changes":True}
        run["relationships"]["workspace"]["data"]["id"] = "ws-"+stage
        run["relationships"]["configuration-version"]["data"]["id"] = "cv-"+stage
        self.previous["runs/run-"+stage] = run
        self.previous[f"configuration-versions/cv-{stage}/ingress-attributes"] = {
            "attributes": dict(self.info["attributes"], **{"commit-sha":sha,"branch":stage})}

    def test_old_working_directory_blocked(self):
        self.ws["attributes"]["working-directory"] = "dev"
        self.blocked()

    def test_failed_dev_apply_stops_staging(self):
        self.enter(patch.dict(os.environ, STAGE="staging", GITHUB_REF_NAME="staging"))
        for status in ("errored", "canceled", "applying", "pending", "discarded", "planned"):
            with self.subTest(status=status):
                self.upstream("dev", status)
                self.blocked()

    def test_no_verified_dev_output(self):
        self.enter(patch.dict(os.environ, STAGE="staging", GITHUB_REF_NAME="staging", DEV_RUN_ID=""))
        self.blocked()

    def test_old_dev_success_cannot_promote_new_commit(self):
        self.enter(patch.dict(os.environ, STAGE="staging", GITHUB_REF_NAME="staging"))
        self.upstream("dev", sha="other")
        self.blocked()

    def test_verified_dev_unlocks_staging(self):
        self.enter(patch.dict(os.environ, STAGE="staging", GITHUB_REF_NAME="staging"))
        self.upstream("dev")
        p.main(True)
        self.assertEqual(self.applies, 1)

    def test_production_requires_both_environments(self):
        self.enter(patch.dict(os.environ, STAGE="prod", GITHUB_REF_NAME="main"))
        self.upstream("dev", "errored")
        self.upstream("staging")
        self.blocked()
        self.upstream("dev")
        self.upstream("staging", "errored")
        self.blocked()
        self.upstream("staging")
        p.main(True)
        self.assertEqual(self.applies, 1)

    def test_dev_apply_errors_after_confirmation(self):
        original = self.api
        def failed_apply(path, body=None):
            response = original(path, body)
            if path.endswith("/actions/apply"):
                self.run_data["attributes"]["status"] = "errored"
            return response
        with patch.object(p, "api", failed_apply):
            with self.assertRaisesRegex(SystemExit, "errored"):
                p.main(True)
        self.assertEqual(self.applies, 1)
        self.assertFalse(os.path.exists(os.environ["GITHUB_OUTPUT"]))

    def test_verified_noop_still_requires_matching_sha(self):
        self.enter(patch.dict(os.environ, STAGE="staging", GITHUB_REF_NAME="staging"))
        self.upstream("dev", "planned_and_finished")
        dev = self.previous["runs/run-dev"]
        dev["attributes"]["has-changes"] = False
        dev["relationships"]["plan"]["data"]["id"] = "plan-dev"
        self.previous["plans/plan-dev"] = {"attributes":dict.fromkeys(self.counts, 0)}
        p.main(True)
        self.assertEqual(self.applies, 1)
