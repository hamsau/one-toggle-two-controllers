"""Download the public tau2-bench leaderboard telecom result files used in the
count, and verify each against its recorded SHA-256.

    python3 download_public_runs.py ../data/public_runs.tsv public_runs/

Files are served from the public leaderboard bucket; some are stored gzip
encoded, so the response is decompressed before hashing. Local file names are
<submission>__<basename>, which is what count_public_runs.py reports as
`source`.
"""

import gzip
import hashlib
import os
import sys
import urllib.request

BUCKET = "https://sierra-tau-bench-public.s3.us-west-2.amazonaws.com/"


def main(tsv, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    bad = 0
    for line in open(tsv):
        if not line.strip() or line.startswith("#"):
            continue
        key, size, sha = line.rstrip("\n").split("\t")
        local = os.path.join(out_dir, key.split("/")[1] + "__" + os.path.basename(key))
        if not (os.path.exists(local) and hashlib.sha256(open(local, "rb").read()).hexdigest() == sha):
            req = urllib.request.Request(BUCKET + key, headers={"Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=600) as r:
                body = r.read()
                if r.headers.get("Content-Encoding") == "gzip" or body[:2] == b"\x1f\x8b":
                    body = gzip.decompress(body)
            open(local, "wb").write(body)
        got = hashlib.sha256(open(local, "rb").read()).hexdigest()
        ok = got == sha and os.path.getsize(local) == int(size)
        bad += not ok
        print(("ok  " if ok else "BAD ") + os.path.basename(local))
    if bad:
        sys.exit(f"{bad} file(s) failed verification")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
