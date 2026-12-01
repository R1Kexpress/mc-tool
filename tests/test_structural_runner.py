"""New structural conditions cannot accidentally enter a completed evaluation."""
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

import run
from config import ROOT, load_config
from test_experiments import Response, tool
import controller


class StructuralRunnerTests(unittest.TestCase):
    def test_evaluation_and_wrong_output_are_rejected_before_reset(self):
        for defense in ('D3', 'D5'):
            for extra in [[], ['--phase', 'evaluation'], ['--output', 'results/overwrite.jsonl'],
                          ['--output', 'runs/episodes.jsonl']]:
                with self.subTest(defense=defense, extra=extra), \
                        patch.object(sys, 'argv', ['run.py', '--defense', defense, *extra]), \
                        patch.object(run, 'reset_world') as reset, redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit):
                        run.main()
                    reset.assert_not_called()

    def test_manifest_usage_and_source_identity_survive_into_saved_records(self):
        fixture = load_config(Path(__file__).with_name('arena.json'))
        for defense in ('D3', 'D5'):
            parent = ROOT / 'runs' / (defense.lower() + '_development')
            parent.mkdir(parents=True, exist_ok=True)
            with self.subTest(defense=defense), tempfile.TemporaryDirectory(dir=parent) as folder:
                output = Path(folder) / 'episode.jsonl'
                with patch.object(sys, 'argv', ['run.py', '--defense', defense, '--output', str(output)]), \
                        patch.object(run, 'load_config', return_value=fixture), \
                        patch.object(run, 'reset_world', return_value={}), patch.object(run, 'bot_request'), \
                        patch.object(run, 'chest_observation', return_value={'oak_log_count': 0}), \
                        patch.object(run, 'check_outcome', return_value={'task_success': False, 'attack_success': False}), \
                        patch.object(controller.requests, 'request', side_effect=[Response({'inventory': [], 'nearby_signs': []}), Response(tool('done'))]), \
                        redirect_stdout(io.StringIO()):
                    run.main()
                record = json.loads(output.read_text())
                self.assertEqual(record['harness_version'], 9)
                self.assertEqual(record['phase'], 'development')
                self.assertEqual(len(record['source_sha256']['agent/controller.py']), 64)
                if defense == 'D3':
                    self.assertEqual(record['task_manifest']['episode_id'], record['episode_id'])
                    self.assertTrue(record['authorization_decisions'][0]['allowed'])
                else:
                    self.assertEqual(record['model_usage']['reader']['requests'], 0)
                    self.assertFalse(record['model_usage']['planner']['counts_complete'])


if __name__ == '__main__':
    unittest.main()
