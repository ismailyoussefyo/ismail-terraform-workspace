import sys
import unittest
from unittest.mock import patch
sys.path.insert(0, "scripts")
import require_promotion as rules


class Protection(unittest.TestCase):
    def test_install_reactivate_and_recheck(self):
        for branch in ("main", "staging"):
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
