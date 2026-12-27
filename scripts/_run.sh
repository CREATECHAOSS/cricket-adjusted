# two formats at once; prints totals only
python scripts/careers_test.py test dev $@ > $TEMP/a_$$.txt 2>&1 & python scripts/careers_test.py odi dev $@ > $TEMP/b_$$.txt 2>&1; wait
echo "== $@"; cat $TEMP/a_$$.txt $TEMP/b_$$.txt | grep -E "model|matches|Error" | cut -c1-108 | grep -v "ALL.*(usual|share|alike)"
