// Plain-English explainers for the Tests page, opened through the shared popover (assets/explain.js).
// Cards get a "?" circle after their title; column headers, stat tiles and toggles get the quieter dotted cue
// (the metric-guide terms themselves are registered by assets/tests-polish.js). Benchmarks are read off the default
// tables and the True Talent ratings (December 2026 data). The maths stays on the For Nerds page.
(function () {
  const E = window.Explain;
  if (!E) return;
  const bowlRole = (sel) => !!document.querySelector(sel + '[aria-pressed="true"]');

  // ---------- tier 1: cards and charts ----------
  E.cards([
    ['#true-talent-title', 'c:tt', 'One row per player, best first. The solid dot is what they would average against an average attack on an average pitch; the hollow ring is their raw average and the shaded bar is how sure we can be. For batters about 45 is top-10% and the best reach the mid-50s; for bowlers (lower is better) about 26 is top-10%.'],
    ['#era-card h3', 'c:erapar', 'How many runs a wicket cost in Tests each year since 1877, tail included. The line is the five-year par used to adjust every career for its era: around 30 is normal today, and the dips are eras when bowlers ruled. The gaps are the world wars.'],
    ['#era-movement h3', 'c:eramove', 'Each row joins a player\'s raw average (open dot) to their era-adjusted average (filled dot). A long move to the right means their era made batting (or bowling) unusually hard, so the raw number undersold them. Most careers move by less than 2 runs, so a shift of 3 or more is a big one.'],
    ['#era-volume h3', 'c:eravol', 'Each dot is a career: across is how long it lasted, up is Era index, where 100 is an average Test player of the time. Up and to the right is rare: staying 50% above par (150) over 150+ innings is the mark of the all-time greats.'],
    ['#alltime-card h3', 'c:atbat', 'Every Test batter since 1877 who qualifies, with their average adjusted to the all-time par so different eras compare. Era index 100 is par for their time; 150 makes the top 50 and 200 is legendary.'],
    ['#alltime-bowl-card h3', 'c:atbowl', 'Every Test bowler with 100+ wickets since 1877, with their average adjusted to the all-time par (lower is better). Era index 100 is par for their time, higher is better; 120 makes the top 50 and 145 or more is exceptional.'],
    ['#xbat-card h3', 'c:xbat', 'Each batter against what an average batter would have done on exactly the same balls since 2001: same pitches, same bowlers, same stage of the innings. Bat+ 100 is expected; 120 is very good and 145 or more is the elite.'],
    ['#xbowl-card h3', 'c:xbowl', 'Each bowler against what an average bowler would have done with exactly the same balls since 2001: same batters, same pitches, same stage of the innings. Bowl+ 100 is expected; 115 is very good and 140 or more is the elite.'],
    ['#ht-greatest-title', 'c:htg', 'The 25 biggest single-Test performances since 1877, from the scorecards. Each is scored as runs above that Test\'s own par, put on a neutral 31-par pitch, so runs on a minefield count for more than runs on a road. Making this top 25 takes about +320 with the bat or +300 with the ball.'],
    ['#grp-spotlight .tc-group-title', 'c:spot', 'The selected player at a glance, from the ball-by-ball model since 2001. Each tile is a percentile among qualifying players, where 100 on the + scores is an average player in the same situations and Match factor 1.00 is level with the rest of their Tests. Hover a tile\'s label for what it measures.', 'Player spotlight'],
    ['#career-story-title', 'c:cs', 'How one player\'s Bat+ or Bowl+ rose and fell over a rolling run of Tests, with 100 as an average player. The best sustained stretch is marked as the peak; a slump only shows if 10 or more Tests in a row ran well below the player\'s own career level after a better spell. Many careers have no slump at all.'],
    ['#career-compare h3', 'c:peak', 'Up to eight players\' Bat+ or Bowl+ year by year, with the band at 100 as expected. "Career year" lines careers up from their debut, so you can compare who peaked early; "Rolling peak" pools three years to smooth the noise. A year above 150 is a top-10% season.'],
    ['#bat-average-title', 'c:batavg', 'Bars are actual batting averages; markers are what an average batter would have averaged on exactly the same balls. A bar well past its marker means the batter beat their conditions: 10 runs or more beyond it is the elite.'],
    ['#bowl-average-title', 'c:bowlavg', 'Bars are actual bowling averages; markers are what an average bowler would have conceded with the same balls. Here lower is better, so a bar well short of its marker means the bowler beat their conditions: 5 runs or more under it is the elite.'],
    ['#geo-player-title', 'c:geo', 'The player\'s Bat+ or Bowl+ split by where they played: at home, away, and in each host territory. 100 is an average player in those same conditions, so a big drop away from home is a real travel weakness rather than tough pitches. Splits with few balls swing a lot.'],
    ['#grp-impact .tc-group-title', 'c:imp', 'Every Test the selected player played under the filters as one bar: runs above expected for batting, wickets above expected for bowling. Above the line they beat what an average player would have done that match. Then their five greatest and five toughest Tests.', 'Match-by-match impact'],
    ['#test-distribution h3', 'c:dist', 'One dot per qualifying player, spread along the Bat+ or Bowl+ scale; the shaded trace shows where most players sit and the tick marks the median. The vertical line is 100, an average player on the same balls. Players past 140 are the very top.'],
    ['#scatter-card h3', 'c:surv', 'Each dot is a batter: across is Survival+ (how hard they are to get out), up is Scoring+ (how fast they score), both 100 for an average batter. Right is a stayer, up is a dasher, top-right is both. The curves join equal Bat+; above 140 is the elite.'],
    ['#bowl-scatter-card h3', 'c:wkts', 'Each dot is a bowler: across is Wkts+ (how often they take wickets), up is Econ+ (how well they keep runs down), both 100 for an average bowler. Right is a strike bowler, up is a miser, top-right is both. The curves join equal Bowl+; above 140 is the elite.'],
    ['#pace-spin-card h3', 'c:ps', 'Each dot is a batter\'s Bat+ against pace (across) and against spin (up), where 100 is an average batter facing the same balls. Above the diagonal, they are better against spin than pace. 120 or more on both marks a batter for every surface.'],
    ['#test-conditions h3', 'c:cond', 'Match factor in the hardest third of Tests (up) against the easiest third (across), where 1.00 is level with peers in the same Tests. Above the diagonal, a player rises when scoring is hardest. 1.30 or more in the hard Tests is exceptional.'],
    ['#allrounders-title', 'c:ar', 'Each bubble is a player who meets both workload minimums: Bat+ across, Bowl+ up, 100 for average on both. Top-right is a true all-rounder; a player at 110 on both would walk into most Test sides. Bubble size is total balls faced plus bowled.'],
    ['#best-performances-title', 'c:best', 'The biggest single series or single Tests under the filters. Batters are ranked by runs above expected (scaled to a normal 31-par pitch) and bowlers by wickets above expected. The best series reach +400 runs or +12 wickets above expected; a single Test worth +250 runs or +7 wickets is an all-time great.'],
    ['#ground-stories-title', 'c:gs', 'Pick a ground to see its story: whether it plays flat or tough against the rest of Test cricket, how much the pitch wears from the first innings to the fourth, whether pace or spin gets more out of it, and who has ruled it. It uses every covered Test at the ground, so the match filters don\'t apply.'],
    ['#ground-stories .gs-h4', 'c:gschart', 'The ground\'s runs per wicket through the years as a rolling line, with each single season as a dot (bigger dot = more Tests) and the Test average for the same years behind it. Switch to "Vs Test average" to see the gap directly: above 0 means the ground was flatter than Test cricket that year.'],
    ['#geo-macro-title', 'c:host', 'Which host countries were hardest to score in, under the filters. Lower runs per wicket means tougher conditions; around 31 is a normal Test pitch. The views rank hosts, show the best players in each, and track five-year trends.'],
    ['#phase-card h3', 'c:phase', 'How many runs a top-seven batter averages in each phase of an innings, by how old the ball is. The new ball is the hardest time to bat and runs flow most once it softens; around 31 is an average Test innings overall. This is the baseline the expected figures use.']
  ]);

  // ---------- tier 2: column headers ----------
  const S = (key, text) => E.set(key, text);
  S('t:matchavgb', 'What everyone else in the top seven averaged in the same Tests this batter played. A low number means they played in tough, low-scoring Tests; around 31–40 is typical. Their own average divided by this is the Match factor.');
  S('t:runsvs', 'Runs above what an average batter would have scored for the same number of dismissals on the same balls. 0 is average; +1,000 is a fine career and +2,500 or more is great.');
  S('t:pitches', 'How hard the pitches and conditions were, before counting the bowlers. 100 is an average Test pitch; above 100 means tougher conditions than usual, below means easier. Most careers sit between 95 and 105.');
  S('t:attacks', 'How tough the bowling attacks this batter faced were. 100 is an average Test attack; above 100 means tougher bowlers than usual. Most careers sit between 95 and 105.');
  E.terms('#xbat-table thead th', {'Match avg': 't:matchavgb', 'Runs vs avg': 't:runsvs', 'Pitches': 't:pitches', 'Attacks': 't:attacks'});
  S('t:xwkts', 'The wickets an average Test bowler would have taken bowling the same balls to the same batters in the same conditions. Compare it with Wkts: taking more than expected is the goal.');
  S('t:wktsvs', 'Wickets taken minus expected wickets. 0 is average; +20 is a very good career and +60 or more is great.');
  S('t:matchavgw', 'What every other bowler averaged in the same Tests this bowler played. A high number means they bowled on flat, high-scoring pitches; around 28–36 is typical. Divided by their own average, it gives the Match factor.');
  S('t:top7', 'The share of this bowler\'s wickets that were top-seven batters rather than the tail. Around 70% is typical for a leading bowler; 80% or more means they rarely padded their figures against tailenders.');
  E.terms('#xbowl-table thead th', {'xWkts': 't:xwkts', 'Wkts vs exp': 't:wktsvs', 'Match avg': 't:matchavgw', 'Top-7 wkts %': 't:top7'});
  // All-Time Tests (box score)
  const HT = '[data-ht-role="bowl"]', HTA = '[data-ht-role="all"]';
  S('t:htmf', () => (bowlRole(HT)
    ? 'Everyone else\'s bowling average in the same Tests divided by this bowler\'s, so higher means cheaper wickets than the field. 1.00 is level; 1.30 or more marks the all-time greats.'
    : 'Batting average divided by everyone else\'s in the same Tests, so a low-scoring era doesn\'t hold anyone back. 1.00 is level with the field; the 50 best careers sit around 1.45–1.90, and Bradman is 3.38.'));
  S('t:htpni', () => (bowlRole(HT)
    ? 'Pitch-Normalized Impact ("neutral-pitch runs") for a bowler: runs saved against each Test\'s own par, on a neutral 31-par pitch, so wickets on a road count fully. 0 is average; +2,000 or more is an all-time great career.'
    : bowlRole(HTA)
      ? 'Batting PNI plus bowling PNI: total runs above each Test\'s own par, with bat and ball, on a neutral 31-par pitch. 0 is average; +3,000 or more is an all-time great all-round career.'
      : 'Pitch-Normalized Impact ("neutral-pitch runs"): runs above each Test\'s own par, on a neutral 31-par pitch, so runs on a minefield count for more than runs on a road. 0 is average; +2,500 makes the all-time top 50 and the best pass +5,000.'));
  S('t:htpnit', 'Career PNI divided by Tests played, so long and short careers compare fairly. 0 is average; +25 a Test is all-time-great territory, and Bradman sits above +100.');
  S('t:htbat', 'Runs above each Test\'s own par with the bat, on a neutral 31-par pitch. 0 is average; +1,000 is a serious batting contribution for an all-rounder.');
  S('t:htbowl', 'Runs saved against each Test\'s own par with the ball, on a neutral 31-par pitch. 0 is average; +1,000 is a serious bowling contribution for an all-rounder.');
  E.terms('#ht-table thead th', {'MF Avg': 't:htmf', 'Career PNI': 't:htpni', 'Total PNI': 't:htpni', 'PNI / Test': 't:htpnit', 'Bat PNI': 't:htbat', 'Bowl PNI': 't:htbowl'});

  // ---------- tier 2: toggles and filters ----------
  S('f:top8', 'Counts only Tests between the eight classic Test nations: Australia, England, India, New Zealand, Pakistan, South Africa, Sri Lanka and West Indies. It stops big scores against newer Test sides from crowding the leaderboard; untick it to count every Test.');
  E.terms('#ht-controls label.ht-top8', {'Classic Top-8 Test nations': 'f:top8'});
  S('f:full2001', 'Hides players whose Test careers began before 2001, when the ball-by-ball record starts. Their ratings would cover only the end of their career; for example, a batter who debuted in 1995 would be judged on their later years alone.');
  E.terms('label:has(> input[data-full2001])', {'Full 2001+ careers only': 'f:full2001'});
  S('f:avgview', '"Average" shows each player\'s actual average next to the average an average player would have had on the same balls. "Model index" turns that into Bat+ or Bowl+, where 100 is expected and 120 means 20% better.');
  E.terms('.average-modes label', (l, n) => (n.querySelector('select[name="view"]') ? 'f:avgview' : null));
  S('f:peakview', '"Calendar year" plots each year as it happened; "Career year" lines careers up from debut so you can compare who peaked early; "Rolling peak" pools three years at a time to smooth out one-off seasons.');
  E.terms('#career-controls label', (l, n) => (n.querySelector('select[name="view"]') ? 'f:peakview' : null));
  S('f:difficulty', 'Splits Tests into thirds by how hard the model rates scoring conditions, before any filters. "Hardest third" shows how a player travels when batting is toughest, the real test of class; "Easiest third" shows the flat-track record.');
  E.terms('#travel-splits label', (l, n) => (n.querySelector('#geo-difficulty') ? 'f:difficulty' : null));
  S('f:gsmetric', '"Runs per wicket" shows the ground\'s own scoring; "Vs Test average" shows the gap to Test cricket in the same years, so you can see whether the ground changed or the whole game did. Above 0 means the ground played flatter than Test cricket.');
  E.terms('#ground-stories .tc-seg[aria-label="Chart measure"]', () => 'f:gsmetric');

  // ---------- tier 2: stat tiles ----------
  S('s:vstest', 'Runs per wicket at this ground against the Test average in the same years. 0% is typical; +15% or more is a batting paradise and −15% or less is a bowler\'s ground.');
  S('s:wear', 'How much harder batting gets from innings 1–2 to innings 3–4, in runs per wicket. Around −15% is a normal wearing Test pitch; −30% or worse means the fourth innings is a lottery.');
  S('s:gps', 'Whether pace or spin gains more here than at the average Test ground. "Even" means the difference is within match-to-match noise.');
  S('s:gera', 'The stretch of years when this ground scored most (or least) runs per wicket against the Test average of the time. Compare it with "Tests then" in the note to see how unusual it was.');
  E.terms('#ground-stories .gs-stat-label', {'Vs Test average': 's:vstest', 'Pitch wear': 's:wear', 'Pace or spin': 's:gps', 'Flattest era': 's:gera', 'Hardest era': 's:gera', 'Highest-scoring era': 's:gera'});
  S('s:top7b', 'The share of the player\'s balls faced while batting in the top seven. Around 100% is a specialist batter; a lower share means many runs came lower down the order.');
  S('s:top7w', 'The share of this bowler\'s wickets that were top-seven batters rather than the tail. Around 70% is typical for a leading bowler; 80% or more means they rarely padded their figures against tailenders.');
  E.terms('.tc .viz-percentiles dt', {'Balls faced in top seven': 's:top7b', 'Wickets of top-seven batters': 's:top7w'});
})();
