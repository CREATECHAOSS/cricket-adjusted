"""The Unluckiest Cricketers: right man, wrong team. Who gave most and won least, and who won most for the least? After wins.py; weekly.

THE RULE, written on 29 December 2026 before any name was looked at.
Nothing here is a new rating. What a man GAVE in a match is Match Winners' figure (scripts/wins.py): how much more likely his side was to win with what he did than
with what a stand-in usually does, batting and bowling together. His WORTH is that per match. His WINNING SHARE is wins plus half his draws and ties, over his
matches with a result or a draw. Men's Tests, ODIs and T20Is between full members, each format apart.
1. WHAT MEN LIKE HIM WIN. A straight line, one a format, of winning share on worth, over everyone with enough matches (40 Tests, 80 ODIs, 40 T20Is), each man counting by
   his matches. GAP: his share less the line's share for his worth. The range on it is the middle 90% when his own matches are dealt again 2,000 times, worth and share together.
2. UNLUCKIEST. The top quarter by worth of the men with enough matches, ranked by the end of the range nearest to no gap: the shortfall we can be surest of. LUCKIEST. The bottom
   quarter by worth, ranked the same way on the other side.
3. HOW MANY CHANCE WOULD MAKE. Keep each man's matches and draws, and let every other match be won by a coin weighted so that the share expected is the line's. How many of
   that quarter would then fall at least as far short as .10 and .15? Set beside how many did. If far more did, it isn't match luck: it's the side a man was born to.
4. BEST IN DEFEAT. The single matches a side lost in which one man gave most, by format.
5. NEVER A WORLD CHAMPION. Over all three formats together, the men who gave most and (a) played in an ODI or T20 World Cup, (b) were never in the eleven for a match of a
   World Cup, T20 World Cup or Test Championship final that their side went on to win, and (c) never played in that format for a side while it held that title.
6. WEAK SIDES. The men who gave most over a whole career in a format, with enough matches, whose winning share was under .40.
WORDS. We never say what would have happened without him or for another side: scripts/without.py tried, and failed. "Unlucky" means only that he won less often than men who
gave as much. A side is made of its men, so a poor side may be why his figures stand out; that is said on the page.
unlucky_check.py works every figure and sentence on the page out again by its own road.

    python scripts/heavy.py --need 1 scripts/unlucky.py      # .refresh/wins -> data/unlucky/page.json, men.json
"""
