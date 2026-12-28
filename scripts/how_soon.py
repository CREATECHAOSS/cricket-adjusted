"""How soon can you tell? What a man's first 5, 10, 20 and 50 innings or spells say about the rest of his career.

    python scripts/heavy.py scripts/wins_data.py              # first: .refresh/wins, every man's match since 1877
    python scripts/heavy.py --need 1 scripts/how_soon.py dev  # building careers only
    ... how_soon.py final                                     # later careers. Looked at ONCE

THE RULES, written on 28 December 2026 before any model was fitted.

Question. After his first k innings (or spells), k = 5, 10, 20, 50: what will he do in the rest of his career, and how will he end up?
Formats. Tests and ODIs between full members, T20Is as wins_data.py files them, and the IPL. Other T20 leagues are left out: their files begin
in the middle of many careers, so a first innings on file isn't a debut.
Numbers. Batters: average and strike rate. Bowlers: average and runs an over. Each is divided by what was usual in that format over the matches
just before, so eras compare. Test strike rates are left out (balls faced are missing for most Tests before 1970): 15 numbers in all.
Who. At k he has batted at 7.5 or higher on average, or bowled 10, 5 or 2 overs a spell on average (Tests, ODIs, T20s).

Building careers: Tests and ODIs, matches up to the end of 2005. T20Is and IPL, matches up to the end of 2014.
Verdict careers: first match in 2006 or later (T20s 2015 or later), up to the last match on file. Everything the model knows comes from the building years.

The trap. Men who start badly are dropped, so those left after 50 innings started well, partly by luck, and their later average is not a fair sample of
anybody's. So the model is fitted on every innings of every man, the one-Test men too, always forecasting the next innings from those before it. Who gets
that innings was decided by what came before, which the model has seen. Nothing is ever fitted only on men who lasted.

The verdict for each number, on men who played at least 10 more:
1. Its typical miss (the mean of absolute misses, in each man's rest-of-career number) is smaller than both (a) his number so far and (b) the usual
   rest-of-career number for earlier men of his role who got as far as k. All four k together, resampling men: 99% range of both leads above nothing.
2. At no k is the miss more than 2% bigger than the better of the two.
3. Honest ranges: the 80% range holds 72% to 88% of men over all k, and 68% to 92% at every k with 40 men or more; the 50% range holds 42% to 58%.
A k with fewer than 40 men is shown as not judged and counts only in the total.
Also reported, not needed to pass: a rival that pulls everyone towards his role by one amount per k, learnt from building careers.

How he ends up, for each format and each of batting and bowling: gone (fewer than 50 innings or spells), regular (50 or more) or great (50 or more, and a
number among the best 15% of building men with 50). Batting is judged by average in Tests, and by average times strike rate in the shorter formats;
bowling by average, and by average times runs an over. Judged on verdict careers that began at least 8 years before the end, at k = 5, 10 and 20:
4. The three-way log-loss beats the share of earlier men at the same k and format who ended each way: 99% range of the lead above nothing.
5. Said and happened differ by no more than 6 points for each ending, and the 99% range of each miss includes nothing.

The page needs the average to pass for Test batters and at least 8 of the 15 numbers to pass. Numbers and endings that fail are named on the page as
failures, and no forecast is shown for them. Otherwise there is no page and this is written up as a failure.
Changes after this line go in CHANGES.
"""
CHANGES = []
