// Plain-English explainers for the white-ball page, opened through the shared popover (assets/explain.js).
// Cards get a "?" circle after their title; column headers, stat tiles and toggles get the quieter dotted cue.
// Benchmarks are read off the default tables (December 2026 data): "top 10%" and "elite" are the 90th and ~97th
// percentile of the qualifying players in each format. The maths stays on the For Nerds page.
(function () {
  const E = window.Explain;
  if (!E) return;
  // A text that depends on the format picked: {IPL, T20I, ODI}, each a string or a list of paragraphs.
  const by = (o) => () => o[WB.fmt] || o.IPL;
  const T20 = () => WB.fmt !== 'ODI';
  const fmtName = () => ({IPL: 'IPL', T20I: 'T20I', ODI: 'ODI'}[WB.fmt] || 'IPL');

  // ---------- tier 1: cards and charts ----------
  E.cards([
    ['#wb-tt-title', 'c:tt', () => `One row per player, best first. The solid dot is runs added per 100 balls once the ground, season, opposition and match situation are evened out; the hollow ring is the raw figure, and the shaded bar is how sure we can be. Right of the 0 line beats an average ${fmtName()} player: ${WB.fmt === 'T20I' ? '+25' : WB.fmt === 'ODI' ? '+12' : '+15'} is top-10% and the very best reach about ${WB.fmt === 'T20I' ? '+40' : '+25'}.`],
    ['#bat-table-title', 'c:bat', by({
      IPL: 'Every qualifying batter under the filters, ranked by Runs Added: runs above what an average batter would have scored facing the same balls in the same match situations. 0 is average; a career of +320 is top-10% in the IPL and +550 is elite. Click any column to re-sort.',
      T20I: 'Every qualifying batter under the filters, ranked by Runs Added: runs above what an average batter would have scored facing the same balls in the same match situations. 0 is average; +290 is a top-10% T20I career and +450 is elite. Click any column to re-sort.',
      ODI: 'Every qualifying batter under the filters, ranked by Runs Added: runs above what an average batter would have scored facing the same balls in the same match situations. 0 is average; +800 is a top-10% ODI career and +1,300 is elite. Click any column to re-sort.'})],
    ['#bowl-table-title', 'c:bowl', by({
      IPL: 'Every qualifying bowler under the filters, ranked by runs saved: runs kept off compared with an average bowler sending down the same balls in the same situations. 0 is average; +230 is a top-10% IPL career and +550 is elite. Click any column to re-sort.',
      T20I: 'Every qualifying bowler under the filters, ranked by runs saved: runs kept off compared with an average bowler sending down the same balls in the same situations. 0 is average; +230 is a top-10% T20I career and +380 is elite. Click any column to re-sort.',
      ODI: 'Every qualifying bowler under the filters, ranked by runs saved: runs kept off compared with an average bowler sending down the same balls in the same situations. 0 is average; +530 is a top-10% ODI career and +970 is elite. Click any column to re-sort.'})],
    ['#at-greatest-title', 'c:atg', 'The 25 biggest single ODI innings or spells since 1971, from the scorecards. Each is scored as runs above that match\'s own par, put on a standard pitch, so a hundred in a low-scoring game counts for more than one on a road. Making this top 25 takes about +140 with the bat or +100 with the ball.'],
    ['#av-scatter-title', 'c:avsc', 'Each dot is one player-season. Across is the contract as a share of that season\'s purse; up is the Runs Added it bought. The Fair Price line is what that money usually buys, so dots above it are steals and dots below it are busts; a +100 season on a 4% contract is a big steal.'],
    ['#stints-title', 'c:stints', 'A player\'s IPL career split by the franchise they played for, with renamed franchises counted as one. Each row has the same Runs Added measure as the tables, so you can see where a player was at their best. The stints add up to the career line.'],
    ['#phase-title', 'c:phase', () => `Left: runs added per 100 balls in the powerplay, the middle overs and at the death, plotted around a dashed ring at 0 (outside the ring beats an average player in that phase). Right: how the three phases add up to the career total. +20 per 100 balls in a phase is top-10%; the death and powerplay swing much more than the ${T20() ? 'middle overs' : 'middle overs, where most ODI balls are bowled'}.`],
    ['#ps-strip-title', 'c:psstrip', 'Each dot is this batter\'s runs added per 100 balls against one kind of bowler; the grey tick is the average batter against that type under the same filters. A dot to the right of its tick means the batter handles that type better than most; +10 clear of the tick is a real strength. Faded rows have fewer than 60 balls, so treat them lightly.'],
    ['#career-story-title', 'c:cs', 'How one player\'s impact rose and fell over a rolling run of matches, with the line at 0 as an average player. The best sustained stretch is marked as the peak; a slump only shows if 10 or more matches in a row ran well below the player\'s own career level after a better spell. Many careers have no slump at all.'],
    ['#seasons-title', 'c:seasons', () => `One bar per calendar year (${T20() ? '120' : '300'}+ balls): runs added, or saved, per 100 balls against an average player. Above the line is better than average; a year of +15 or more is an outstanding season. Short seasons swing more, so look at the shape across several years.`],
    ['#si-profile-title', 'c:sip', 'One bar per match under the filters, oldest to newest: above the line the player helped their side, below it they cost runs or win chances. Then the five best and five toughest matches. The measure (Balanced, Thrillers or Runs Added) is shared with Greatest Matches; its own "?" explains each.'],
    ['#ps-card h3', 'c:psmap', 'Each dot is a batter: right means better against pace, up means better against spin, both in runs added per 100 balls where 0 is an average batter facing the same balls. Top-right players handle everything; above the dashed diagonal, a batter does better against spin than pace. +10 on both axes is a top-class all-surface player.'],
    ['#ps-rank-card h3', 'c:psrank', 'Batters ranked against one kind of bowling, picked in the menu. "Per 100 balls" is runs added against an average batter; "vs average" is how far that is above the typical batter against the same type. +10 vs average is a genuine specialist.'],
    ['#how-card h3', 'c:how', () => T20()
      ? 'Each dot is a player: across is the share of balls with no run (dot %), up is the share hit for four or six (boundary %). Batters want to be top-left: few dots, many boundaries. A typical T20 batter is near 36% dots and 17% boundaries; under 31% and over 22% is top-10% on each.'
      : 'Each dot is a player: across is the share of balls with no run (dot %), up is the share hit for four or six (boundary %). Batters want to be top-left: few dots, many boundaries. A typical ODI batter is near 53% dots and 9% boundaries; under 47% and over 12.5% is top-10% on each.'],
    ['#inn-card h3', 'c:inn', 'Runs added per 100 balls when the player\'s side batted first (setting) and when it batted second (chasing), for the players with the most balls under these filters. The gap between the two is what matters: 10 or more per 100 balls is a clear setter or chaser. Rows run from best-chasing to best-setting.'],
    ['#bat-scatter-card h3', 'c:mfbat', 'Each dot is a batter, measured against everyone else in the very same matches, so eras and grounds cancel out. Right means a higher average than the field, up means a faster strike rate; 1.00 is level on both. An average of 1.50 or a strike rate of 1.15 is top-10% among qualifying batters.'],
    ['#bowl-scatter-card h3', 'c:mfbowl', 'Each dot is a bowler, measured against everyone else in the same matches: right means cheaper (economy), up means wickets more cheaply (average). 1.00 is level with the field on both. An economy factor of 1.12 or an average factor of 1.30 is top-10% among qualifying bowlers.'],
    ['#matchups-title', 'c:matchups', 'Each ribbon joins two teams and is as wide as the number of matches they played each other under these filters. A team\'s slice of the ring is its total matches. Select a team to see only its opponents.'],
    ['#gs-title', 'c:gs', () => `Pick a ground to see its story: whether it plays flat or tough against the rest of the ${fmtName()} format, how chases fare there, whether pace or spin gets more out of it, and who has ruled it. It uses every match at the ground, so the match filters don't apply. A ground effect of +3 runs per 100 balls, among the flattest anywhere, is worth about ${T20() ? '4 extra runs a 20-over innings' : '9 extra runs a 50-over innings'}.`],
    ['#gs-card .gs-h4', 'c:gschart', () => `The ground's runs an over through the years as a 3-year rolling line, with each single season as a dot (bigger dot = more matches) and the format average for the same years behind it. Switch to "Vs format average" to see the gap directly: above 0 means the ground scored more than ${fmtName()} cricket did that year.`],
    ['#exp-card h3', 'c:exp', () => `How many more runs an average side scores from any point, by overs left (rows) and wickets down (columns). The gap between two neighbouring columns is what one wicket costs at that moment, which is why a wicket early ${T20() ? 'in a T20' : 'in an ODI'} hurts more than one late. Every Runs Added figure on the page is measured against this table.`],
    ['#level-card h3', 'c:level', 'The average first-innings run rate in each year of this format. It shows why raw strike rates from different years can\'t be compared directly: a strike rate that was elite ten years ago may be only par today. Every number on this page is measured against the scoring in the same match instead.']
  ]);

  // ---------- tier 2: column headers ----------
  const S = (key, text) => E.set(key, text);
  // batting and bowling tables
  S('t:bdot', by({IPL: 'Share of balls faced with nothing off the bat. Lower is better for a batter: a typical IPL batter is around 36%, and under 31% is top-10%.', T20I: 'Share of balls faced with nothing off the bat. Lower is better for a batter: a typical T20I batter is around 37%, and under 32% is top-10%.', ODI: 'Share of balls faced with nothing off the bat. Lower is better for a batter: a typical ODI batter is around 53%, and under 47% is top-10%.'}));
  S('t:bbdry', by({IPL: 'Share of balls faced hit for four or six. A typical IPL batter hits about 18%; 22% or more is top-10%.', T20I: 'Share of balls faced hit for four or six. A typical T20I batter hits about 17%; 21% or more is top-10%.', ODI: 'Share of balls faced hit for four or six. A typical ODI batter hits about 9%; 12.5% or more is top-10%.'}));
  S('t:wdot', by({IPL: 'Share of legal balls with no runs scored off the bowler. Higher is better: a typical IPL bowler is around 37%, and 44% or more is top-10%.', T20I: 'Share of legal balls with no runs scored off the bowler. Higher is better: a typical T20I bowler is around 39%, and 45% or more is top-10%.', ODI: 'Share of legal balls with no runs scored off the bowler. Higher is better: a typical ODI bowler is around 54%, and 61% or more is top-10%.'}));
  S('t:wbdry', by({IPL: 'Share of legal balls hit for four or six. Lower is better: a typical IPL bowler concedes about 18%, and under 13% is top-10%.', T20I: 'Share of legal balls hit for four or six. Lower is better: a typical T20I bowler concedes about 16%, and under 11.5% is top-10%.', ODI: 'Share of legal balls hit for four or six. Lower is better: a typical ODI bowler concedes about 9%, and under 6% is top-10%.'}));
  S('t:ra', by({IPL: 'Runs above what an average batter would have scored facing exactly the same balls in the same match situations, added up over the career. 0 is average; +320 is top-10% in the IPL and +550 is elite.', T20I: 'Runs above what an average batter would have scored facing exactly the same balls in the same match situations, added up over the career. 0 is average; +290 is top-10% in T20Is and +450 is elite.', ODI: 'Runs above what an average batter would have scored facing exactly the same balls in the same match situations, added up over the career. 0 is average; +800 is top-10% in ODIs and +1,300 is elite.'}));
  S('t:rs', by({IPL: 'Runs kept off compared with an average bowler bowling the same balls in the same situations, wickets included at what they cost the batting side. 0 is average; +230 is top-10% in the IPL and +550 is elite.', T20I: 'Runs kept off compared with an average bowler bowling the same balls in the same situations, wickets included at what they cost the batting side. 0 is average; +230 is top-10% in T20Is and +380 is elite.', ODI: 'Runs kept off compared with an average bowler bowling the same balls in the same situations, wickets included at what they cost the batting side. 0 is average; +530 is top-10% in ODIs and +970 is elite.'}));
  S('t:ra100', by({IPL: 'Runs Added for every 100 balls faced, so short and long careers compare fairly. 0 is average; +15 is top-10% in the IPL and +25 is elite.', T20I: 'Runs Added for every 100 balls faced, so short and long careers compare fairly. 0 is average; +20 is top-10% in T20Is and +30 is elite.', ODI: 'Runs Added for every 100 balls faced, so short and long careers compare fairly. 0 is average; +15 is top-10% in ODIs and +20 is elite.'}));
  S('t:rs100', by({IPL: 'Runs saved for every 100 balls bowled, so short and long careers compare fairly. 0 is average; +13 is top-10% in the IPL and +20 is elite.', T20I: 'Runs saved for every 100 balls bowled, so short and long careers compare fairly. 0 is average; +20 is top-10% in T20Is and +28 is elite.', ODI: 'Runs saved for every 100 balls bowled, so short and long careers compare fairly. 0 is average; +15 is top-10% in ODIs and +19 is elite.'}));
  S('t:pp', () => `Runs added (bowlers: saved) per 100 balls in the powerplay, the first ${T20() ? 'six' : 'ten'} overs with the field up. 0 is average for that phase; +20 is top-10% and +30 is elite.`);
  S('t:mid', () => `Runs added (bowlers: saved) per 100 balls in the middle overs, ${T20() ? 'overs 7 to 15' : 'overs 11 to 40'}. 0 is average for that phase; the middle swings least, so +15 is already top-10%.`);
  S('t:death', () => `Runs added (bowlers: saved) per 100 balls at the death, ${T20() ? 'the last five overs' : 'the last ten overs'}. 0 is average for that phase; +25 is top-10% and +40 is elite, because the death rewards hitting (and punishes bad bowling) most.`);
  S('t:mfsr', 'Strike rate divided by everyone else\'s in the same matches, so flat eras and tough grounds cancel out. 1.00 is level with the field; 1.15 is top-10% and 1.30 is exceptional.');
  S('t:mfavgb', 'Batting average divided by everyone else\'s in the same matches. 1.00 is level with the field; most qualifying batters sit around 1.15, and 1.50 or more is top-10%.');
  S('t:mfecon', 'Everyone else\'s economy in the same matches divided by this bowler\'s, so higher means cheaper. 1.00 is level with the field; 1.12 is top-10% and 1.20 is exceptional.');
  S('t:mfavgw', 'Everyone else\'s bowling average in the same matches divided by this bowler\'s, so higher means cheaper wickets. 1.00 is level with the field; 1.30 is top-10% and 1.45 is exceptional.');
  const BAT = {'Dot %': 't:bdot', 'Bdry %': 't:bbdry', 'Runs Added': 't:ra', 'Per 100 balls': 't:ra100', 'Powerplay': 't:pp', 'Middle': 't:mid', 'Death': 't:death', 'Match factor SR': 't:mfsr', 'Match factor avg': 't:mfavgb'};
  const BOWL = {'Dot %': 't:wdot', 'Bdry %': 't:wbdry', 'Runs saved': 't:rs', 'Per 100 balls': 't:rs100', 'Powerplay': 't:pp', 'Middle': 't:mid', 'Death': 't:death', 'Match factor econ': 't:mfecon', 'Match factor avg': 't:mfavgw'};
  E.terms('#bat-table thead th', BAT);
  E.terms('#bowl-table thead th', BOWL);
  // pace and spin ranking
  S('t:psra100', 'Runs added per 100 balls against the chosen kind of bowling, where 0 is an average batter facing the same balls in the same situations. +15 against one type is a strong record.');
  S('t:psgap', 'This batter\'s runs per 100 balls minus the average batter\'s against the same type of bowling. Positive means they play that type better than most; +10 is a genuine specialist.');
  E.terms('#ps-table thead th', {'Dot %': 't:bdot', 'Bdry %': 't:bbdry', 'Per 100 balls': 't:psra100', 'vs average': 't:psgap'});
  // All-Time ODIs (box score)
  S('t:atmfavg', () => document.querySelector('[data-at-role="bowl"][aria-pressed="true"]')
    ? 'Everyone else\'s bowling average in the same ODIs divided by this bowler\'s, so higher means cheaper wickets than the field. 1.00 is level; among the 50 best careers 1.40 is typical and 1.60 is exceptional.'
    : 'Batting average divided by everyone else\'s in the same ODIs, so a low-scoring era doesn\'t hold anyone back. 1.00 is level with the field; among the 50 best careers 1.50 is typical and 1.90 is exceptional.');
  S('t:atmfsr', 'Strike rate divided by everyone else\'s in the same ODIs. 1.00 is level with the field; 1.20 or more marks a genuinely fast scorer for their era.');
  S('t:atmfecon', 'Everyone else\'s economy in the same ODIs divided by this bowler\'s, so higher means cheaper. 1.00 is level with the field; 1.20 or more is exceptional for any era.');
  S('t:atpni', () => document.querySelector('[data-at-role="bowl"][aria-pressed="true"]')
    ? 'Pitch-Normalized Impact ("neutral-pitch runs") for a bowler: runs saved against each match\'s own par, scaled to a standard pitch so a spell in a low-scoring game counts fully. 0 is average; +700 makes the all-time top 50 and the best pass +2,800.'
    : 'Pitch-Normalized Impact ("neutral-pitch runs"): runs above each match\'s own par for the same balls and outs, scaled to a standard pitch so runs on a tough day count for more. 0 is average; +1,200 makes the all-time top 50 and the best pass +4,000.');
  S('t:atpnii', 'Career PNI divided by innings, so long and short careers compare fairly. 0 is average; +5 an innings is all-time-great territory and the very best reach +10 or more.');
  E.terms('#at-table thead th', {'MF Avg': 't:atmfavg', 'MF SR': 't:atmfsr', 'MF Econ': 't:atmfecon', 'Career PNI': 't:atpni', 'PNI / inns': 't:atpnii'});
  S('t:atscope', 'Which ODIs count. "Both sides full members" keeps only matches between today\'s twelve full members, so runs and wickets against minnows don\'t pad a career; "All ODIs" counts every match.');
  E.terms('#at-controls label', (l, n) => (n.querySelector('select[name="scope"]') ? 't:atscope' : null));

  // Auction Value
  S('t:avpct', 'The contract as a share of that season\'s official team purse, so dollar-era and rupee-era prices compare. A marquee buy takes 12–18% of a purse; 4% or less is a budget buy.');
  S('t:avpurses', 'Each season\'s share of the purse added up across the career, in whole purses. 1.0 is one full team budget; the most expensive careers have cost about 1.5 purses.');
  S('t:avspent', 'The franchise\'s players\' shares of the purse added up across its seasons, in whole purses (1.0 = one season\'s full purse). The longest-running franchises have spent 15–18 purses on priced players since 2008.');
  S('t:avra', 'Batting runs added plus bowling runs saved, against an average player in the same situations. 0 is average; +100 in one IPL season is excellent and +200 is a season for the ages.');
  S('t:avfair', 'The Runs Added the contract should buy at the going market rate. A 10% contract should buy about +9 Runs Added in a season, while a minimum-price player is expected to be a little below average.');
  S('t:avsurplus', 'Runs Added minus Fair Price: what the franchise got beyond what it paid for. 0 is fair value; the best single seasons are +150 to +320, and a career above +350 is one of the great bargains.');
  S('t:avper', () => (document.querySelector('[data-av-view="team"][aria-pressed="true"]')
    ? 'Surplus Value per season the franchise has played. 0 is break-even; +50 a season is Moneyball territory, and well below 0 means the money has bought below-average cricket.'
    : 'Surplus Value per priced season, so long and short careers compare fairly. 0 is fair value; +30 a season is excellent and +60 is exceptional.'));
  S('t:avrapurse', 'Runs Added for each full purse spent. A middle-of-the-pack franchise gets about +25; +90 or more is Moneyball, and below 0 means its spending bought below-average cricket.');
  E.terms('#av-table thead th', {'% of purse': 't:avpct', 'Purses used': 't:avpurses', 'Purses spent': 't:avspent', 'Runs Added': 't:avra', 'Fair Price': 't:avfair', 'Surplus Value': 't:avsurplus', 'Per season': 't:avper', 'Runs Added per purse': 't:avrapurse'});
  S('t:avbudget', 'Shows only contracts of 4% of the purse or less: the bargain bin. A budget buy who adds +100 in a season is one of the steals of the auction.');
  E.terms('#av-budget', {'Budget Buys (≤ 4% purse)': 't:avbudget'});
  S('t:avview', 'Single Seasons ranks each player-season on its own. Careers adds up players with 3 or more priced seasons. Franchises (Moneyball) adds up each team\'s spending to show who bought the most Runs Added per purse.');
  E.terms('#av-board .av-seg', () => 't:avview');

  // ---------- tier 2: stat tiles ----------
  S('s:ra', 'Runs above what an average batter would have scored on the same balls in the same situations, over everything under the filters. 0 is average; the rank below shows where that sits among qualifying batters.');
  S('s:rs', 'Runs kept off compared with an average bowler bowling the same balls in the same situations. 0 is average; the rank below shows where that sits among qualifying bowlers.');
  S('s:per100', () => {
    const bowl = document.querySelector('#hub-role')?.value === 'bowl';
    const top = {IPL: bowl ? 13 : 15, T20I: 20, ODI: 15}[WB.fmt], elite = {IPL: bowl ? 20 : 25, T20I: bowl ? 28 : 30, ODI: bowl ? 19 : 20}[WB.fmt];
    return `The same measure per 100 balls ${bowl ? 'bowled' : 'faced'}, so short and long careers compare fairly. 0 is average; +${top} is top-10% in this format and +${elite} is elite.`;
  });
  S('s:mf', 'Against everyone else in the same matches: strike rate (bowlers: economy) relative to the field, with the average version in the note. ×1.00 is level with the field; ×1.15 is top-10%.');
  E.terms('#player-hub .si-stat-label', {'Runs Added': 's:ra', 'Runs saved': 's:rs', 'Per 100 balls': 's:per100', 'Match factor': 's:mf'});
  S('s:pos', 'The share of matches in which the player\'s impact was above zero on the chosen measure. Around half is typical; 60% or more is a remarkably consistent player.');
  S('s:mw', 'The share of matches big enough to swing a game on their own (the threshold is in the note below the number). 10% is a strong record; 20% or more belongs to the true match-winners.');
  E.terms('#si-profile .si-stat-label', {'Positive Impact %': 's:pos', 'Match-Winner %': 's:mw'});
  S('s:gfx', () => `How many more (or fewer) runs per 100 balls this ground gives than an average ${fmtName()} ground, from the ratings model. 0 is an average ground; +3 or more is among the flattest, worth about ${T20() ? '4 runs a 20-over innings' : '9 runs a 50-over innings'}, and −3 or less among the toughest.`);
  S('s:gvs', 'Runs an over at this ground minus the format average in the same years. 0 is typical; +0.5 an over or more is a flat ground, −0.5 or less a tough one.');
  S('s:gchase', 'The share of decided matches here won by the side batting second; the format-wide figure is in the note (about 55% in the IPL). Five points or more above it makes a real chasing ground, five below a ground to bat first.');
  S('s:gps', 'Whether pace or spin gains more here than it does at the average ground, in runs per 100 balls. "Even" means the difference is within match-to-match noise.');
  E.terms('#gs-card .si-stat-label', {'Ground effect': 's:gfx', 'Scoring vs average': 's:gvs', 'Chasing wins': 's:gchase', 'Pace or spin': 's:gps'});
  S('s:gsmetric', () => `"Runs an over" shows the ground's own scoring; "Vs format average" shows the gap to ${fmtName()} cricket in the same years, so you can see whether the ground changed or the whole format did. Above 0 means the ground played flatter than the format.`);
  E.terms('#gs-card .gs-chart-head .tc-seg', () => 's:gsmetric');
})();
