"""Regression checks for the native GitHub ruleset import files."""
import json
import unittest
from pathlib import Path


class Rulesets(unittest.TestCase):
    def test_target_contracts(self):
        for branch, previous in [('dev', None), ('staging', 'dev'), ('main', 'staging')]:
            with self.subTest(branch=branch):
                spec = json.loads(Path('.github/rulesets', branch + '.json').read_text())
                self.assertEqual(spec['conditions']['ref_name']['include'], ['refs/heads/' + branch])
                self.assertEqual(spec['enforcement'], 'active')
                self.assertEqual(spec['bypass_actors'], [])
                rules = {r['type']: r.get('parameters', {}) for r in spec['rules']}
                pr = rules['pull_request']
                self.assertEqual(pr['allowed_merge_methods'], ['merge'])
                self.assertEqual(pr['required_approving_review_count'], int(branch == 'main'))
                self.assertEqual(pr['require_last_push_approval'], branch == 'main')
                self.assertFalse(pr['require_code_owner_review'])
                checks = rules['required_status_checks']['required_status_checks']
                self.assertEqual({c['context'] for c in checks if c['integration_id'] == 15368},
                                 {'Workspace quality gate', 'Promotion source for ' + branch})
                required = rules.get('required_deployments', {}).get('required_deployment_environments', [])
                self.assertEqual(required, ['verified-' + previous] if previous else [])
