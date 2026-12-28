// Ask Cricket, the reading: turns a typed question into parts. It never guesses quietly: what it took for granted is in `said`, what it couldn't use in `left`, and a
// question with a word it couldn't use isn't answered, only offered back without it.
(function (root) {
  'use strict';
  const WORDS = {one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, eleven: 11, fifteen: 15, twenty: 20, thirty: 30, forty: 40, fifty: 50, hundred: 100, first: 1, second: 2, third: 3, fourth: 4, fifth: 5, sixth: 6, seventh: 7, eighth: 8, ninth: 9, tenth: 10, elevens: 11};
  const num = (w) => (w in WORDS ? WORDS[w] : parseInt(w, 10)), NUM = '(\\d[\\d,]*|one|two|three|four|five|six|seven|eight|nine|ten|eleven|fifteen|twenty|thirty|forty|fifty|a hundred)';
  const ORD = '(1st|2nd|3rd|4th|5th|6th|7th|8th|9th|10th|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth)';

  /** Lower case, no accents or possessives, one space between words. */
  function plain(s) {
    return ' ' + String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[’‘`]/g, "'").replace(/\b(lord|women|woman|queen|king|men|st george)'s\b/g, '$1s').replace(/\b(who|what|how|where|it|there)'s\b/g, '$1 is')
      .replace(/(\w)'s\b/g, '$1').replace(/s'(?=\s|$)/g, 's').replace(/'/g, '').replace(/(\d),(\d{3})/g, '$1$2').replace(/(\d)\s*\+(?=\s|$)/g, '$1 or more').replace(/&/g, ' and ').replace(/\b(no|vs|v)\.\s*/g, '$1 ').replace(/[-–—/]/g, ' ').replace(/[^a-z0-9 ]/g, ' ; ').replace(/\s+/g, ' ').trim() + ' ';
  }

  // what can't be answered, and what is missing
  const CANT = [
    ['women', /\b(womens?|woman|female|ladies|wpl|wbbl)\b/, 'Only men’s cricket is here.'],
    ['fielding', /\b(catch(es)?|stumpings|fielders?|fielding|wicket ?keepers?|keepers?|run outs effected|dropped|misfields?)\b/, 'Catches, stumpings and other fielding aren’t in these tables.'],
    ['captain', /\b(captains?|captaincy|captained|skippers?|as a leader)\b/, 'Our files don’t say who was captain.'],
    ['toss', /\b(toss(es)?|coin)\b/, 'Tosses aren’t in these tables.'],
    ['hand', /\b((left|right) hand(ed|ers?)?|(left|right)ies|southpaws?)( (batters?|batsmen|batsman|openers?))?\b/, 'Which hand a man bats with isn’t in these tables. The kind of bowling he faced is.'],
    ['daynight', /\b(day ?night|pink balls?|floodlit|under lights|night tests?|day games?|night games?)\b/, 'Our files don’t say which matches were played at night or with a pink ball.'],
    ['age', /\b(youngest|oldest|aged?|years old|teenagers?|debutants?|on debut)\b/, 'Ages and first matches aren’t in these tables.'],
    ['pitch', /\b(pitch(es)?|green ?tops?|turners?|dustbowls?|rain|weather|swing(ing)?|dew|humid|altitude)\b/, 'Pitches and weather aren’t in our files.'],
    ['speed', /\b(speed|speeds|kph|kmh|mph|fastest (ball|delivery|bowler)|quickest (ball|delivery))\b/, 'Our files don’t hold how fast a ball was bowled.'],
    ['money', /\b(expensive (ipl )?(player|signing|buy)|salary|salaries|price|prices|auction|paid|crores?|millions?|sold)\b/, 'What men were paid isn’t in these tables.'],
    ['award', /\b((man|player) of the (match|series|tournament)|awards?|rankings?|ranked|orange cap|purple cap)\b/, 'Awards and rankings aren’t in our files.'],
    ['umpire', /\b(umpires?|drs|referee|reviews?|decisions?)\b/, 'Umpires and reviews aren’t in these tables.'],
    ['comp', /\b(first class|list a|county championship|ranji|sheffield shield|shield|vijay hazare|the hundred|super smash|under ?19s?|u19|t10|club cricket|minor counties)\b/, 'We hold internationals and eleven T20 leagues, and nothing else.'],
    ['future', /^ (will|can|could|should|is going to)\b|\b(will|going to|next (year|season|world cup)|predict(ion)?|odds|favourites? (for|to)|be the)\b/, 'This counts what has happened. For what comes next, see Career Forecasts and The Ledger.'],
    ['words', /\b(without( counting)?|except( for)?|excluding|other than|not counting|apart from|ignoring|not including|besides)\b/, 'It can’t leave things out of a count.'],
  ];

  const FORMATS = [
    [/\b(the )?ashes( series| tests?)?\b/, {event: 'Ashes', fmt: 'TEST'}],
    [/\b(t20 world cups?|twenty20 world cups?|t20 wcs?|world t20s?|world twenty20|t20i world cups?)\b/, {event: 'T20_World_Cup', fmt: 'T20I'}],
    [/\b(world test championship|wtc)\b/, {event: 'World_Test_Championship', fmt: 'TEST'}],
    [/\b(champions trophy|champions trophies)\b/, {event: 'Champions_Trophy', fmt: 'ODI'}],
    [/\basia cups?\b/, {event: 'Asia_Cup'}],
    [/\b((odi|cricket|50 over|one day) )?world cups?\b/, {event: 'World_Cup', fmt: 'ODI'}],
    [/\b(ipl|indian premier league)\b/, {fmt: 'IPL'}], [/\b(bbl|big bash( league)?)\b/, {fmt: 'BBL'}], [/\b(psl|pakistan super league)\b/, {fmt: 'PSL'}], [/\b(cpl|caribbean premier league)\b/, {fmt: 'CPL'}],
    [/\b(sa20|sa t20|south african? t20 league)\b/, {fmt: 'SAT'}], [/\b((vitality |natwest |t20 )?blast)\b/, {fmt: 'NTB'}], [/\b(ilt20|international league t20)\b/, {fmt: 'ILT'}], [/\b(mlc|major league cricket)\b/, {fmt: 'MLC'}],
    [/\b(bpl|bangladesh premier league)\b/, {fmt: 'BPL'}], [/\b(lpl|lanka premier league)\b/, {fmt: 'LPL'}], [/\b(smat|syed mushtaq ali( trophy)?|mushtaq ali( trophy)?)\b/, {fmt: 'SMA'}],
    [/\b(t20is?|t20 internationals?|twenty20 internationals?|international t20s?)\b/, {fmt: 'T20I'}],
    [/\b(odis?|one day internationals?|one dayers?|one day cricket|one days?|50 over (cricket|games?|matches))\b/, {fmt: 'ODI'}],
    [/\b(t20s?|twenty20s?|20 20|t20 cricket)\b/, {fmt: 'T20'}],
    [/\btests?( cricket| match(es)?)?\b/, {fmt: 'TEST'}],
    [/\b(all formats|internationals?|international cricket)\b/, {}],
  ];

  const KINDS = [
    [/\b(left arm (fast|quick|quicks|pace|pacers?|seam|seamers?|medium|swing)( bowl(ing|ers?))?|left arm(er)? quicks|left armers)\b/, 'left-arm_pace'],
    [/\b(right arm (fast|quick|quicks|pace|pacers?|seam|seamers?|medium)( bowl(ing|ers?))?)\b/, 'right-arm_pace'],
    [/\b((slow )?left arm (orthodox|spin(ners?)?|orthodox spin(ners?)?|spin bowl(ing|ers?)|wrist spin(ners?)?|finger spin(ners?)?|chinamen)|slow left arm(ers)?)\b/, 'left-arm_spin'],
    [/\b(leg ?(spin(ners?)?|breaks?|spin bowl(ing|ers?))|leggies?|wrist spin(ners?)?)\b/, 'leg-spin'],
    [/\b(off ?(spin(ners?)?|breaks?|spin bowl(ing|ers?))|offies?)\b/, 'off-spin'],
    [/\b(spin(ners?)?( bowl(ing|ers?))?|slow bowl(ing|ers?)|spin(ning)?)\b/, 'spin'],
    [/\b(pace(rs?|men)?( bowl(ing|ers?))?|quicks?( bowl(ing|ers?))?|seam(ers?)?( bowl(ing|ers?))?|fast bowl(ing|ers?)|fast men)\b/, 'pace'],
  ];
  const HOWS = [[/\b(lbws?( dismissals?)?|leg before( wicket)?)\b/, 'lbw'], [/\b(run ?outs?)\b/, 'run_out'], [/\b(stumped)\b/, 'stumped'], [/\bhit wicket\b/, 'hit_wicket'], [/\bcaught\b/, 'caught']];

  const NATIONS = {englishman: 'England', englishmen: 'England', irishman: 'Ireland', irishmen: 'Ireland', india: 'India', indian: 'India', indians: 'India', australia: 'Australia', aussie: 'Australia', aussies: 'Australia', australian: 'Australia', australians: 'Australia', aus: 'Australia', england: 'England', english: 'England', pakistan: 'Pakistan', pakistani: 'Pakistan', pakistanis: 'Pakistan',
    'new zealand': 'New_Zealand', 'new zealander': 'New_Zealand', 'new zealanders': 'New_Zealand', kiwi: 'New_Zealand', kiwis: 'New_Zealand', nz: 'New_Zealand', 'south africa': 'South_Africa', 'south african': 'South_Africa', 'south africans': 'South_Africa', proteas: 'South_Africa', 'sri lanka': 'Sri_Lanka', 'sri lankan': 'Sri_Lanka', 'sri lankans': 'Sri_Lanka',
    'west indies': 'West_Indies', 'west indian': 'West_Indies', 'west indians': 'West_Indies', windies: 'West_Indies', bangladesh: 'Bangladesh', bangladeshi: 'Bangladesh', bangladeshis: 'Bangladesh', zimbabwe: 'Zimbabwe', zimbabwean: 'Zimbabwe', zimbabweans: 'Zimbabwe', afghanistan: 'Afghanistan', afghan: 'Afghanistan', afghans: 'Afghanistan', ireland: 'Ireland', irish: 'Ireland',
    netherlands: 'Netherlands', dutch: 'Netherlands', scotland: 'Scotland', scottish: 'Scotland', nepal: 'Nepal', namibia: 'Namibia', oman: 'Oman', kenya: 'Kenya', canada: 'Canada', usa: 'United_States_of_America', 'united states': 'United_States_of_America', uae: 'United_Arab_Emirates', 'united arab emirates': 'United_Arab_Emirates', 'hong kong': 'Hong_Kong', 'papua new guinea': 'Papua_New_Guinea', italy: 'Italy', uganda: 'Uganda', 'the caribbean': 'West_Indies', caribbean: 'West_Indies'};
  const LANDS = {United_Arab_Emirates: 'UAE', United_States_of_America: 'USA'};
  const CLUBS = {csk: ['IPL', 'Chennai Super Kings'], mi: ['IPL', 'Mumbai Indians'], rcb: ['IPL', 'Royal Challengers Bengaluru'], 'royal challengers bangalore': ['IPL', 'Royal Challengers Bengaluru'], 'royal challengers': ['IPL', 'Royal Challengers Bengaluru'], kkr: ['IPL', 'Kolkata Knight Riders'], srh: ['IPL', 'Sunrisers Hyderabad'], dc: ['IPL', 'Delhi Capitals'], 'delhi daredevils': ['IPL', 'Delhi Capitals'], pbks: ['IPL', 'Punjab Kings'], kxip: ['IPL', 'Punjab Kings'],
    'kings xi punjab': ['IPL', 'Punjab Kings'], 'kings xi': ['IPL', 'Punjab Kings'], gt: ['IPL', 'Gujarat Titans'], lsg: ['IPL', 'Lucknow Super Giants'], 'knight riders': ['IPL', 'Kolkata Knight Riders'], 'super kings': ['IPL', 'Chennai Super Kings'], sunrisers: ['IPL', 'Sunrisers Hyderabad'], daredevils: ['IPL', 'Delhi Capitals'], royals: ['IPL', 'Rajasthan Royals']};
  const GROUNDS = {mcg: 'mcg', melbourne: 'mcg', scg: 'scg', sydney: 'scg', lords: 'lords', 'the oval': 'oval', gabba: 'gabba', brisbane: 'gabba', waca: 'waca', eden: 'eden-gardens', kolkata: 'eden-gardens', wankhede: 'wankhede', mumbai: 'wankhede', chepauk: 'chepauk', chennai: 'chepauk', chinnaswamy: 'chinnaswamy', bangalore: 'chinnaswamy', bengaluru: 'chinnaswamy',
    kotla: 'delhi', 'feroz shah kotla': 'delhi', motera: 'motera', ahmedabad: 'motera', 'basin reserve': 'basin', newlands: 'newlands', 'cape town': 'newlands', wanderers: 'wanderers', 'the wanderers': 'wanderers', johannesburg: 'wanderers', centurion: 'centurion', galle: 'galle', 'adelaide oval': 'adelaide', adelaide: 'adelaide', perth: 'perth', optus: 'perth', mirpur: 'mirpur', dhaka: 'mirpur', sharjah: 'sharjah', dubai: 'dubai', 'abu dhabi': 'abu-dhabi', lahore: 'gaddafi', karachi: 'karachi', hobart: 'hobart',
    'headingley': 'headingley', leeds: 'headingley', birmingham: 'edgbaston', manchester: 'old-trafford', nottingham: 'trent-bridge', southampton: 'rose-bowl', cardiff: 'cardiff', kandy: 'pallekele', 'sabina park': 'sabina', durban: 'kingsmead', 'warner park': 'warner-park', ssc: 'ssc'};

  // plain English that carries nothing on its own
  const STOP = new Set(('history country countries different a an the of in at on for to by with and or is are was were be been has have had does do did who whom whose which what whats when where how that this those these his her him he they their it its as from than then ever all time any me show tell give list find get got getting please most many much more best top leading leader leaders highest biggest largest greatest good better ' +
    'player players man men bowler bowlers batter batters batsman batsmen bowling batting cricketer cricketers side sides team teams scorer scorers taker takers getter getters run runs wicket wickets match matches game games innings inns ball balls record records stats stat statistics numbers figures number no numero cricket career careers score scores scored scoring total totals hit hits took take taken made make makes makers won ' +
    'play played playing plays bowl bowls bowled bat bats batted face faces faced facing concede concedes conceded conceding cost against if so far including both each other another only just since else do doing done had used use try next say says tell know versus overall s t ; per each every over overs during when while against v vs versus compare compared between out times time often dismissed dismiss dismisses dismissing gets have there one ones us i we you can will just only also about go goes fare perform performed performance percentage percent rate ratio lowest worst fewest least slowest fastest quickest highest slow fast quick lot lots  top').split(' '));

  /** who, words: the files. Returns read(question). */
  function reader(who, words) {
    const plainName = (s) => plain(s).trim(), byLast = new Map(), byFull = new Map(), byWord = new Map(), put = (M, k, i) => { if (!M.has(k)) M.set(k, []); M.get(k).push(i); };
    who.forEach((r, i) => {
      for (const n of [r[0], r[1]]) {
        if (!n) continue;
        const p = plainName(n), w = p.split(' ');
        put(byFull, p, i); put(byLast, w[w.length - 1], i);
        if (w.length > 2) put(byLast, w.slice(1).join(' '), i);
        if (n === r[0] && w.length > 1 && w[0].length > 2) put(byWord, w[0], i);
      }
    });
    for (const M of [byLast, byFull, byWord]) for (const [k, l] of M) M.set(k, [...new Set(l)].sort((a, b) => who[b][5] - who[a][5]));
    const grounds = new Map(), clubs = new Map();
    for (const g of words.grounds) { const p = plainName(g[1]); if (!grounds.has(p)) grounds.set(p, g[0]); const s = p.replace(/ (cricket )?(international )?(stadium|ground|oval|park)$/, ''); if (s.split(' ').length > 1 && !grounds.has(s)) grounds.set(s, g[0]); }
    const town = new Map();
    for (const g of words.grounds) for (const t of new Set([g[2], ...g[2].split(', ')])) { const k = plainName(t); if (k && !NATIONS[k] && !grounds.has(k)) { grounds.set(k, g[0]); } if (k) town.set(k, (town.get(k) || 0) + 1); }
    const places = new Map(words.grounds.map((g) => [g[0], g]));
    for (const [k, id] of Object.entries(GROUNDS)) if (places.has(id)) grounds.set(k, id);
    for (const [f, list] of Object.entries(words.sides)) if (!['TEST', 'ODI', 'T20I'].includes(f)) for (const t of list) if (plainName(t).includes(' ') && !clubs.has(plainName(t))) clubs.set(plainName(t), [f, t]);
    for (const [k, v] of Object.entries(CLUBS)) clubs.set(k, v);
    const longest = (M) => [...M.keys()].sort((a, b) => b.length - a.length), clubKeys = longest(clubs), groundKeys = longest(grounds), nationKeys = Object.keys(NATIONS).sort((a, b) => b.length - a.length), now = +words.span.cards.ODI[1].slice(0, 4);

    /** How far apart two words are, letters swapped counting once. */
    function apart(a, b, most) {
      if (Math.abs(a.length - b.length) > most) return 9;
      const d = [...Array(a.length + 1)].map((_, i) => [i]);
      for (let j = 0; j <= b.length; j++) d[0][j] = j;
      for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) {
        d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
        if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) d[i][j] = Math.min(d[i][j], d[i - 2][j - 2] + 1);
      }
      return d[a.length][b.length];
    }

    return function read(question) {
      let s = plain(question);
      const q = {}, said = [], men = [], cant = [];
      const take = (re, put = ' ') => { const m = s.match(re); if (m) s = s.slice(0, m.index) + (put === ' ' ? ' ' : put) + s.slice(m.index + m[0].length); if (m) s = s.replace(/\s+/g, ' '); return m; };
      const has = (re) => re.test(s);

      // full names first, so "Travis Head" isn't a head-to-head and "Chris Broad" isn't broad
      const name = (word, found, note) => { men.push({i: found[0], word, others: found.slice(1), note}); return `@${men.length - 1}`; };
      const nick = (long) => { for (const [k, v] of Object.entries(NICK)) if (k.includes(' ') === long && byFull.has(v)) { const m = s.match(new RegExp(` ${k} `)); if (m) s = s.replace(m[0], ` ${name(k, byFull.get(v))} `); } };
      nick(true);
      for (let n = 4; n >= 2; n--) for (let w = s.trim().split(' '), i = 0; i + n <= w.length; i++) {
        const p = w.slice(i, i + n).join(' '), found = !/[@;]/.test(p) && !clubs.has(p) && !NATIONS[p] && byFull.get(p);
        if (!found || who[found[0]][5] < 20 && /^(will|best|most|the|test|in|on|at)\b/.test(p)) continue;
        w.splice(i, n, name(p, found)); s = ` ${w.join(' ')} `;
      }
      nick(false);
      for (const [k, re, why] of CANT) {
        const m = s.match(re);
        if (!m || k === 'future' && men.length && /^ can\b/.test(s)) continue;
        return {cant: k, why, word: m[0].trim(), left: [], said, men, rest: k === 'future' || k === 'words' ? null : s.replace(re, ' ').replace(/@(\d)/g, (_, n) => who[men[n].i][0])};
      }

      // years
      let m;
      const Y = '((?:18|19|20)\\d\\d)', years = (a, b) => { if (a) q.from = String(a); if (b) q.to = String(b); };
      if ((m = take(new RegExp(`\\b(?:between|from) ${Y} (?:and|to|until|till) ${Y}\\b`))) || (m = take(new RegExp(`\\b${Y} (?:to |until |and )?${Y}\\b`)))) years(Math.min(m[1], m[2]), Math.max(m[1], m[2]));
      else if ((m = take(new RegExp(`\\b(?:since|from|post)(?: the start of)? ${Y}(?: onwards?| on)?\\b`)))) years(m[1]);
      else if ((m = take(new RegExp(`\\bafter ${Y}\\b`)))) years(+m[1] + 1);
      else if ((m = take(new RegExp(`\\b(?:before|pre|prior to) ${Y}\\b`)))) years(0, m[1] - 1);
      else if ((m = take(new RegExp(`\\b(?:until|till|up to) ${Y}\\b`)))) years(0, m[1]);
      else if ((m = take(/\b(?:in |during |of )?(?:the )?((?:18|19|20)\d)0s\b/))) years(m[1] + '0', m[1] + '9');
      else if ((m = take(/\b(?:in |during |of )?the (\d)0s\b/))) years((+m[1] < 3 ? '20' : '19') + m[1] + '0', (+m[1] < 3 ? '20' : '19') + m[1] + '9');
      else if ((m = take(/\b(?:in |during |of )?the (twenties|thirties|forties|fifties|sixties|seventies|eighties|nineties)\b/))) { const d = 1920 + 10 * ['twenties', 'thirties', 'forties', 'fifties', 'sixties', 'seventies', 'eighties', 'nineties'].indexOf(m[1]); years(d, d + 9); }
      else if ((m = take(new RegExp(`\\b(?:in |over |during )?(?:the )?(?:last|past) ${NUM} (?:years|seasons|calendar years)\\b`)))) years(now - num(m[1]) + 1, now);
      else if (take(/\b(?:in |during |so far )?this (?:calendar )?(?:year|season)\b/)) years(now, now);
      else if (take(/\b(?:in |during )?last (?:year|season)\b/)) years(now - 1, now - 1);
      else if (take(/\b(?:in |during )?this decade\b/)) years(now - now % 10);
      else if (take(/\b(?:in |during )?this century\b/)) years(2000);
      else if ((m = take(new RegExp(`\\b(?:in |during |of |the )*${Y}\\b`)))) years(m[1], m[1]);
      if (+q.from > now) return {cant: 'future', why: CANT.find((c) => c[0] === 'future')[2], word: q.from, left: [], said, men, rest: null};

      // stretches of an innings
      const last = (n, f) => (f === 'ODI' ? `${51 - n}-50` : `${21 - n}-20`);
      let tail = 0;
      if ((m = take(/\b(?:in |during |between |from )*overs? (\d+) (?:to |and |until |through )?(\d+)\b/))) q.overs = `${Math.min(m[1], m[2])}-${Math.max(m[1], m[2])}`;
      else if ((m = take(new RegExp(`\\b(?:in |during |over )*(?:the )?(?:first|opening) ${NUM} overs\\b`)))) q.overs = `1-${num(m[1])}`;
      else if ((m = take(new RegExp(`\\b(?:in |during |over )*(?:the )?(?:last|final|closing) ${NUM} overs\\b`)))) tail = num(m[1]);
      else if ((m = take(/\b(?:in |during |with )*(?:the )?(?:first|opening) over\b/))) q.overs = '1-1';
      else if (take(/\b(?:in |during |with )*(?:the )?(?:last|final) over\b/)) tail = 1;
      else if ((m = take(/\b(?:in |during )*(?:the )?(\d+)(?:st|nd|rd|th) over\b/))) q.overs = `${m[1]}-${m[1]}`;
      else if (take(/\b(?:in |during |at |with )*(?:the )?(?:power ?plays?|pps?)( overs)?\b/)) q.overs = 'powerplay';
      else if (take(/\b(?:in |during |at )*(?:the )?death( overs)?\b/) || take(/\b(?:the )?slog overs\b/)) q.overs = 'death';
      else if (take(/\b(?:in |during |through )*(?:the )?middle overs\b/)) q.overs = 'middle';
      else if (take(/\b(?:with |against |facing )*(?:the )?new balls?\b/)) q.overs = 'new';

      // the least he must have done
      const UNIT = {innings: 'i', inns: 'i', balls: 'b', deliveries: 'b', overs: 'o', runs: 'r', wickets: 'w', wkts: 'w', matches: 'm', games: 'm', tests: 'm', caps: 'm'};
      if ((m = take(new RegExp(`\\b(?:(?:with|of|having|and|needs?|who have|who has|bowled|faced|played|scored|taken|made) )*(?:at least|a? ?min(?:imum)?(?: of)?|no fewer than|more than|over|qualification|cut ?off(?: of)?)? ?${NUM} (innings|inns|balls|deliveries|overs|runs|wickets|wkts|matches|games|tests|caps)(?: (?:or more|minimum|min|plus|and over|and above|at least|bowled|faced))*\\b`)))) {
        const n = m[1] === 'a hundred' ? 100 : num(m[1]), u = UNIT[m[2]];
        q.min = u === 'o' ? 6 * n + 'b' : n + u;
      }

      // which way to break it down
      const BY = [['at', /\b(home and away|home (v|vs|versus|or) away)\b/], ['result', /\b(in )?(wins and (losses|defeats)|won and lost( matches| games)?)\b/], ['year', /\b(by (calendar )?(year|season)|(in )?(each|every) (calendar )?(year|season)|per (year|season)|year (by|on|to) year|season by season|over the years|(by|in each) decade)\b/],
        ['against', /\b(by (opponents?|opposition|teams?|sides?)|(against|v|vs|versus) (each|every|all) (opponents?|opposition|teams?|sides?|country|countries)|per opponent)\b/], ['in', /\b(by (host )?(country|countries)|in (each|every) country)\b/], ['ground', /\b(by (grounds?|venues?|stadiums?)|at (each|every) (ground|venue|stadium))\b/],
        ['phase', /\b(by (phase|stage of (the )?innings)|(in )?(each|every) phase|phase by phase)\b/], ['kind', /\b(by ((bowling|bowler) )?(type|kind|style)s?( of (bowling|bowler)s?)?|(against|v|vs) (each|every|different) (type|kind|style)s? of (bowling|bowlers?))\b/], ['inn', /\b(by innings|(in )?(each|every) innings)\b/], ['pos', /\b(by (batting )?position|(at|in) (each|every) (batting )?position)\b/], ['event', /\bby (tournament|competition|event)\b/], ['vs', /\bby (bowler|batter|batsman)\b/]];
      for (const [k, re] of BY) if (take(re)) { q.by = k; break; }

      // competitions, clubs
      let known = false;
      for (const [re, v] of FORMATS) while ((m = take(re, ' ^ '))) { if (v.event && !q.event) q.event = v.event; if (v.fmt && !(q.fmt && (v.fmt === 'T20' || q.event && q.fmt !== v.fmt && !v.event && q.event !== 'Asia_Cup'))) q.fmt = v.fmt; known = true; }
      const sides = [];
      for (const k of clubKeys) if ((m = s.match(new RegExp(`(?:\\b(against|v|vs|versus|at|in|for|by) )?(?:the )?\\b${k}\\b`)))) {
        const at = m.index; s = s.replace(m[0], ` #${sides.length} `).replace(/\s+/g, ' ');
        sides.push({team: clubs.get(k)[1], fmt: clubs.get(k)[0], how: m[1], at});
      }

      if (take(/\bin (an?|one) (single |calendar )*(\^ )?(single |calendar )*(years?|seasons?)\b/, ' ^ ') || take(/\bin (a single|one|a) (\^ )?(edition|season|tournament)( of( the)?)?\b/) || (m = take(/\bin (a )?(single|one) \^/, ' in ^'))) q.by = q.by || 'year';
      const single = take(/\bin (a|an|one) (single )?(\^ )?innings\b/, ' ^ ');
      if ((m = s.match(/\bin (a|an|one) (single )?(\^ )?(match|game|series|day|session|over|spell|partnership)\b/))) return {cant: 'words', why: 'It counts careers, years and single innings, not a single ' + m[4] + '.', word: m[0].trim(), left: [], said, men, rest: s.replace(m[0], ' ').replace(/ [\^] /g, ' ').replace(/@(\d)/g, (_, n) => who[men[n].i][0])};

      take(/\b(top|best|leading) \d+\b/, ' top ');
      if ((m = s.match(/\b(average|typical|mean|par) (\^ |first |second |1st |2nd |innings )*(scores?|totals?)\b/))) return {cant: 'words', why: 'It finds the highest and lowest totals, not the usual one.', word: m[0].trim(), left: [], said, men, rest: s.replace(m[0], ' highest total ').replace(/ [\^] /g, ' ').replace(/@(\d)/g, (_, n) => who[men[n].i][0])};

      // what is counted
      const bowlWord = /\b(bowl(s|ed|er|ers|ing)?|with the ball|bowling)\b/.test(s), batWord = /\b(bat(s|ter|ters|sman|smen|ting|ted)?|with the bat|openers?|opening|scorers?)\b/.test(s), low = /\b(lowest|worst|fewest|least|slowest|smallest|poorest)\b/.test(s), high = /\b(highest|worst|most|biggest)\b/.test(s), worst = /\bworst|poorest\b/.test(s), bestWord = /\b(best|top|greatest|leading|better|finest|elite)\b/.test(s), facing = /\b(against|v|vs|versus|facing|to) (the )?$/;
      const metric = (k, re) => { if (q.what || !take(re, ' ~ ')) return false; q.what = k; return true; };
      let role = null;                                                    // 'bat' or 'bowl', where the words say
      if ((m = s.match(/\b(?:who|whom|which \w+)(?: (?:has|have|did|does|do))? (@\d|(?!been |got |dismissed |taken |has |have |is |did |does |do )[a-z]+(?: (?!been |got |dismissed |taken )[a-z]+)?) (?:been )?(?:dismiss(?:ed|es)?|got(?:ten)?(?: out)?|gets? out|taken|removed)(?: out)?(?: the)?(?: (?:most|more)(?: often| times)?)?/))) { q.what = 'wkts'; q.by = 'vs'; s = s.replace(m[0], ` ${m[1]} `); }
      else if ((m = s.match(/\b(?:who|which \w+)(?: (?:has|have))? (?:dismiss(?:ed|es)?|got(?:ten)?|gets?|removed) (?!the |more |most |out |a )(@\d|[a-z]+)(?: out)?(?: the)?(?: (?:most|more)(?: often| times)?)?/))) { q.what = 'outs'; q.by = 'vs'; s = s.replace(m[0], ` ${m[1]} `); }
      metric('fast50', /\b(fastest|quickest|fewest balls (?:to|for)(?: an?| reach)?) (ever )?(\^ )?(half ?centur(y|ies)|half (hundreds?|tons?)|fift(y|ies)|50s?)\b/) || metric('fast100', /\b(fastest|quickest|fewest balls (?:to|for)(?: an?| reach)?) (ever )?(\^ )?(centur(y|ies)|hundreds?|100s?|tons?)\b/);
      metric('stand', /\b((opening|run) )?(partnerships?|stands?)\b/) && /opening/.test(plain(question)) && (q.pos = '1-1');
      const player = /\b(average[sd]?|averaging|runs?|hundreds?|centur|strike rate|sr|batter|batsm|opener|sixes|fours|wickets?|econom|bowler|fift|ducks)/.test(s.replace(/\bruns? chase[sd]?\b/g, '')) || men.length;
      if (!player) metric('defended', /\b((totals?|scores?) )?(ever )?(successfully )?(defended|to defend|defence)\b/) && take(/\b(totals?|scores?)\b/);
      if (!player && /\b(highest|biggest|largest|greatest|best|record|lowest|smallest|top)\b/.test(s)) metric('chase', /\b((totals?|scores?|targets?) )?(ever )?(successful(ly)? )?(run )?(chase[sd]?|chased down)\b/) && (take(/\b(totals?|scores?|successful|targets?)\b/), take(/\bsuccessful\b/));
      metric('winpct', /\b(win(ning)? (percentages?|percent|pct|rates?|ratios?|records?|loss( ratio| record)?)|success rates?|(percentage|share) of (matches|games) won)\b/);
      if (!men.length && /\b(most|fewest)\b/.test(s) && !player) metric('wins', /\b(wins|won|victories|win)\b/);
      metric('bbi', /\b((bowling )?figures|(best )?bowling in an innings|bbi)\b/);
      metric('fivefors', /\b((five|5) ?(wicket )?(hauls?|fors?)|(five|5) wickets?( in an innings)?|fifers?|five ?fers?|5fers?|(five|5)w)\b/);
      metric('fifties', /\b(half ?centur(y|ies)|fifties|50s|half tons?)\b/);
      metric('hundreds', /\b(centur(y|ies)|hundreds?|tons?|100s)\b/);
      metric('ducks', /\bducks?\b/); metric('sixes', /\b(sixes|maximums|6s|sixers)\b/); metric('fours', /\b(fours|4s)\b/);
      metric('bpct', /\b(boundary (percentages?|percent|rates?|pct)|boundaries|balls per boundary)\b/);
      if (metric('dots', /\b(dot ?balls?( (percentages?|percent|rates?|pct))?|dots)\b/)) q.what = batWord || men.length && who[men[0].i][6] === 1 ? 'dot' : 'bdot';
      metric('maidens', /\bmaidens?( overs?)?\b/);
      metric('econ', /\b(econom(y|ies|ical)( rates?)?|runs? (per|an|a) over|rpo)\b/) && take(/\bconced\w+\b/);
      metric('bavg', /\b(bowling averages?|runs? (per|a) wicket)\b/); metric('avg', /\bbatting averages?\b/);
      metric('bsr', /\b(bowling strike rates?|balls per wicket)\b/); metric('sr', /\b(batting strike rates?|scoring rates?|runs? per (100|hundred) balls)\b/);
      if (metric('rate', /\b(strike rates?|sr|strikes at|strike at|striking)\b/)) role = 'rate';
      if (metric('mean', /\b(averag(e|es|ed|ing)|ave|avg)\b/)) role = 'mean';
      if (!q.what && /\b(scor\w+|scorers?) (the )?(fastest|quickest|slowest)\b|\b(fastest|quickest|slowest) (scor\w+|batters?|batsmen)\b/.test(s)) { take(/\b(scor\w+|scorers?|batters?|batsmen)\b/); q.what = 'sr'; }
      if (!q.what && /\b(times|most|often)\b/.test(s) && /\brun out\b/.test(s)) q.what = 'outs';
      if (!q.what && !/\b(wins?|won)\b/.test(s)) metric('matches', /\b(matches|games|caps|appearances)\b(?! (with|in which))/) && !/\b(most|many|played|play)\b/.test(plain(question)) && delete q.what;
      if (/\bhighest (individual |test |\^ )*(score|innings)\b|\b(top|best) scores?\b|\bindividual scores?\b/.test(s)) metric('hs', /\b(individual )?(scores?|innings)\b/);
      metric('total', /\b(totals?|team scores?|bowled out for|all out( for)?|dismissed for|skittled( for)?)\b/) && take(/\b(scores?|bowled out|have been|for)\b/);
      if (!men.length && low) metric('total', /\bscores?\b/);
      metric('wkts', /\b(wickets?|wkts|wicket takers?|scalps?|victims)\b(?! partnership| stand)/);
      if (!q.what && men.length && /\b(dismiss\w*|got|get|out)\b/.test(s)) { take(/\bdismiss\w*\b/); q.what = 'wkts'; }
      metric('runs', /\b(runs?( (scorers?|getters?|makers?))?|scorers?|scored)\b/);

      if (single) { const one = {runs: 'hs', wkts: 'bbi', sixes: 'isix', fours: 'ifour', total: 'total', hs: 'hs', bbi: 'bbi', fivefors: 'fivefors'}[q.what]; if (one) q.what = one; else cant.push('in an innings'); }
      if (q.what === 'hs' && !men.length && /\b(teams?|sides?|country|countries)\b/.test(s)) q.what = 'total';

      if (!q.what && !men.length && !/@/.test(s) && /\b(teams?|sides?|country)\b/.test(s) && /\brecords?\b/.test(s)) q.what = 'winpct';
      if (['runs', 'wkts', 'sixes', 'fours', 'hundreds', 'fifties'].includes(q.what) && q.event && !q.by && !q.from && / in an? /.test(plain(question))) said.push('This adds up every tournament. To count each one apart, add “Split” and choose “By year”.');
      if (q.event === 'Ashes') said.push('The Ashes here means every Test between England and Australia.');

      // how he was out, the bowling, where he batted
      for (const [re, v] of HOWS) if ((m = take(re))) { q.how = v; break; }
      if (!q.how && /\bbowled\b/.test(s) && (q.what === 'wkts' || !q.what && /\bbowled the most (batters|batsmen|men|people)\b/.test(s))) { take(/\bbowled\b/); q.how = 'bowled'; }
      let guess = false;
      if (q.how && !q.what) { q.what = q.how === 'run_out' ? 'outs' : 'wkts'; guess = true; }
      let faced = false;
      for (const [re, v] of KINDS) if ((m = s.match(re))) { faced = facing.test(s.slice(0, m.index)); s = s.slice(0, m.index) + ` ${/ers?$|leggies?|offies?|quicks?|men$/.test(m[0]) ? '!' : '%'} ` + s.slice(m.index + m[0].length); q.kind = v; break; }
      if (!q.pos && q.what === 'stand' && (m = take(new RegExp(`\\b(?:for )?(?:the )?${ORD} wicket\\b`)))) { const n = num(m[1]) || 1; q.pos = `${n}-${n}`; }
      if (!q.pos && take(/\b(as (an )?)?(openers?|opening (batters?|batsm[ae]n|bats?|the batting)|opening)\b/)) q.pos = '1-2';
      else if (!q.pos && take(/\btop order( (batters?|batsmen))?\b/)) q.pos = '1-3';
      else if (!q.pos && take(/\bmiddle order( (batters?|batsmen))?\b/)) q.pos = '4-7';
      else if (!q.pos && take(/\b(lower order|tail ?enders?|(the )?tail)( (batters?|batsmen))?\b/)) q.pos = '8-11';
      else if (!q.pos && (m = take(/\b(?:(?:batting|bat|in|coming in) )?(?:at )?(?:number|no|num|position) (\d+|one|two|three|four|five|six|seven|eight|nine|ten|elevens?)s?\b/) || take(/\b(?:batting |bat |bats )?at (\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven)\b/))) { const n = num(m[1]); if (n >= 1 && n <= 11) q.pos = `${n}-${n}`; else left(m[0]); }

      // innings, results, home and away, rounds
      const teamWhat = ['total', 'chase', 'defended', 'wins', 'winpct'].includes(q.what), ballHand = ['wkts', 'econ', 'bavg', 'bsr', 'bdot', 'bbi', 'fivefors', 'maidens'].includes(q.what);
      if ((m = take(new RegExp(`\\b(?:in |during )?(?:the |a |an )?${ORD} (?:\\^ )?innings(?: of (?:a |an |the )?)?`)))) { q.inn = String(num(m[1]) || parseInt(m[1], 10)); if (+q.inn > 2 && !q.fmt) { q.fmt = 'TEST'; said.push('Only Tests have a ' + m[1] + ' innings.'); } }
      else if (q.what !== 'chase' && (m = take(/\b(?:in |during |while |when |on )*(successful |winning |failed |unsuccessful |losing )?(?:\^ )?(?:run )?(?:chases?|chasing|batting second|second innings)\b/))) { q.inn = q.fmt === 'TEST' ? '4' : '2'; if (/successful|winning/.test(m[1] || '') && !/un/.test(m[1])) q.result = 'won'; else if (m[1]) q.result = 'lost'; }
      else if (take(/\b(?:when |while )?(?:batting first|setting( a (target|total))?|bowling first)\b/)) q.inn = '1';
      else if (take(/\b(?:when |while )?(?:bowling second|defending( (a|totals?|targets?))?)\b/)) q.inn = teamWhat ? '1' : '2';
      if (!teamWhat) {
        if (take(/\b(?:in |during )?(?:(?:a )?(?:winning|won|win|successful)(?: causes?| games| matches| sides?)?|(?:wins|victories|victory))\b/)) q.result = q.result || 'won';
        else if (take(/\b(?:in |during )?(?:(?:a )?(?:losing|lost|lose)(?: causes?| games| matches| sides?)?|(?:defeats?|losses))\b/)) q.result = q.result || 'lost';
        else if (take(/\b(?:in )?(?:draws|drawn(?: games| matches)?)\b/)) q.result = 'drawn';
      }
      if (take(/\b(away from home|away|overseas|abroad|on tour)\b/)) q.at = 'away'; else if (take(/\b(at home|home)\b/)) q.at = 'home'; else if (take(/\b(at |on )?neutral( grounds?| venues?)?\b/)) q.at = 'neutral';
      if (take(/\b(?:in |during )?(?:the )?semi ?finals?\b/) || take(/\bsemis\b/)) q.stage = 'semi-final'; else if (take(/\b(?:in |during )?(?:the )?quarter ?finals?\b/)) q.stage = 'quarter-final';
      else if (take(/\b(?:in |during )?(?:the )?finals?\b/)) q.stage = 'final'; else if (take(/\b(?:in |during )?(?:the )?(?:knock ?outs?|play ?offs?)(?: (?:matches|games|stages?|rounds?))?\b/)) q.stage = 'knockout';
      if (take(/\b(between|only|among|by)? ?(the )?(12 |twelve )?full members?( (sides|teams|nations|only))?\b/)) q.sides = 'full';

      // places and countries
      if (q.fmt === 'IPL') for (const [k, v] of Object.entries(CITY)) if ((m = s.match(new RegExp(`(?:\\b(at|in|against|v|vs|versus) )?\\b${k}\\b`))) && !['at', 'in'].includes(m[1])) {
        s = s.replace(m[0], ` #${sides.length} `).replace(/\s+/g, ' '); sides.push({team: v, fmt: 'IPL', how: m[1]}); said.push(`“${k[0].toUpperCase() + k.slice(1)}” was read as ${v}. Say “at ${k[0].toUpperCase() + k.slice(1)}” for the ground.`);
      }
      for (const k of groundKeys) if ((m = s.match(new RegExp(`(?:\\b(at|in) (?:the )?)?\\b${k}\\b`))) && (m[1] || GROUNDS[k] || k.includes(' '))) { q.ground = grounds.get(k); if (town.get(k) > 1) said.push(`${k[0].toUpperCase() + k.slice(1)} has had more than one ground. This is ${places.get(q.ground)[1]}, the busiest.`); s = s.replace(m[0], ' ').replace(/\s+/g, ' '); break; }
      if (take(/\bin asia(n conditions)?\b/)) q.in = 'Asia';
      for (const k of nationKeys) while ((m = s.match(new RegExp(`(?:\\b(against|v|vs|versus|in|at|to|over) )?(?:the )?\\b${k}\\b(?: (conditions|soil))?`)))) {
        s = s.replace(m[0], ` #${sides.length} `).replace(/\s+/g, ' '); sides.push({nation: NATIONS[k], how: m[2] ? 'in' : m[1]});
      }
      for (const [n, x] of [...s.matchAll(/#(\d)/g)].map((t) => [+t[1], sides[+t[1]]])) {
        const v = x.team ? x.team.replace(/ /g, '_') : x.nation;
        if (x.fmt && (!q.fmt || q.fmt === 'T20')) { q.fmt = x.fmt; said.push(`${x.team} play in ${LONG[x.fmt]}, so it’s about that.`); }
        if (['against', 'v', 'vs', 'versus', 'over'].includes(x.how)) { if (q.against) left(name2(v)); q.against = v; } else if (x.nation && ['in', 'at', 'to'].includes(x.how)) { if (q.in) left(name2(v)); q.in = LANDS[v] || v; } else { if (q.team) left(name2(v)); q.team = v; }
        void n;
      }
      function left(w) { cant.push(String(w).trim()); }
      function name2(v) { return v.replace(/_/g, ' '); }

      // everybody else's name
      const raw = s.replace(/[~^%!#]\d*/g, ' ; ').replace(/\s+/g, ' ').trim().split(' ');
      for (let i = 0; i < raw.length; i++) {
        const w = raw[i];
        if (!w || w === ';' || w[0] === '@' || STOP.has(w) || teamWhat && /^(win|wins|won|winning)$/.test(w)) continue;
        const next = raw[i + 1], two = next && /^[a-z]+$/.test(next) ? `${w} ${next}` : null;
        let hit = null;
        if (two && byLast.has(two)) hit = [two, byLast.get(two), 2];                            // de Villiers
        else if (two && !STOP.has(next) && byLast.has(next)) {                                  // "Steve Smith" for Steven
          const all = byLast.get(next), exact = all.filter((x) => plainName(who[x][0]).split(' ')[0] === w), f = exact.length ? exact : all.filter((x) => { const g = plainName(who[x][0]).split(' ')[0]; return g.startsWith(w) || w.length > 2 && g.length > 2 && g.slice(0, 3) === w.slice(0, 3) || who[x][1] && w[0] === plainName(who[x][1])[0] && /^[A-Z]{1,5} /.test(who[x][0]); });
          if (f.length) hit = [two, f, 2];
        }
        if (!hit && /^[a-z]+$/.test(w) && w.length > 2) {
          const a = byLast.get(w) || [], b = byWord.get(w) || [], best = (l) => (l.length ? who[l[0]][5] : -1);
          if (a.length || b.length) hit = [w, best(b) > 3 * best(a) ? b : a, 1];
          else if (w.length > 3 && !NOTNAMES.has(w)) {                                                              // a slip of the finger
            const most = w.length > 7 ? 2 : 1;
            const near = [...byLast.keys()].filter((k) => who[byLast.get(k)[0]][5] >= 60 && !k.includes(' ') && apart(w, k, most) <= most).sort((x, y) => apart(w, x, 2) - apart(w, y, 2) || who[byLast.get(y)[0]][5] - who[byLast.get(x)[0]][5]);
            if (near.length) hit = [w, byLast.get(near[0]), 1, `“${w}” was read as ${who[byLast.get(near[0])[0]][0]}.`];
          }
        }
        if (hit) { raw.splice(i, hit[2], name(hit[0], hit[1], hit[3])); if (hit[3]) said.push(hit[3]); } else left(w);
      }
      s = ` ${raw.join(' ')} `;
      const order = [...new Set([...s.matchAll(/@(\d)/g)].map((x) => +x[1]))].map((n) => men[n]);
      for (const x of order) if (x.others.length && who[x.others[0]][5] > 30 && !x.note) said.push(`More than one man fits “${x.word}”. This is ${who[x.i][0]}, who has played most.`);
      const roleOf = (x) => who[x.i][6];
      if (guess && order.length && roleOf(order[0]) !== 2 && !bowlWord) q.what = 'outs';

      // one man, one against another, or two side by side
      let pair = null;
      if (order.length === 2) {
        const between = (s.match(/@\d(.*?)@\d/) || ['', ''])[1];
        const facingWord = /\b(against|facing|off|dismiss\w*|to|by)\b/.test(between) || /\b(dismiss|got out)\b/.test(plain(question)), versus = /\b(v|vs|versus)\b/.test(between), differ = roleOf(order[0]) !== roleOf(order[1]) && [1, 2].includes(roleOf(order[0])) && [1, 2].includes(roleOf(order[1]));
        pair = facingWord || versus && differ || q.what === 'wkts' && !/\b(or|and|compare)\b/.test(s) ? 'duel' : 'both';
        if (pair === 'duel' && q.what === 'wkts' && /\bby\b/.test(between)) q.what = 'outs';
      }
      if (!q.what && order.length && /\b(dismiss\w*|got|gets?|been) ?(@\d )?(out|by|ed)?\b/.test(plain(question)) && /\b(dismiss\w*|out)\b/.test(plain(question))) q.what = /\b(been|is|was|gets?|got) (dismissed|out)\b/.test(plain(question)) ? 'outs' : 'wkts';
      const team = ['total', 'chase', 'defended', 'wins', 'winpct'].includes(q.what);
      if (pair === 'duel') { q.ids = [order[0].i]; q.vsId = order[1].i; q.vs = 1; } else if (order.length) q.ids = order.map((x) => x.i);
      if (order.length > 4) return {cant: 'words', why: 'That’s more men than it can set side by side.', word: '', left: [], said, men: order, rest: null};

      // batting or bowling
      const first = order.length ? roleOf(order[0]) : 0, spinnerSubject = q.kind && !faced && !order.length && /!/.test(s.concat(question.match(/./) ? '' : ''));
      const job = /\bwith the ball\b|\bbowling\b/.test(plain(question)) ? 'bowl' : /\bwith the bat\b|\bbatting\b/.test(plain(question)) ? 'bat' : bowlWord && !batWord ? 'bowl' : batWord && !bowlWord ? 'bat' : faced ? 'bat' : q.kind && !order.length ? 'bowl' : q.pos ? 'bat' : first === 2 ? 'bowl' : first ? 'bat' : null;
      void spinnerSubject;
      if (q.what === 'rate') q.what = (faced ? 'bat' : job) === 'bowl' ? 'bsr' : 'sr';
      if (q.what === 'mean') q.what = (faced ? 'bat' : job) === 'bowl' ? 'bavg' : 'avg';
      if (!q.what && order.length && /\bwith the ball\b/.test(plain(question))) q.what = 'bavg';
      if (!q.what && order.length && /\bwith the bat\b/.test(plain(question))) q.what = 'avg';
      const short = q.fmt && !['TEST', 'ODI'].includes(q.fmt);
      if (!q.what && !order.length) {
        if (q.team && !job && (q.against || /\brecord\b/.test(s))) { q.what = 'winpct'; } else if (job && (bestWord || low || high || known)) {
          q.what = job === 'bowl' ? (short ? 'econ' : 'bavg') : short ? 'sr' : 'avg';
          said.push(`“${bestWord ? 'Best' : 'That'}” could mean many things. This goes by ${{econ: 'runs an over', bavg: 'runs a wicket', sr: 'runs per 100 balls', avg: 'runs each time out'}[q.what]}.`);
        }
      }
      void team;
      // which end of the list
      const W = {runs: 1, avg: 1, sr: 1, hs: 1, bpct: 1, bdot: 1, wkts: 1, total: 1, defended: 1, chase: 1, wins: 1, winpct: 1, matches: 1, hundreds: 1, fifties: 1, sixes: 1, fours: 1, ducks: 1, outs: 1, fivefors: 1, maidens: 1, stand: 1, econ: -1, bavg: -1, bsr: -1, dot: -1}[q.what];
      if (!order.length && W && (W > 0 ? low : worst || high && !low && !bestWord && ['econ', 'bavg', 'bsr'].includes(q.what) && /\bhighest\b/.test(plain(question)))) q.order = 'low';

      // the stretch of overs, now that the format is known
      const F = !q.fmt ? null : q.fmt === 'ODI' ? 'ODI' : q.fmt === 'TEST' ? 'TEST' : 'T20';
      if (tail) { if (!F) { q.fmt = 'T20'; said.push('No format was given, so the last overs are those of T20s.'); } q.overs = last(tail, F || 'T20'); }
      if (q.overs === 'new') q.overs = F === 'ODI' ? '1-10' : F === 'TEST' ? '1-20' : F ? '1-6' : 'powerplay';
      if (F && PHASE[F] && PHASE[F][q.overs]) q.overs = PHASE[F][q.overs];
      if (F === 'TEST' && q.overs && !/^\d/.test(q.overs)) return {cant: 'words', why: 'Tests have no powerplay or death overs. Ask for the new ball, or for overs 1 to 20.', word: q.overs, left: [], said, men: order, rest: null};

      if (cant.length) {
        const odd = cant.filter((w) => /^[a-z ]+$/.test(w)), names = order.length || q.what || known;
        return {cant: !odd.length || !names ? 'words' : 'man', why: odd.length ? `${odd.map((w) => `“${w}”`).join(' and ')} ${odd.length > 1 ? 'aren’t words or names' : 'isn’t a word or a name'} it knows.` : `It didn’t know what to do with ${cant.map((w) => `“${w}”`).join(' and ')}.`, word: cant.join(' '), left: cant, said, men: order, q,
          rest: cant.reduce((t, w) => t.replace(` ${w} `, ' '), plain(question))};
      }
      if (!q.what && !order.length) return {cant: 'words', why: 'It couldn’t tell what to count. Try runs, wickets, average, strike rate, economy, sixes, totals or wins.', word: '', left: [], said, men: order, rest: null};
      if (!q.fmt && !q.event && !teamOnly(q)) said.push('No format was given, so Tests, ODIs and T20Is are shown apart.');
      if (!order.length && !q.sides && !q.team && ['T20', 'T20I'].includes(q.fmt) && !q.event) said.push('T20Is between every national side count. To keep to the 12 full members, add “Sides”.');
      return {q, said, left: [], men: order};
    };
    function teamOnly() { return false; }
  }

  const CITY = {bangalore: 'Royal Challengers Bengaluru', bengaluru: 'Royal Challengers Bengaluru', chennai: 'Chennai Super Kings', mumbai: 'Mumbai Indians', delhi: 'Delhi Capitals', kolkata: 'Kolkata Knight Riders', punjab: 'Punjab Kings', hyderabad: 'Sunrisers Hyderabad', rajasthan: 'Rajasthan Royals', lucknow: 'Lucknow Super Giants', gujarat: 'Gujarat Titans'};
  const NOTNAMES = new Set('chased chases chasing target targets season seasons series spell spells single singles double doubles triple twos threes consecutive streak between under above below less than finisher finishers anchor captain clutch chance chances century'.split(' '));
  const NICK = {murali: 'muthiah muralidaran', muralitharan: 'muthiah muralidaran', abd: 'ab de villiers', sky: 'suryakumar yadav', 'surya': 'suryakumar yadav', 'steve smith': 'steven smith', 'ab': 'ab de villiers', kp: 'kevin pietersen', 'imran': 'imran khan', 'viv': 'viv richards', 'boom boom afridi': 'shahid afridi', 'freddie flintoff': 'andrew flintoff', 'the don': 'donald bradman', 'don bradman': 'donald bradman', 'baz mccullum': 'brendon mccullum', 'thala': 'ms dhoni', 'mahi': 'ms dhoni', 'jimmy anderson': 'james anderson'};
  const PHASE = {T20: {powerplay: '1-6', middle: '7-15', death: '16-20'}, ODI: {powerplay: '1-10', middle: '11-40', death: '41-50'}};
  const LONG = {TEST: 'Tests', ODI: 'ODIs', T20I: 'T20Is', T20: 'all T20s', IPL: 'the IPL', BBL: 'the Big Bash', PSL: 'the PSL', CPL: 'the CPL', NTB: 'the T20 Blast', SMA: 'the Syed Mushtaq Ali Trophy', SAT: 'the SA20', ILT: 'the ILT20', MLC: 'Major League Cricket', BPL: 'the BPL', LPL: 'the LPL'};
  // a reading as a link, and back
  const KEYS = ['what', 'man', 'vs', 'team', 'against', 'fmt', 'from', 'to', 'overs', 'inn', 'kind', 'event', 'stage', 'ground', 'in', 'at', 'pos', 'how', 'result', 'sides', 'min', 'order', 'by'];
  const address = (r) => r[2] || plain(r[0]).trim().replace(/ /g, '-');
  function link(q, who) {
    const o = {...q, man: q.ids && q.ids.map((i) => address(who[i])).join('+'), vs: q.vsId != null ? address(who[q.vsId]) : null};
    return KEYS.filter((k) => o[k]).map((k) => `${k}=${encodeURIComponent(o[k]).replace(/%2B/g, '+').replace(/%20/g, '_')}`).join('&');
  }
  /** The first man at an address is the busiest, so namesakes without a page of their own can't be linked apart. */
  function unlink(hash, who) {
    const q = {}, find = (a) => { let best = -1; who.forEach((r, i) => { if (address(r) === a && (best < 0 || r[5] > who[best][5])) best = i; }); return best; };
    for (const part of hash.split('&')) {
      const [k, v] = [part.slice(0, part.indexOf('=')), decodeURIComponent(part.slice(part.indexOf('=') + 1))];
      if (!KEYS.includes(k) || !v) continue;
      if (k === 'man') { const l = v.split('+').map(find).filter((i) => i >= 0); if (l.length) q.ids = l.slice(0, 4); } else if (k === 'vs') { const i = find(v); if (i >= 0) { q.vsId = i; q.vs = 1; } } else q[k] = v;
    }
    return q;
  }
  root.AskRead = {reader, plain, CANT, LONG, KEYS, link, unlink, address};
  if (typeof module !== 'undefined') module.exports = root.AskRead;
}(typeof window !== 'undefined' ? window : globalThis));
