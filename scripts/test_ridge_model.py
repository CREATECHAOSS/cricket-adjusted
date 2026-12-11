"""Numerical and input-contract checks: python -m unittest discover -s scripts -p test_ridge_model.py"""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
import zipfile

import numpy as np
from numpy.testing import assert_allclose
from scipy import sparse
from scipy.optimize import check_grad

from ridge_model import (Fit, coefficient_design, eb_tune, fit_glm, make_design, main, neutral_rates, objective,
                         opponent_bins, posterior_cholesky, posterior_draws, posterior_variance, ratings,
                         read_archives)

FAMILIES = ('gaussian', 'poisson', 'binomial')


def problem(X, era=slice(0, 0)):
    X = sparse.csr_matrix(X)
    return SimpleNamespace(X=X, X2=X.multiply(X).tocsr(), era=era)


class NumericalTests(unittest.TestCase):
    def setUp(self):
        # Four groups, three columns; the last two columns form a random-walk (era) block.
        self.prob = problem([[1., 0., 0.], [0., 1., 0.], [1., 1., 1.], [0., 0., 1.]], era=slice(1, 3))
        runs = [[0, 1, 4, 0], [0, 2, 0], [1, 0, 6, 0, 2], [0, 0, 1]]
        wkts = [[0, 0, 0, 1], [0, 1, 0], [0, 0, 0, 0, 1], [0, 1, 0]]
        self.balls = [(r, w) for r, w in zip(runs, wkts)]
        self.pen = np.array([2., 7., 3.])

    def grouped(self, family):
        y = [w if family == 'binomial' else r for r, w in self.balls]
        n = np.array([len(v) for v in y], float)
        s1 = np.array([sum(v) for v in y], float)
        s2 = np.array([sum(x * x for x in v) for v in y], float)
        return n, s1, s2

    def expanded(self, family):
        rows, y = [], []
        for g, (r, w) in enumerate(self.balls):
            for value in (w if family == 'binomial' else r):
                rows.append(g)
                y.append(value)
        y = np.array(y, float)
        X = self.prob.X[rows]
        return problem(X, self.prob.era), np.ones(len(y)), y, y * y

    def test_gradients(self):
        rng = np.random.default_rng(0)
        for family in FAMILIES:
            n, s1, s2 = self.grouped(family)
            err = check_grad(lambda t: objective(t, self.prob, n, s1, s2, family, self.pen, 1.3)[0],
                             lambda t: objective(t, self.prob, n, s1, s2, family, self.pen, 1.3)[1],
                             rng.normal(scale=.3, size=4) + np.r_[-1, 0, 0, 0])
            self.assertLess(err, 1e-5, family)

    def test_grouping_is_exact(self):
        for family in FAMILIES:
            a = fit_glm(self.prob, *self.grouped(family), family, self.pen, 1.)
            b = fit_glm(*self.expanded(family), family, self.pen, 1.)
            assert_allclose(a.theta, b.theta, atol=1e-6, err_msg=family)

    def test_gaussian_matches_closed_form_with_random_walk(self):
        n, s1, _ = self.grouped('gaussian')
        fit = fit_glm(self.prob, n, s1, self.grouped('gaussian')[2], 'gaussian', self.pen, 1.)
        L = np.eye(3)
        L[1:, 1:] = np.tril(np.ones((2, 2)))  # coef = L @ params
        Z = np.c_[np.ones(4), self.prob.X.toarray() @ L]
        expected = np.linalg.solve(Z.T @ (n[:, None] * Z) + np.diag(np.r_[0., self.pen]), Z.T @ s1)
        assert_allclose(fit.theta, expected, atol=1e-8)
        assert_allclose(fit.coef(self.prob.era), L @ expected[1:], atol=1e-8)

    def test_integer_bootstrap_weights_equal_duplicated_groups(self):
        weights = np.array([2., 0., 1., 3.])
        for family in FAMILIES:
            n, s1, s2 = self.grouped(family)
            a = fit_glm(self.prob, n * weights, s1 * weights, s2 * weights, family, self.pen, 1.)
            rows = np.repeat(np.arange(4), weights.astype(int))
            b = fit_glm(problem(self.prob.X[rows], self.prob.era), n[rows], s1[rows], s2[rows], family, self.pen, 1.)
            assert_allclose(a.theta, b.theta, atol=1e-6, err_msg=family)

    def test_coefficient_design_reproduces_linear_predictor(self):
        theta = np.array([.2, -.4, .3, .5])
        fit = Fit('gaussian', theta, 1., 0, 0.)
        assert_allclose(coefficient_design(self.prob) @ theta, fit.eta(self.prob))

    def test_posterior_matches_exact_gaussian_covariance(self):
        n, s1, s2 = self.grouped('gaussian')
        fit = fit_glm(self.prob, n, s1, s2, 'gaussian', self.pen, 1.)
        A = coefficient_design(self.prob).toarray()
        exact = np.linalg.inv(A.T @ (n[:, None] * A) + np.diag(np.r_[0., self.pen]))
        chol = posterior_cholesky(self.prob, n, fit, self.pen)
        assert_allclose(posterior_variance(chol), np.diag(exact), rtol=1e-10)
        draws = np.array([d.theta for d in posterior_draws(fit, chol, 20000, np.random.default_rng(1))])
        assert_allclose(np.cov(draws.T), exact, atol=.02 * np.abs(exact).max())

    def test_shorter_careers_have_wider_posteriors(self):
        # Two players with identical true rates, one with a tenth of the balls, plus the rest of the league.
        X = sparse.csr_matrix([[1., 0.], [0., 1.], [0., 0.]])
        prob = problem(X)
        pen = np.array([4., 4.])
        for family, rate in [('poisson', .5), ('binomial', .016), ('gaussian', .5)]:
            n = np.array([400., 4000., 200000.])
            y = rate * n
            fit = fit_glm(prob, n, y, y if family == 'binomial' else y * 1.5, family, pen, 1.)
            var = posterior_variance(posterior_cholesky(prob, n, fit, pen))
            self.assertGreater(var[1], 2 * var[2], family)  # short career (column 1) vs long (column 2)

    def test_opponent_bins_preserve_weight_and_mean(self):
        rng = np.random.default_rng(3)
        values, n = rng.normal(size=500), rng.integers(1, 50, 500).astype(float)
        v, w = opponent_bins(values, n, bins=40)
        self.assertAlmostEqual(w.sum(), 1.)
        self.assertAlmostEqual(v @ w, np.average(values, weights=n))
        self.assertTrue(np.all(np.diff(v) > 0))

    def test_empirical_bayes_recovers_prior_sd(self):
        rng = np.random.default_rng(7)
        players, balls, tau = 300, 400, .3
        X = sparse.identity(players, format='csr')
        effects = rng.normal(scale=tau, size=players)
        n = np.full(players, balls, float)
        y = rng.normal(loc=effects[:, None], size=(players, balls))
        design = SimpleNamespace(X=X, X2=X, era=slice(0, 0), prior=np.array(['bat_spec'] * players))
        with redirect_stdout(io.StringIO()):
            lam, phi = eb_tune(design, n, y.sum(1), (y * y).sum(1), 'gaussian', iters=40)
        self.assertAlmostEqual(lam['bat_spec'] ** -.5, tau, delta=.04)
        self.assertAlmostEqual(phi, 1., delta=.03)


def ball(batter, bowler, non_striker, runs=0, extras=None, wickets=None):
    extras = extras or {}
    return dict(batter=batter, bowler=bowler, non_striker=non_striker,
                runs=dict(batter=runs, extras=sum(extras.values()), total=runs + sum(extras.values())),
                extras=extras, wickets=wickets or [])


def fixture(date='2020-01-01', city='Multan'):
    first = [ball('A', 'C', 'B', runs=4), ball('A', 'C', 'B', runs=2, extras={'noballs': 1}),
             ball('A', 'C', 'B', extras={'wides': 1}),
             ball('A', 'C', 'B', wickets=[dict(player_out='B', kind='run out')]),
             ball('A', 'C', 'E', wickets=[dict(player_out='A', kind='caught')]),
             ball('E', 'C', 'F', runs=1),
             ball('F', 'C', 'E', wickets=[dict(player_out='F', kind='retired hurt')])]
    second = [ball('C', 'A', 'D'), ball('C', 'A', 'D', runs=3), ball('D', 'A', 'C', runs=1),
              ball('C', 'A', 'D', wickets=[dict(player_out='C', kind='lbw')])]
    people = {k: k.lower() * 2 for k in 'ABCDEF'}
    return dict(info=dict(gender='male', match_type='Test', dates=[date], city=city, venue='Multan Cricket Stadium',
                          teams=['Pakistan', 'England'], players={'England': ['A', 'B', 'E', 'F'],
                                                                  'Pakistan': ['C', 'D']},
                          registry=dict(people=people)),
                innings=[dict(team='England', overs=[dict(over=0, deliveries=first)]),
                         dict(team='Pakistan', overs=[dict(over=0, deliveries=second)])])


class InputTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)

    def archive(self, matches, name='tests_json.zip'):
        path = self.path / name
        with zipfile.ZipFile(path, 'w') as z:
            for mid, match in matches.items():
                z.writestr(f'{mid}.json', json.dumps(match))
        return path

    def test_dismissal_accounting_positions_and_context(self):
        data = read_archives([self.archive({'1': fixture()})])
        self.assertEqual(data.audit['legal_balls'], 9)
        self.assertEqual(data.audit['illegal_deliveries'], 2)
        self.assertEqual(data.nonbowler_outs, 1)
        self.assertEqual(data.batting['aa'], {'runs': 6, 'balls': 3, 'outs': 1, 'legal_outs': 1})
        self.assertEqual(data.batting['bb']['outs'], 1)            # run out counts against the batter...
        self.assertEqual(data.bowling['cc']['outs'], 1)            # ...but never the bowler
        self.assertNotIn('outs', data.batting['ff'])               # retired hurt is not out
        self.assertEqual(data.bowling['cc']['runs'], 9)            # bat runs + no-ball + wide
        self.assertEqual(data.totals[:, 0].sum(), 9)
        self.assertEqual(data.totals[:, 3].sum(), 2)
        self.assertEqual(data.positions['ee'], [3])
        self.assertEqual(data.positions['dd'], [2])
        self.assertEqual(data.matches['1']['host'], 'Pakistan')
        self.assertEqual(data.innings_team[('1', 2)], 'Pakistan')

        design = make_design(data, {'cc': 'Spin', 'aa': 'Pace'})
        home = design.X[:, design.blocks['home']].toarray().ravel()
        innings = np.array([k[1] for k in data.keys])
        self.assertTrue(np.all(home[innings == 1] == -1) and np.all(home[innings == 2] == 1))
        self.assertTrue(design.bowl_part.all())                    # 6 and 4 balls in one Test
        self.assertEqual(design.prior[design.blocks['bowl']].tolist(), ['bowl_part', 'bowl_part'])
        self.assertEqual(design.blocks['era'].stop - design.blocks['era'].start, 0)  # single year
        self.assertEqual(sorted(design.levels['style_host']), [('Pace', 'Pakistan'), ('Spin', 'Pakistan')])

    def test_conflicting_duplicates_rejected(self):
        a = self.archive({'1': fixture()}, 'tests_a.zip')
        b = self.archive({'1': fixture(date='2021-01-01')}, 'tests_b.zip')
        with self.assertRaises(ValueError):
            read_archives([a, b])

    def test_null_model_rates_every_player_at_reference(self):
        data = read_archives([self.archive({'1': fixture()})])
        design = make_design(data, {})
        n = data.totals[:, 0]
        p = design.X.shape[1]
        fit_s = Fit('poisson', np.r_[np.log(.5), np.zeros(p)], 1., 0, 0.)
        fit_h = Fit('binomial', np.r_[np.log(.02 / .98), np.zeros(p)], 1., 0, 0.)
        assert_allclose(neutral_rates(fit_s, design, n, 'bat'), .5)
        r = ratings(fit_s, fit_h, design, n, .001)
        assert_allclose(r['bat']['main'], 100)
        assert_allclose(r['bowl']['main'], 100)
        assert_allclose(r['bat']['avg'], .5 / (.02 + .001))
        assert_allclose(r['bowl']['raa_ball'], 0, atol=1e-12)

    def test_end_to_end_smoke(self):
        matches = {str(i): fixture(date=f'20{10 + i}-01-01', city=['Multan', 'London', 'Perth', 'Galle'][i % 4])
                   for i in range(8)}
        raw = self.path / 'raw'
        raw.mkdir()
        with zipfile.ZipFile(raw / 'tests_json.zip', 'w') as z:
            for mid, match in matches.items():
                z.writestr(f'{mid}.json', json.dumps(match))
        out = io.StringIO()
        with redirect_stdout(out):
            main(['--raw-dir', str(raw), '--draws', '40', '--eb-iter', '3', '--holdout', '.25',
                  '--min-bat-balls', '1', '--min-bowl-balls', '1', '--export-min-balls', '1',
                  '--out', str(self.path / 'tests_ridge.json')])
        text = out.getvalue()
        self.assertIn('TOP 15 BATTERS', text)
        exported = json.loads((self.path / 'tests_ridge.json').read_text())
        self.assertEqual(set(exported), {'rows', 'meta'})
        bat = [r for r in exported['rows'] if r['role'] == 'bat']
        bowl = [r for r in exported['rows'] if r['role'] == 'bowl']
        self.assertTrue(bat and bowl)
        self.assertEqual(set(bat[0]), {'role', 'id', 'name', 'balls', 'raw_avg', 'true_avg', 'ci_low', 'ci_high',
                                       'conservative', 'true_bat_plus', 'surv_plus', 'score_plus', 'career_true_raa'})
        self.assertIn('wkts_plus', bowl[0])
        for r in exported['rows']:
            self.assertLessEqual(r['ci_low'], r['ci_high'])
            self.assertEqual(r['conservative'], r['ci_low'] if r['role'] == 'bat' else r['ci_high'])
        self.assertIn('ERA-LEAK CHECK', text)
        self.assertIn('Wrote ', text)


if __name__ == '__main__':
    unittest.main()
