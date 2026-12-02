import contextlib
import io
import json
import platform
import unittest

from crossia.science import catalog, run_experiment


class ScienceTests(unittest.TestCase):
    def test_export_replays_every_advertised_pair(self):
        data = catalog()
        for pair in data['pairs']:
            with self.subTest(pair=pair):
                result = run_experiment(**pair, seed=104729)
                self.assertEqual(result['runtime'],
                                 f'{platform.python_implementation()} {platform.python_version()}')
                self.assertEqual(result['trials'], len(result['samples']))
                self.assertGreater(result['trials'], 1)
                self.assertEqual(result['supported'], result['candidate'] < result['baseline']
                                 and result['p_value'] < 0.05)
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    exec(compile(result['code'], '<exported experiment>', 'exec'), {})
                replay = json.loads(stdout.getvalue())
                for field, value in replay.items():
                    self.assertEqual(result[field], value)

    def test_seed_controls_the_simulation(self):
        pair = catalog()['pairs'][0]
        original = run_experiment(**pair, seed=7)
        self.assertEqual(original, run_experiment(**pair, seed=7))
        self.assertNotEqual(original['samples'], run_experiment(**pair, seed=8)['samples'])

    def test_rejects_unsupported_pair_and_non_integer_seed(self):
        with self.assertRaises(ValueError):
            run_experiment('diffusion', 'sensor-fusion', 7)
        for seed in (None, '42', 1.5, True):
            with self.assertRaises(ValueError):
                run_experiment('diffusion', 'load-balancing', seed)

    def test_catalogue_and_results_have_no_shared_mutable_fields(self):
        catalog()['theories'][0]['name'] = 'changed'
        self.assertNotEqual(catalog()['theories'][0]['name'], 'changed')
        pair = catalog()['pairs'][0]
        result = run_experiment(**pair, seed=17)
        result['mapping'][0]['target'] = 'changed'
        self.assertNotEqual(run_experiment(**pair, seed=17)['mapping'][0]['target'], 'changed')


if __name__ == '__main__':
    unittest.main()
