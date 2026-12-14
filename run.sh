#!/bin/bash
# Regenerate output.txt: bash run.sh > output.txt
# Warning: drops and recreates schema a11 in $A11_DB. Use a database made for this test.
cd "$(dirname "$0")" || exit 1
export PYTHONDONTWRITEBYTECODE=1
: "${A11_DB:?set A11_DB to a database made for this test}"
python3 show.py
echo
python3 -m pytest -q -p no:cacheprovider -rA test_reproduce.py 2>&1 \
  | grep -E "^(PASSED|FAILED|ERROR|E  )|passed|failed|error" \
  | sed -E 's/ in [0-9.]+s/ in <t>s/'
