"""The Belt: a boxing title for cricket. Who holds it in Tests, ODIs and T20Is, and every hand it has passed through.

THE RULE, written on 29 December 2026 before anything was counted for the page.
1. Whoever won the first match of a format took its belt: 15 March 1877 (Tests), 5 January 1971 (ODIs), 17 February 2005 (T20Is).
2. When the holder loses, the winner takes the belt. Nothing else moves it. A draw, a tie or no result keeps it.
   A tie stays a tie when a Super Over, a bowl-out or a count of boundaries picked who went through, because that is how the record books have it.
   A match awarded to one side (The Oval, 2006) is a win for that side. Wins by a rain rule are wins.
3. A match counts from the day it ends. Matches that end on the same day are taken in the order of their official numbers.
   Two matches at once (England did it in 1930): the holder is whoever holds it when each ends.
4. Men's official matches, any country. World XIs, Asia XI and Africa XI are out: their matches don't count for either side.
5. Every official match has a number, so what is missing from our files is known exactly. A missing match that can be found elsewhere, by its number,
   goes in data/belt/added.json with where it was read. One that can't is reported beside the reigns it could change.
"Smallest side": fewest wins in the format before the day it took the belt. "Biggest surprise": the winner that had met the holder most often in that
format without ever beating it. Both are counts, not ratings.
belt_check.py is a second program, written apart from this one, that has to agree on every reign.

    python scripts/belt.py            # data/belt/page.json; a few seconds, weekly
"""
