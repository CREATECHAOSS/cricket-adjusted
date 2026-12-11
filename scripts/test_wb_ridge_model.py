"""Checks for wb_ridge_model.py: python -m unittest discover -s scripts -p test_wb_ridge_model.py"""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import numpy as np
from numpy.testing import assert_allclose

from ridge_model import fit_glm
from wb_ridge_model import (Balls, Groups, INT_COLS, K_BOWLER, K_NONE, K_OTHER, ball_values, bat_role, contrast_sd, eb_rate,
                            group_rows, innings_state, main, make_design, penalty_vector, rating_contrasts,
                            read_format, schur_cholesky, theta_hessian)

LAM = {'bat_spec': 50., 'bat_tail': 30., 'bowl_front': 80., 'bowl_part': 40., 'match': 200., 'venue': 300.,
       'era': 900., 'style_venue': 500., 'style_match': 400.}


def league(seed=0, matches=24, batters=16, bowlers=10, balls_per=90, talent=None, skip=None):
    """Synthetic per-ball league: y = batter effect + bowler effect + match noise + ball noise."""
    rng = np.random.default_rng(seed)
    bat_eff = rng.normal(0, .3, batters) if talent is None else talent[0]
    bowl_eff = rng.normal(0, .3, bowlers) if talent is None else talent[1]
    m = np.repeat(np.arange(matches), balls_per)
    inn = rng.integers(1, 3, len(m))
    phase = rng.integers(0, 3, len(m))
    wb = rng.integers(0, 3, len(m))
    bat = rng.integers(0, batters, len(m))
    bowl = batters + rng.integers(0, bowlers, len(m))
    if skip is not None:   # thin out one batter's balls
        drop = (bat == skip[0]) & (rng.random(len(m)) > skip[1])
        keep = ~drop
        m, inn, phase, wb, bat, bowl = m[keep], inn[keep], phase[keep], wb[keep], bat[keep], bowl[keep]
    y = (bat_eff[bat] + bowl_eff[bowl - batters] + rng.normal(0, .2, matches)[m]
         + rng.normal(0, 1, len(m)) + rng.integers(0, 3, len(m)) * .5)
    P = batters + bowlers
    ctx = dict(match_venue=np.arange(matches) % 3, match_year=2010 + np.arange(matches) % 4,
               match_home=np.tile([[1., -1.]], (matches, 1)), tail=np.arange(P) % 5 == 4,
               part=np.arange(P) % 4 == 3, style=np.arange(P) % 3)
    return (m, inn, phase, wb, bat, bowl, y), ctx


def design_for(G, ctx):
    return make_design(G, ctx['match_venue'], ctx['match_year'], ctx['match_home'], ctx['tail'], ctx['part'],
                       ctx['style'])


class ModelTests(unittest.TestCase):
    def test_grouping_is_exact(self):
        cols, ctx = league()
        grouped = group_rows(*cols)
        self.assertLess(len(grouped.n), len(cols[0]))
        m, inn, phase, wb, bat, bowl, y = cols
        ones = np.ones(len(y))
        expanded = Groups(m, inn, phase, wb, bat, bowl, ones, y, y * y)
        dg, de = design_for(grouped, ctx), design_for(expanded, ctx)
        self.assertEqual(dg.X.shape[1], de.X.shape[1])
        pen = penalty_vector(dg, LAM)
        a = fit_glm(dg, grouped.n, grouped.s1, grouped.s2, 'gaussian', pen, 1.)
        b = fit_glm(de, expanded.n, expanded.s1, expanded.s2, 'gaussian', pen, 1.)
        assert_allclose(a.theta, b.theta, atol=1e-6)
        # the posterior is identical too
        ca, ka = schur_cholesky(dg, grouped.n, 1., pen)
        cb, kb = schur_cholesky(de, expanded.n, 1., pen)
        D, ubar, _ = rating_contrasts(dg, grouped.n, 'bat')
        assert_allclose(contrast_sd(ca, ka, D, ubar), contrast_sd(cb, kb, D, ubar), rtol=1e-8)

    def test_signs_and_centering(self):
        bat_eff = np.zeros(16)
        bat_eff[0] = .6          # great batter: +60 runs/100 balls
        bowl_eff = np.zeros(10)
        bowl_eff[0] = .6         # bad bowler: concedes 60 more per 100
        bowl_eff[1] = -.6        # good bowler
        cols, ctx = league(seed=1, matches=40, balls_per=150, talent=(bat_eff, bowl_eff))
        G = group_rows(*cols)
        d = design_for(G, ctx)
        fit = fit_glm(d, G.n, G.s1, G.s2, 'gaussian', penalty_vector(d, LAM), 1.)
        for role in ('bat', 'bowl'):
            D, ubar, balls = rating_contrasts(d, G.n, role)
            own = D.T @ fit.theta - ubar @ fit.theta
            self.assertAlmostEqual(float(balls @ own), 0., places=8)   # 0 = ball-weighted average player
            if role == 'bat':
                self.assertEqual(int(np.argmax(own)), 0)
                self.assertGreater(own[0], .3)
            else:
                saved = -own                                            # bowling sign: positive = runs saved
                self.assertEqual(int(np.argmin(saved)), list(d.bowl_codes).index(16))
                self.assertEqual(int(np.argmax(saved)), list(d.bowl_codes).index(17))
                self.assertLess(saved[list(d.bowl_codes).index(16)], -.3)
                self.assertGreater(saved[list(d.bowl_codes).index(17)], .3)

    def test_schur_complement_matches_dense_posterior(self):
        cols, ctx = league(seed=2, matches=12, balls_per=60)
        G = group_rows(*cols)
        d = design_for(G, ctx)
        pen = penalty_vector(d, LAM)
        phi = 1.3
        H = theta_hessian(d, G.n, phi, pen).toarray()
        cov = np.linalg.inv(H)
        chol, keep = schur_cholesky(d, G.n, phi, pen)
        for role in ('bat', 'bowl'):
            D, ubar, _ = rating_contrasts(d, G.n, role)
            C = D.toarray() - ubar[:, None]
            exact = np.sqrt(np.einsum('ij,ik,kj->j', C, cov, C))
            assert_allclose(contrast_sd(chol, keep, D, ubar), exact, rtol=1e-8)

    def test_shorter_careers_have_wider_intervals(self):
        cols, ctx = league(seed=3, matches=40, balls_per=150, talent=(np.zeros(16), np.zeros(10)), skip=(0, .1))
        G = group_rows(*cols)
        d = design_for(G, ctx)
        pen = penalty_vector(d, LAM)
        chol, keep = schur_cholesky(d, G.n, 1., pen)
        D, ubar, balls = rating_contrasts(d, G.n, 'bat')
        sd = contrast_sd(chol, keep, D, ubar)
        short = list(d.bat_codes).index(0)
        same_role = [i for i, c in enumerate(d.bat_codes) if c != 0 and not d.bat_tail[i]]
        self.assertLess(balls[short], .2 * np.median(balls[same_role]))
        self.assertGreater(sd[short], 1.5 * np.max(sd[same_role]))
        # and every interval narrows as balls grow within a role
        order = np.argsort(balls[same_role])
        self.assertGreater(sd[same_role][order[0]], sd[same_role][order[-1]])

    def test_eb_rate(self):
        n = np.array([100., 1000., 10000., 0.])
        same = eb_rate(np.array([-2., -20., -200., 0.]), n, 11110 * .4, 11100)
        assert_allclose(same[0][:3], -.02 * np.ones(3) * 11100 / 11100, atol=1e-12)   # no spread: all at the mean
        rng = np.random.default_rng(4)
        true = rng.normal(0, .05, 400)
        n = rng.integers(50, 3000, 400).astype(float)
        tot = np.array([rng.normal(t, 1, int(k)).sum() for t, k in zip(true, n)])
        post, var, mu, tau = eb_rate(tot, n, float(n.sum() * (1 + .05 ** 2)), n.sum())
        self.assertAlmostEqual(tau, .05, delta=.015)
        raw = tot / n
        self.assertTrue(np.all(np.abs(post - mu) <= np.abs(raw - mu) + 1e-12))   # shrinks toward the mean
        self.assertGreater(var[np.argmin(n)], var[np.argmax(n)])


# ----------------------------------------------------------------------------- Cricsheet input contract

def ball(batter, bowler, non_striker, runs=0, extras=None, wickets=None):
    extras = extras or {}
    return dict(batter=batter, bowler=bowler, non_striker=non_striker,
                runs=dict(batter=runs, extras=sum(extras.values()), total=runs + sum(extras.values())),
                extras=extras, wickets=wickets or [])


def t20(date='2020-01-01', teams=('India', 'Australia'), gender='male', city='Mumbai', rng=None):
    if rng is None:
        first = [ball('A', 'C', 'B', runs=4), ball('A', 'C', 'B', extras={'wides': 1}),
                 ball('A', 'C', 'B', runs=1, extras={'noballs': 1}),
                 ball('B', 'C', 'A', wickets=[dict(player_out='A', kind='run out')]),
                 ball('B', 'C', 'E', wickets=[dict(player_out='B', kind='caught')]),
                 ball('E', 'C', 'F', runs=6)]
        innings = [dict(team=teams[0], overs=[dict(over=0, deliveries=first)]),
                   dict(team=teams[1], overs=[dict(over=0, deliveries=[ball('C', 'A', 'D', runs=2)])])]
    else:
        innings = []
        for t, (bats, bowls) in enumerate([('ABEFGH', 'CDIJ'), ('CDIJKL', 'ABEF')]):
            overs, order, wk = [], list(bats), 0
            for o in range(20):
                dl = []
                for _ in range(6):
                    if wk >= len(order) - 1:
                        break
                    r = int(rng.choice([0, 0, 1, 1, 2, 4, 6]))
                    w = rng.random() < .05
                    dl.append(ball(order[wk], bowls[o % len(bowls)], order[wk + 1], runs=0 if w else r,
                                   wickets=[dict(player_out=order[wk], kind='bowled')] if w else None))
                    wk += w
                if dl:
                    overs.append(dict(over=o, deliveries=dl))
            innings.append(dict(team=teams[t], overs=overs))
    people = {k: k.lower() * 8 for k in 'ABCDEFGHIJKL'}
    return dict(info=dict(gender=gender, match_type='T20', dates=[date], city=city, venue='Wankhede Stadium, Mumbai',
                          teams=list(teams), overs=20, players={teams[0]: list('ABEFGH'), teams[1]: list('CDIJKL')},
                          registry=dict(people=people)), innings=innings)


class InputTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)

    def archive(self, matches, name='t20s_json.zip'):
        path = self.path / name
        with zipfile.ZipFile(path, 'w') as z:
            for mid, match in matches.items():
                z.writestr(f'{mid}.json', json.dumps(match))
        return path

    def test_filters_and_dismissal_accounting(self):
        path = self.archive({'1': t20(), '2': t20(gender='female'), '3': t20(teams=('India', 'Nepal'))})
        B = read_format(path, 'T20I')
        self.assertEqual(len(B.matches), 1)                       # women's and associate matches excluded
        self.assertEqual(B.matches[0]['home'], [1, -1])            # India batting first in Mumbai
        self.assertEqual(B.matches[0]['venue'], 'Wankhede Stadium')
        code = {n: i for i, n in enumerate(B.names)}
        grid = np.tile(np.linspace(0, 160, 121)[:, None], (1, 11)) * np.linspace(1, 0, 11)[None, :]
        V = ball_values(B, grid)
        first = B['inn'] == 1
        # wide: not a contest ball, its run goes to the bowler's extras; no-ball: faced, 1 penalty run
        self.assertEqual(V['contest'][first].tolist(), [True, False, True, True, True, True])
        self.assertEqual(V['pen_ex'][first].tolist(), [0, 1, 1, 0, 0, 0])
        # the run out (of A, the non-striker) is charged to A outside the contest; the catch is the bowler's
        ro = np.flatnonzero(V['ro_player'] >= 0)
        self.assertEqual(ro.tolist(), [3])
        self.assertEqual(V['ro_player'][3], code['A'])
        self.assertLess(V['ro_cost'][3], 0)
        self.assertEqual(B['k1'][3], K_OTHER)
        self.assertEqual(B['k1'][4], K_BOWLER)
        S = innings_state(B)
        self.assertEqual(S['w_before'][first].tolist(), [0, 0, 0, 0, 1, 2])
        self.assertEqual(S['b_before'][first].tolist(), [120, 119, 119, 119, 118, 117])
        wkt_cost = grid[117, 2] - grid[117, 1]
        assert_allclose(V['y'][4], 0 + (grid[117, 1] - grid[118, 1]) + wkt_cost)
        assert_allclose(V['ro_cost'][3], grid[118, 1] - grid[118, 0])
        self.assertEqual(V['y'][3] + (grid[119, 0] - grid[118, 0]), 0)   # the run-out ball's contest value: dot only
        self.assertEqual(B['k1'][0], K_NONE)
        self.assertEqual(set(INT_COLS), set(B.cols))

    def test_end_to_end_smoke(self):
        rng = np.random.default_rng(5)
        raw = self.path / 'raw'
        raw.mkdir()
        with zipfile.ZipFile(raw / 'ipl_json.zip', 'w') as z:
            for i in range(20):
                match = t20(date=f'20{10 + i % 5}-04-0{1 + i % 9}', teams=('Mumbai Indians', 'Chennai Super Kings'),
                            city=['Mumbai', 'Chennai'][i % 2], rng=rng)
                z.writestr(f'{i}.json', json.dumps(match))
        out = io.StringIO()
        with redirect_stdout(out):
            tables = main(['--formats', 'IPL', '--raw-dir', str(raw), '--eb-iter', '4', '--top', '5',
                           '--venue-min-matches', '1', '--out-dir', str(self.path / 'out')])
        text = out.getvalue()
        for heading in ('EMPIRICAL-BAYES', 'HELD-OUT ERROR', 'LAPLACE POSTERIOR', 'VENUES', 'ERA-LEAK CHECK',
                        'TOP 5 IPL BATTERS', 'SPOT CHECKS'):
            self.assertIn(heading, text)
        T = tables['IPL']
        for role in ('bat', 'bowl'):
            self.assertTrue(np.all(T[role]['sd'] > 0))
            self.assertAlmostEqual(float(T[role]['balls'] @ T[role]['true'] / T[role]['balls'].sum()), 0., places=6)
        exported = json.loads((self.path / 'out' / 'wb_ridge_IPL.json').read_text(encoding='utf-8'))
        self.assertEqual(set(exported), {'rows', 'meta'})
        self.assertTrue(exported['rows'])
        for r in exported['rows']:
            self.assertEqual(set(r), {'role', 'id', 'name', 'balls', 'raw_raa_100', 'true_raa_100', 'ci_low', 'ci_high',
                                      'proven_floor', 'career_true_raa', 'teams', 'bat_role', 'bowl_style', 'bowl_type'})
            self.assertTrue(set(r['teams']) <= {'Mumbai Indians', 'Chennai Super Kings'})
            self.assertGreaterEqual(r['balls'], 250)
            self.assertLessEqual(r['ci_low'], r['true_raa_100'])
            self.assertLessEqual(r['true_raa_100'], r['ci_high'])
            self.assertEqual(r['proven_floor'], r['ci_low'])
        venues = next(m for m in exported['meta'] if m['label'] == 'Venues')['venues']
        self.assertEqual(venues[0]['venue'], 'Wankhede Stadium')
        self.assertEqual(set(venues[0]), {'venue', 'city', 'matches', 'runs_100'})
        # relabelling an existing export leaves it as it was written
        path = self.path / 'out' / 'wb_ridge_IPL.json'
        before = path.read_bytes()
        with redirect_stdout(io.StringIO()):
            main(['--formats', 'IPL', '--raw-dir', str(raw), '--out-dir', str(self.path / 'out'), '--meta-only'])
        self.assertEqual(path.read_bytes(), before)

    def test_bat_role_is_the_most_common_one(self):
        self.assertEqual(bat_role([1, 2, 1, 3, 3]), 'Opener (1–2)')   # 1 and 2 count together
        self.assertEqual(bat_role([5, 6, 7, 3]), 'Middle / Finisher (5–7)')
        self.assertEqual(bat_role([2, 4, 4, 2, 5]), 'Top order (3–4)')   # tie: the median position decides
        self.assertEqual(bat_role([12]), 'Lower order (8–11)')   # concussion substitute


if __name__ == '__main__':
    unittest.main()
