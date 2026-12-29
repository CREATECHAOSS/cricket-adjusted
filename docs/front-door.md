# The front door: how it works now (29 December 2026)

About 45 pages were too many doors for a newcomer. Nothing was deleted and every old address works, but the menu shows 24 doors.

## Where a new page goes
1. **Does it answer the same kind of question as a page that is there?** Put it behind that door: one entry in the door's tuple in `DOORS` (`scripts/front.py`). It gets a tab beside its sisters at the top of each.
2. **A door holds four pages at most.** If it's full, first ask whether two of its pages should be one.
3. **A new door only for a new kind of question**, and only while there are 25 or fewer. The test stops the build at 26, so then two doors must be joined.
4. **The first page of a door is the one the menu opens.** Make it the best start for a newcomer, not the newest.
5. Also needed: a row in `PAGES` (its question, line and picture), one in `NEXT`, and in `TOPICS` the words a reader would type to find it. `test_front.py` says which is missing.

## The search box
On every page, once. It offers, in this order: a man whose name was typed in full; a page whose topic was typed exactly; then longer lists of both. Two names joined by "v", "and" or a comma offer The Rivalry Engine (each way it can be rated) and the two side by side. Anything can go to Ask Cricket, and a question goes there first. `assets/site-search.js`; the lists are loaded when the box is first used (about 75 KB sent).

## The home page
1. The search box, on the picture. 2. **What we found**: six plain sentences, each with its number, how sure we are, and its page (`front.results()`). 3. This week, from The Monday Paper. 4. The daily games (Mystery Cricketer, Over of the day, Higher or Lower, Six Degrees of Bradman) and the last balls in 3D. 5. Everything here: every page as a list, by door.

A finding goes on the home page only if it surprises somebody who likes cricket, can be said in one sentence, and passed its test. `front.results()` reads the number from the page's own file and stops the build if the sentence is no longer true; `test_front.py` checks it against the page's words. Six at most: a new one takes an old one's place.

## The first screen of a page
Most people arrive from a link a friend sent, on a phone. So the first screen has to do three things:

1. **Say what the page is**, in the title or the first sentence.
2. **Show something surprising at once**: a real name and a real number, before how it was worked out. The figure is filled in by `build.py`, so it stays right.
3. **Say what to do**: a box to type in or a button, with an example already open under it.

The opening is 62 words at most. The answer goes above the settings. Method and tests go at the end, folded under **How we know**, with the verdict in one plain line that can be read without opening it. A caveat that changes what the number means is never folded away. `test_front.py` checks all of this that a program can, and `python scripts/look.py --only first` (on GitHub: Check pages, `first`) takes a picture of every page's first screens in about three minutes.

---

The rest of this file is the plan the front door was first built from, kept for the record. Its menu and its list of results are out of date.

# One front door: the plan (28 December 2026)

For a newcomer who likes cricket but not statistics: find the best thing first. Branch `claude/front-door`. Goes in after PRs 100, 102, 103 and the weekly refresh, because it touches the shared pages most.

## 1. Every page answers one question

| Group | Page | Question on the card and in the menu |
|---|---|---|
| Players | `wins/` Match Winners | Who won the most matches for his side? |
| | `careers/` Career Forecasts | Will Root pass Tendulkar? |
| | `one-cricket/` One Cricket | How would he bowl in a format he's never played? |
| | `getting-in/` Getting In | Which T20 batters are hard to shift? |
| | `selectors/` The Selectors | Did they pick the right men? |
| | `tests/` Test cricket | Who were the best in Tests, era for era? |
| | `white-ball/` IPL, T20Is and ODIs | Who is worth the most in white-ball cricket? |
| Matches and tactics | `long-game/` The Long Game | Who was winning that Test, and when did it turn? |
| | `rain/` The Rain Rule | What is a fair target when it rains? |
| | `myths/` Myth Lab | Is what the commentators say true? |
| | `stat-machine/` The Stat Machine | Which cricket stats mean anything? |
| | `leagues/` T20 Leagues | How strong is each T20 league? |
| History | `sides/` Greatest Sides | Which side was the greatest? |
| | `museum/` The Long Room | What does 150 years of Tests look like? |
| | `galaxy/` The Galaxy | Where does he stand among them all? |
| | `globe/` Test Grounds | Where are Test runs hard to get? |
| | `skyline/` Skyline | What did that IPL match look like? |
| Games | `mystery/` Mystery Cricketer | Who is today's cricketer? |
| | `last-over/` The Last Over | Can you finish it? |
| | `draft/` The Draft, and `draft/#auction` | Can you build a better side? |
| | `timeless/` The Timeless Test | Could the Invincibles beat Viv's side? |
| | `replay/` Change One Ball | What if that ball had gone for six? |

`nerds/` For Nerds stays apart, as now. Pages from PRs still to land get a row when main is merged in.

## 2. Home page
- Top as now (the 3D last ball stays; nothing new is drawn). Then **What the numbers say**: six results, each the question, the number, its range and one line. Then the four groups, question first and page name second, with the pictures already made. "Famous last balls" and the daily games move into Games.
- `build.py` writes the six from the data files, and a test fails if the page and the data disagree:

| Result | From |
|---|---|
| Root's odds of passing Tendulkar, and his likely finish with its range | `data/careers/records.json`, `test.json` |
| The man who won most matches for his side, with his range | `data/wins/players.json` |
| The greatest ODI side at its peak, with its range | `data/sides/odi.json` |
| The most unfair rain target, and the fair one | `data/rain/rain.json` |
| The likeliest-lost Test that was won; how often sides under 5% win | `data/long-game/index.json` |
| Stats made up, and how many survived | `data/stat-machine/` |

- Each keeps the caution its own page gives. A result with no honest range says what kind of number it is instead.

## 3. Menu
Four short menus (Players, Matches, History, Games) and For Nerds, in place of three links and one list of 19. One open at a time, Escape and a click outside close it, arrow and Tab keys work, all four fit a 360-pixel phone. Built from **one list in `build.py`** that also feeds the home page, so a new page is one line. The letters go; `nav_html()` takes the page's folder. No page moves, so every old link works; a test opens each old address and `#`/`?` form.

## 4. From one page to the next
- A small "More on him" row: Player Lab (Tests, White-Ball), Match Winners, Career Forecasts, One Cricket, Getting In, The Selectors. Only pages that have him are shown.
- **Names differ** ("Virat Kohli" in Match Winners, "V Kohli" in Player Lab), so `scripts/player_links.py` makes one index, `data/players/links.json`, by player ID, not by name. A name two men share, or one that can't be matched, gets no link. A test follows every link to a man who is there.
- Ways in that exist: `wins/#virat-kohli`, `careers/?f=test&p=`, `one-cricket/?p=`, `getting-in/?p=`, `selectors/#FORMAT/id`, `stat-machine/#GROUP/id`, `tests/?player=&role=#player`, `white-ball/?player=&role=&format=#player`.
- One "Next question" line at the foot of the others: Rain Rule to The Long Game, Greatest Sides to The Timeless Test, Myth Lab to The Stat Machine, and so on.

## 5. What we tried that didn't work
One list on For Nerds, a line each with the reason and a link to its README section: Living Talent, The Oracle, the Test engine's draws, Perfect Innings, Better Together, One Cricket's batting and wickets, Career Forecasts' wickets and hundreds, Greatest Sides' Tests and T20Is, The Selectors' main question, How Soon Can You Tell (PR 100), and whatever 102 and 103 add. Kept in one file, `data/tried.json`, checked against the ROADMAP rows.

## 6. Order of work
1. The one list and the menu. 2. Home page. 3. Player index and links. 4. The tried list. 5. Tests, README, ROADMAP, share card text, `look.py` (menus open on phone and computer, a player followed from page to page). 6. Merge main when 100, 102, 103 and the refresh are in, then checks, pictures, merge, live comparison.

The weekly refresh must rebuild the six results and the index when their data changes: agree the hook with `claude/weekly-refresh` once it is in main.

## Added when they landed

- **The Ground Report** (`grounds/`): one row in `PAGES` under Matches ("How does this ground really play?"), one in `NEXT`.
- **The Bowling Plan** was tried and not published, so it goes in `data/tried.json` and has no card.
