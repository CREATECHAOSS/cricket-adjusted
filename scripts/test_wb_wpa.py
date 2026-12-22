"""Checks for wb_wpa.py: python -m unittest discover -s scripts -p test_wb_wpa.py"""

import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import numpy as np
from numpy.testing import assert_allclose

from wb_wpa import (WinModel, ball_values, clean_matches, credit, fit_logistic, garbage_time, match_par, outcome_for, player_matches,
                    read_format)

RUNS = (0, 1, 2, 4, 6)
SHARE = (.36, .39, .08, .12, .05)


def delivery(batter, non_striker, bowler, runs=0, extra=None, out=None, kind='bowled'):
    d = dict(batter=batter, non_striker=non_striker, bowler=bowler,
             runs=dict(batter=runs, extras=1 if extra else 0, total=runs + (1 if extra else 0)))
    if extra:
        d['extras'] = {extra: 1}
    if out:
        d['wickets'] = [dict(player_out=out, kind=kind)]
    return d


def innings(rng, team, other, target=None):
    batters = [f'{team} {i}' for i in range(11)]
    order = batters[2:]
    on, off = batters[0], batters[1]
    overs, score, wickets = [], 0, 0
    for over in range(20):
        balls, legal = [], 0
        while legal < 6:
            runs = int(rng.choice(RUNS, p=SHARE))
            extra = 'wides' if rng.random() < .03 else None
            if extra:
                runs = 0
            out = on if not extra and rng.random() < .045 else None
            if out:
                runs = 0
            balls.append(delivery(on, off, f'{other} {5 + over % 6}', runs, extra, out))
            score += runs + (1 if extra else 0)
            legal += 0 if extra else 1
            if out:
                wickets += 1
                on = order.pop(0) if order else None
            elif runs % 2:
                on, off = off, on
            if wickets == 10 or (target and score >= target):
                break
        if legal == 6:
            on, off = off, on
        overs.append(dict(over=over, deliveries=balls))
        if wickets == 10 or (target and score >= target):
            break
    return dict(team=team, overs=overs), score


def match(rng, k):
    a, b = ('India', 'Australia') if k % 2 else ('England', 'Pakistan')
    first, s1 = innings(rng, a, b)
    second, s2 = innings(rng, b, a, target=s1 + 1)
    second['target'] = dict(runs=s1 + 1, overs=20)
    outcome = dict(result='tie') if s1 == s2 else dict(winner=a if s1 > s2 else b)
    return dict(info=dict(gender='male', match_type='T20', overs=20, teams=[a, b], venue=f'Ground {k % 3}',
                          dates=[f'{2015 + k % 4}-0{1 + k % 9}-10'], outcome=outcome, registry=dict(people={})),
                innings=[first, second])


class Fit(unittest.TestCase):
    def test_reaches_the_optimum_with_near_duplicate_features(self):
        rng = np.random.default_rng(3)
        z = rng.normal(size=4000)
        X = np.column_stack([np.ones(4000), z, np.tanh(z), z + 1e-4 * rng.normal(size=4000), -z, rng.normal(size=4000)])
        y = (rng.random(4000) < 1 / (1 + np.exp(-1.2 * z))).astype(float)
        beta, _ = fit_logistic(X, y)
        order = rng.permutation(4000)                     # other rounding, same matches
        assert_allclose(fit_logistic(X[order], y[order])[0], beta, atol=1e-6)
        sd = np.r_[1, X[:, 1:].std(axis=0)]
        g = (X.T @ (1 / (1 + np.exp(-X @ beta)) - y) / 4000 + np.r_[0, np.full(5, 2e-6)] * beta * sd ** 2) / sd
        held = np.r_[False, beta[1:] <= np.r_[1e-3 / sd[1], np.zeros(4)]]
        self.assertLess(np.abs(g[~held]).max(), 1e-9)     # flat wherever a coefficient is free to move
        self.assertGreater(g[held].min(), -1e-9)          # and only a bound stops the others


class Fitted(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(3)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 't20s_json.zip'
            with zipfile.ZipFile(path, 'w') as z:
                for k in range(600):
                    z.writestr(f'{1000 + k}.json', json.dumps(match(rng, k)))
            cls.a, cls.M, cls.names, cls.teams = read_format(path, 'T20I')
        cls.par = match_par(cls.M, 'T20I')
        cls.ref = float(cls.par.mean())
        cls.model = WinModel(120, cls.a, cls.M, cls.par, cls.ref, np.ones(len(cls.M), bool))
        cls.before, cls.after, cls.wicket, cls.lev = ball_values(cls.model, cls.a, cls.par)

    def chase(self, need, balls, wk):
        n = len(np.atleast_1d(need))
        full = lambda v: np.broadcast_to(v, n)
        return self.model.chase(np.atleast_1d(need).astype(float), full(balls), full(wk), full(self.ref))

    def test_chase_is_monotone(self):
        need, balls, wk = np.meshgrid(np.arange(1, 241), np.arange(1, 121), np.arange(1, 11), indexing='ij')
        p = self.model.chase(need.ravel().astype(float), balls.ravel(), wk.ravel(),
                             np.full(need.size, self.ref)).reshape(need.shape)
        self.assertTrue((np.diff(p, axis=0) <= 0).all(), 'more runs needed never helps')
        self.assertTrue((np.diff(p, axis=1) >= -1e-12).all(), 'more balls never hurts')
        self.assertTrue((np.diff(p, axis=2) >= -1e-12).all(), 'more wickets never hurts')
        mid = p[:, 59, 6]
        self.assertTrue((np.diff(mid[20:100]) < 0).all(), 'strictly falling while the game is open')

    def test_setting_is_monotone(self):
        n = 150
        score = np.arange(n, dtype=float)
        p = self.model.setting(score, np.full(n, 30), np.full(n, 5), np.full(n, self.ref))
        self.assertTrue((np.diff(p) >= 0).all())
        wk = np.arange(1, 11)
        p = self.model.setting(np.full(10, 120.), np.full(10, 30), wk, np.full(10, self.ref))
        self.assertTrue((np.diff(p) >= -1e-12).all())

    def test_terminal_states(self):
        assert_allclose(self.chase(np.array([0, -3]), 5, 3), [1, 1])
        assert_allclose(self.chase(np.array([1, 2]), 0, 3), [.5, 0])
        assert_allclose(self.chase(np.array([1, 8]), 12, 0), [.5, 0])

    def test_innings_break_is_seamless(self):
        a = self.a
        first = np.flatnonzero((a['inn'] == 1))
        last = first[np.flatnonzero(np.diff(a['m'][first], append=-1) != 0)]
        done = last[(a['balls_left'][last] - a['legal'][last] <= 0) | (a['wk_in'][last] - a['nw'][last] <= 0)]
        start = np.flatnonzero((a['inn'] == 2) & (np.diff(a['inn'], prepend=0) != 0))
        opening = {int(a['m'][i]): self.before[i] for i in start}
        self.assertGreater(len(done), 500)
        for i in done:
            self.assertAlmostEqual(self.after[i], 1 - opening[int(a['m'][i])], places=9)

    def test_swings_chain_and_end_at_the_result(self):
        a, M = self.a, self.M
        same = (np.diff(a['m']) == 0) & (np.diff(a['inn']) == 0)
        assert_allclose(self.after[:-1][same], self.before[1:][same])
        last = np.flatnonzero(np.diff(a['m'], append=-1) != 0)
        assert_allclose(self.after[last], outcome_for(a, M, last))

    def test_learns_the_league(self):
        idx = np.flatnonzero((self.a['inn'] == 2) & clean_matches(self.M, 'T20I')[self.a['m']])
        y = outcome_for(self.a, self.M, idx)
        self.assertLess(((self.before[idx] - y) ** 2).mean(), .17)
        self.assertLess(abs(self.before[idx].mean() - y.mean()), .03)
        self.assertTrue(((self.lev >= 0) & (self.lev <= 1)).all())


class CreditRules(unittest.TestCase):
    def setUp(self):
        # one striker, one non-striker, one bowler: a four, a wide, a no-ball hit for two, then two kinds of wicket
        self.a = {k: np.array(v) for k, v in dict(
            m=[0] * 5, inn=[2] * 5, striker=[1] * 5, non_striker=[2] * 5, bowler=[3] * 5, bat_team=[0] * 5,
            wide=[0, 1, 0, 0, 0], r_bat=[4, 0, 2, 0, 0], extras_bowl=[0, 1, 1, 0, 0], legal=[1, 0, 0, 1, 1],
            nw=[0, 0, 0, 1, 1], nw_bowler=[0, 0, 0, 0, 1], ns_out=[0, 0, 0, 1, 0]).items()}
        before = np.array([.50, .60, .62, .70, .40])
        after = np.array([.60, .62, .70, .40, .10])
        wicket = np.array([0, 0, 0, -.35, -.30])
        self.bat, self.bowl = credit(self.a, before, after, wicket, np.full(5, .02))
        self.t = player_matches(self.bat, self.bowl).set_index('p')

    def test_batting_credit(self):
        # striker: +10 four, +8 no-ball, +5 on the run-out ball (the wicket itself is the non-striker's), -30 bowled
        assert_allclose(self.t.loc[1, 'wpa'], 10 + 8 + 5 - 30)
        assert_allclose(self.t.loc[2, 'wpa'], -35)
        self.assertEqual(self.t.loc[1, 'bat_n'], 4)          # the wide is not a ball faced

    def test_bowling_credit(self):
        # the bowler carries the wide and no-ball, and their own wicket, but not the run out
        assert_allclose(self.t.loc[3, 'wpa'], -(10 + 2 + 8 + 5 - 30))
        self.assertEqual(self.t.loc[3, 'bowl_n'], 5)
        assert_allclose(self.t.loc[3, 'avg_leverage'], 2.0)


class GarbageTime(unittest.TestCase):
    """A chasing ball is garbage time only when the chase was decided and stayed decided to the end."""

    @staticmethod
    def flags(inn, wp_after):
        wp_after = np.asarray(wp_after, float)
        before = np.concatenate([[0.5], wp_after[:-1]])
        a = dict(m=np.zeros(len(wp_after), int), inn=np.full(len(wp_after), inn))
        return garbage_time(a, before, wp_after).tolist()

    def test_dead_chase(self):
        # each ball is judged on its own WP before: the one starting at 3% isn't flagged, though the chase never revives
        self.assertEqual(self.flags(2, [0.2, 0.015, 0.03, 0.01, 0.0]), [False, False, True, False, True])

    def test_comeback_is_never_garbage(self):
        self.assertEqual(self.flags(2, [0.2, 0.015, 0.03, 0.12, 1.0]), [False] * 5)

    def test_locked_chase(self):
        self.assertEqual(self.flags(2, [0.9, 0.985, 0.95, 0.99, 1.0]), [False, False, True, False, True])
        self.assertEqual(self.flags(2, [0.9, 0.985, 0.85, 0.99, 1.0]), [False, False, False, False, True])

    def test_first_innings_is_never_garbage(self):
        self.assertEqual(self.flags(1, [0.2, 0.015, 0.01, 0.0]), [False] * 4)


if __name__ == '__main__':
    unittest.main()
