import sys
import unittest
from unittest.mock import patch
sys.path.insert(0, "scripts")
import require_promotion as rules


class Protection(unittest.TestCase):
    def test_install_reactivate_and_recheck(self):
        for branch in ("main", "staging", "dev"):
            with patch.object(rules, "api") as api:
                api.side_effect = lambda path, method="GET", payload=None: (
                    [] if path.startswith("rulesets?") else
                    api.call_args_list[1].args[2]["rules"] if path.startswith("rules/") else {})
                rules.install(branch)
                spec = api.call_args_list[1].args[2]
                self.assertFalse(rules.protected(spec["rules"], "wrong"))
                self.assertEqual(spec["bypass_actors"], [])
                api.side_effect = [[dict(id=1, name=spec["name"])],
                                   dict(spec, enforcement="disabled"), {}, spec["rules"]]
                rules.install(branch)
                api.assert_any_call("rulesets/1", "PUT", {"enforcement":"active"})
                api.assert_called_with("rules/branches/" + branch)

    def test_creation(self):
        with patch.object(rules, "api") as api:
            saved = {}
            def fake(path, method="GET", payload=None):
                if method == "POST":
                    saved.update(payload)
                    return {"id": 12}
                if path == "rulesets/12":
                    return saved
                return []
            api.side_effect = fake
            rules.restrict_creation()
            self.assertEqual(saved["conditions"]["ref_name"],
                             {"include":["~ALL"], "exclude":["refs/heads/feature/*", "refs/heads/IEO-[0-9][0-9][0-9]"]})
            self.assertEqual(saved["rules"], [{"type":"creation"}])
            self.assertEqual(saved["bypass_actors"], [])

    def test_upgrade_feature_rule(self):
        legacy = dict(name="Create only feature branches", id=12, enforcement="active",
                      rules=[{"type":"creation"}], conditions={"ref_name":{
                          "include":["~ALL"], "exclude":["refs/heads/feature/*"]}})
        with patch.object(rules, "api") as api:
            def fake(path, method="GET", payload=None):
                if method == "PUT":
                    legacy.update(payload)
                return [legacy] if path.startswith("rulesets?") else legacy
            api.side_effect = fake
            rules.restrict_creation()
            self.assertIn("refs/heads/IEO-[0-9][0-9][0-9]",
                          legacy["conditions"]["ref_name"]["exclude"])

    def test_deferred_main(self):
        for args, expected in [(["--defer-main"], ["staging", "dev"]),
                               ([], ["main", "staging", "dev"])]:
            with patch.object(rules, "api") as api, patch.object(rules, "install") as install, \
                    patch.object(rules, "restrict_creation") as creation:
                rules.main(args)
                self.assertEqual([c.args[0] for c in install.call_args_list], expected)
                self.assertEqual([c.args[0] for c in api.call_args_list],
                                 ["branches/" + b for b in expected])
                creation.assert_called_once()
