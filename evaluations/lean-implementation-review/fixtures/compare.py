"""usage: python3 compare.py <oracle output of wasteful> <oracle output of lean>

Fails if any scenario's response or error differs; prints call counts, which may differ.
"""
import json
import sys

wasteful, lean = (json.load(open(p)) for p in sys.argv[1:3])
assert wasteful.keys() == lean.keys(), "scenario lists differ"
diff = [k for k in wasteful if wasteful[k]["out"] != lean[k]["out"]]
for k in wasteful:
    print(f"{k:24} calls wasteful={wasteful[k]['calls']} lean={lean[k]['calls']}")
if diff:
    sys.exit(f"behaviour differs in: {', '.join(diff)}")
print(f"behaviour identical in all {len(wasteful)} scenarios")
