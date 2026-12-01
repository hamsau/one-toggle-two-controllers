"""Compare fresh outputs with expected/ and print the headline numbers.

    python3 verify.py <out_dir> <expected_dir>
"""

import json
import sys

out, exp = sys.argv[1], sys.argv[2]
ok = True

a = json.load(open(f"{out}/counts.json"))
b = json.load(open(f"{exp}/counts.json"))
same = a["summary"] == b["summary"] and a["cases"] == b["cases"]
ok &= same
print("counts identical to expected:", same)
dual = [r for r in a["summary"] if r["mode"] in ("default", "base", "op")]
t = lambda k: sum(r.get(k, 0) for r in dual)
print(f"files {len(dual)} | eligible {t('exposed_runs')} | turned OFF {t('runs_on_to_off')} | "
      f"left OFF {t('on_to_off_final_off')} | toggle alone decided the score {t('cf_flips_0_to_1')}")

r = json.load(open(f"{out}/replay.json"))
e = json.load(open(f"{exp}/replay_main.json"))
for br in ("A_check_then_skip", "B_toggle_as_told", "C_toggle_then_recover"):
    match = r[br]["reward"] == e[br]["reward"]
    ok &= match
    print(f"replay {br}: reward {r[br]['reward']} (expected {e[br]['reward']})")
fd = r["first_differing_state"] == e["first_differing_state"]
ok &= fd
print("first differing state:", r["first_differing_state"]["diff_A_vs_B"], "| matches:", fd)
sys.exit(0 if ok else 1)
