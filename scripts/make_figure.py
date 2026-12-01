"""Build the figure: what can happen (replay) vs how often it happened (public runs),
one square per eligible run.

Inputs:  counts.json (from count_public_runs.py)
Output:  figure.html, a self-contained interactive figure (light/dark, hover,
         table view) for assets/html/<post>/ in the ICLR blogpost template.

    python3 make_figure.py counts.json figure.html
"""

import html
import json
import sys

DUAL = ("default", "base", "op")


def load(path):
    d = json.load(open(path))
    dual = [r for r in d["summary"] if r["mode"] in DUAL]
    tot = lambda k: sum(r.get(k, 0) for r in dual)
    eligible, toggled = tot("exposed_runs"), tot("runs_on_to_off")
    left_off, decisive = tot("on_to_off_final_off"), tot("cf_flips_0_to_1")
    runs = []
    for c in d["cases"]:
        if c["mode"] in DUAL and not c["final_phone_roaming"]:
            src = c["source"]
            agent = c["agent"].split("/")[-1].split("-2025")[0]
            if "gpt-5-2-none" in src:
                agent += " (reasoning none)"
            runs.append({
                "agent": agent,
                "user": c["user_sim"].split("-2025")[0],
                "policy": "workflow" if c["domain"].endswith("workflow") else "manual",
                "mode": c["mode"],
                "issues": len(c["task_id"].split("|")),
                "trial": c["trial"],
                "cf": c["cf_reward_without_off_toggles"],
                "decisive": bool(c["flip"]),
            })
    runs.sort(key=lambda r: (not r["decisive"], r["agent"]))
    assert len(runs) == left_off and sum(r["decisive"] for r in runs) == decisive
    return dict(eligible=eligible, toggled=toggled, left_off=left_off,
                decisive=decisive, runs=runs, files=len(dual))


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>What can happen vs how often it happened</title>
<style>
.viz-root {
  color-scheme: light;
  --surface-1: #ffffff; --text-primary: #191919; --text-secondary: #666666;
  --grid: #e7e7e7; --axis: #c2c2c2; --unit-none: #e3e3e3;
  --s1: #84b9f3; --s2: #257de0; --s3: #0f4a96;
  --ring: #191919;
}
@media (prefers-color-scheme: dark) {
  :root:where(:not([data-theme="light"])) .viz-root {
    color-scheme: dark;
    --surface-1: #191919; --text-primary: #efefef; --text-secondary: #9c9c9c;
    --grid: #303030; --axis: #474747; --unit-none: #2f2f2f;
    --s1: #1757ac; --s2: #338ced; --s3: #9dc8f7;
    --ring: #efefef;
  }
}
:root[data-theme="dark"] .viz-root {
  color-scheme: dark;
  --surface-1: #191919; --text-primary: #efefef; --text-secondary: #9c9c9c;
  --grid: #303030; --axis: #474747; --unit-none: #2f2f2f;
  --s1: #1757ac; --s2: #338ced; --s3: #9dc8f7; --ring: #efefef;
}
html, body { margin: 0; background: transparent; }
.viz-root { background: var(--surface-1); color: var(--text-primary);
  font: 13px/1.4 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  padding: 12px 8px; position: relative; }
svg { display: block; width: 100%; height: auto; }
.h { font-size: 14px; font-weight: 600; fill: var(--text-primary); }
.sub { font-size: 12px; fill: var(--text-secondary); }
.t { font-size: 12.5px; fill: var(--text-primary); }
.tb { font-size: 12.5px; font-weight: 600; fill: var(--text-primary); }
.ts { font-size: 11.5px; fill: var(--text-secondary); }
.rule { stroke: var(--grid); stroke-width: 1; }
.lead { stroke: var(--text-secondary); stroke-width: 1; fill: none; }
.u0 { fill: var(--unit-none); } .u1 { fill: var(--s1); } .u2 { fill: var(--s2); } .u3 { fill: var(--s3); }
.ring { fill: none; stroke: var(--ring); stroke-width: 1.5; }
.accent { fill: var(--s3); }
.chip { fill: none; stroke: var(--axis); stroke-width: 1; }
#tip { position: absolute; pointer-events: none; display: none; max-width: 260px;
  background: var(--surface-1); color: var(--text-primary); border: 1px solid var(--axis);
  border-radius: 6px; padding: 6px 8px; font-size: 12px; box-shadow: 0 2px 8px rgba(0,0,0,.15); }
#tip b { font-weight: 600; }
details { margin-top: 6px; font-size: 12px; color: var(--text-secondary); }
table { border-collapse: collapse; margin-top: 6px; color: var(--text-primary); }
th, td { border-bottom: 1px solid var(--grid); padding: 3px 8px; text-align: left; font-weight: 400; }
th { color: var(--text-secondary); }
td.n { text-align: right; font-variant-numeric: tabular-nums; }
</style>
</head>
<body>
<div class="viz-root" id="root">
<svg viewBox="0 0 980 450" role="img" aria-labelledby="ttl desc">
<title id="ttl">What can happen versus how often it happened</title>
<desc id="desc">Left: a deterministic replay of one tau2-bench telecom task with identical agent actions, where a user toggling roaming that was already on drops the score from 1 to 0. Right: __ELIG__ eligible released runs, one square per run; __TOG__ turned roaming off, __LEFT__ left it off, and in __DEC__ the toggle alone decided the score.</desc>

<!-- Panel A: what can happen -->
<text class="h" x="8" y="18">What can happen</text>
<text class="sub" x="8" y="36">One task, deterministic replay. Agent actions identical in all three rows.</text>
<text class="ts" x="8" y="66">User action after the agent enables</text>
<text class="ts" x="8" y="80">roaming on the line</text>
<text class="ts" x="262" y="80">Phone roaming</text>
<text class="ts" x="362" y="80">Speed test</text>
<text class="ts" x="446" y="80">Score</text>
<line class="rule" x1="8" x2="480" y1="90" y2="90"/>
__ROWS__
<text class="ts" x="8" y="292">Start state: phone roaming ON, line roaming OFF, user abroad.</text>
<text class="ts" x="8" y="308">Policy text: "use toggle_roaming() to ensure Data Roaming is ON".</text>
<text class="ts" x="8" y="324">The toggle is not idempotent. First differing state: phone roaming, step 4.</text>
<text class="ts" x="8" y="340">The status bar still reads "Excellent | 5G | Data Enabled" in row B.</text>

<line class="rule" x1="502" x2="502" y1="4" y2="444"/>

<!-- Panel B: how often it happened -->
<text class="h" x="522" y="18">How often it happened</text>
<text class="sub" x="522" y="36">__ELIG__ eligible released runs. One square per run.</text>
<g id="grid" transform="translate(522,74)">__UNITS__</g>
__LABELS__
__LEGEND__
<text class="ts" x="522" y="424">Eligible: runs with a simulated user on tasks that start with phone roaming ON</text>
<text class="ts" x="522" y="440">and line roaming OFF. __FILES__ result files, 2025 to 2026, 114-task set.</text>
</svg>
<div id="tip" role="tooltip"></div>
<details>
<summary>Table view</summary>
<table>
<tr><th>Stage</th><th>Runs</th><th>Share of eligible</th></tr>
__STAGE_ROWS__
</table>
<table>
<tr><th>Run left OFF</th><th>User simulator</th><th>Policy</th><th>Mode</th><th>Issues</th><th>Trial</th><th>Score without toggles</th><th>Toggle decisive</th></tr>
__RUN_ROWS__
</table>
</details>
</div>
<script>
(function () {
  var D = __DATA__;
  var COLS = __COLS__, CELL = __CELL__, GAP = __GAP__;
  var grid = document.getElementById("grid"), tip = document.getElementById("tip"),
      root = document.getElementById("root"), svg = grid.ownerSVGElement;
  function stageOf(i) {
    if (i < D.left_off) return { k: "run", r: D.runs[i] };
    if (i < D.toggled) return { k: "recovered" };
    if (i < D.eligible) return { k: "none" };
    return null;
  }
  function pct(n) { return (100 * n / D.eligible).toFixed(n < 20 ? 2 : 1) + "%"; }
  function text(s) {
    if (s.k === "run") {
      var r = s.r;
      return "<b>" + (r.decisive ? "Toggle alone decided the score" : "Left OFF, other failures too") +
        "</b><br>Agent: " + r.agent + "<br>User simulator: " + r.user +
        "<br>Policy: " + r.policy + ", mode " + r.mode + ", " + r.issues + " issues, trial " + r.trial +
        "<br>Recorded score 0; score with toggles removed " + r.cf;
    }
    if (s.k === "recovered") return "<b>Toggled OFF, then back ON</b><br>" +
      (D.toggled - D.left_off).toLocaleString("en-US") + " runs (" + pct(D.toggled - D.left_off) + ")";
    return "<b>Never turned roaming OFF</b><br>" + (D.eligible - D.toggled).toLocaleString("en-US") + " runs (" +
      pct(D.eligible - D.toggled) + ")";
  }
  svg.addEventListener("mousemove", function (e) {
    var pt = svg.createSVGPoint(); pt.x = e.clientX; pt.y = e.clientY;
    var p = pt.matrixTransform(grid.getScreenCTM().inverse());
    var c = Math.floor(p.x / (CELL + GAP)), row = Math.floor(p.y / (CELL + GAP));
    var s = (c >= 0 && c < COLS && row >= 0) ? stageOf(row * COLS + c) : null;
    if (!s) { tip.style.display = "none"; return; }
    tip.innerHTML = text(s); tip.style.display = "block";
    var b = root.getBoundingClientRect(), x = e.clientX - b.left + 12, y = e.clientY - b.top + 12;
    if (x + 270 > b.width) x = e.clientX - b.left - 272;
    tip.style.left = x + "px"; tip.style.top = y + "px";
  });
  svg.addEventListener("mouseleave", function () { tip.style.display = "none"; });
})();
</script>
</body>
</html>
"""


def build(data):
    COLS, CELL, GAP = 60, 6, 1.5
    step = CELL + GAP
    # Panel A rows
    rows_spec = [
        ("A", "Reads status, does not toggle", "ON", "Excellent", "1.0", "✓", False),
        ("B", "Toggles, as the policy says", "OFF", "Fails", "0.0", "✗", True),
        ("C", "Toggles, reads status, toggles back", "OFF, then ON", "Excellent", "1.0", "✓", False),
    ]
    rows = []
    for i, (lab, act, roam, speed, score, mark, hi) in enumerate(rows_spec):
        y = 120 + i * 52
        if hi:
            rows.append(f'<rect class="accent" x="8" y="{y-17}" width="4" height="40" rx="2"/>')
        rows.append(f'<text class="tb" x="20" y="{y}">{lab}</text>')
        rows.append(f'<text class="t" x="38" y="{y}">{html.escape(act)}</text>')
        rows.append(f'<text class="{"tb" if hi else "t"}" x="262" y="{y}">{roam}</text>')
        rows.append(f'<text class="t" x="362" y="{y}">{speed}</text>')
        rows.append(f'<text class="tb" x="446" y="{y}">{mark} {score}</text>')
        rows.append(f'<line class="rule" x1="8" x2="480" y1="{y+22}" y2="{y+22}"/>')
    rows.append('<text class="ts" x="20" y="268">Row B is the event the outlined squares count on the right.</text>')

    # Panel B units
    units = []
    n_total = data["eligible"]
    for i in range(n_total):
        r, c = divmod(i, COLS)
        if i < data["left_off"]:
            cls = "u3" if data["runs"][i]["decisive"] else "u2"
        elif i < data["toggled"]:
            cls = "u1"
        else:
            cls = "u0"
        units.append(f'<rect class="{cls}" x="{c*step:.1f}" y="{r*step:.1f}" '
                     f'width="{CELL}" height="{CELL}" rx="1"/>')
    # secondary encoding for the decisive runs: one outline around the group
    units.append(f'<rect class="ring" x="-2" y="-2" width="{data["decisive"]*step - GAP + 4:.1f}" '
                 f'height="{CELL+4}" rx="2"/>')
    rows_used = -(-n_total // COLS)
    grid_h = rows_used * step

    # Direct labels to the right of the grid's first row, with leader lines
    gx, gy = 522, 74
    gw = COLS * step
    lab = []
    # decisive: first 5 cells of row 0
    x5 = gx + data["decisive"] * step / 2
    lab.append(f'<path class="lead" d="M{x5:.1f},{gy-3} L{x5:.1f},{gy-10} L{x5+12:.1f},{gy-10}"/>')
    lab.append(f'<text class="tb" x="{x5+16:.1f}" y="{gy-6}">{data["decisive"]} runs where the toggle '
               f'alone decided the score ({100*data["decisive"]/n_total:.2f}%)</text>')
    legend_y = gy + grid_h + 22
    leg = []
    items = [
        ("u3", f'{data["decisive"]} toggle alone decided the score (ringed)'),
        ("u2", f'{data["left_off"]} left roaming OFF at the end'),
        ("u1", f'{data["toggled"]} turned roaming OFF at some point'),
        ("u0", f'{n_total - data["toggled"]:,} never turned it OFF'),
    ]
    for k, (cls, txt) in enumerate(items):
        x, y = gx, legend_y + k * 19
        leg.append(f'<rect class="{cls}" x="{x}" y="{y-9}" width="10" height="10" rx="2"/>')
        if cls == "u3":
            leg.append(f'<rect class="ring" x="{x-1.5}" y="{y-10.5}" width="13" height="13" rx="2.5"/>')
        leg.append(f'<text class="t" x="{x+16}" y="{y}">{txt}</text>')
    leg.append(f'<text class="ts" x="{gx}" y="{legend_y+4*19+4}">Nested counts: the {data["decisive"]} are among the '
               f'{data["left_off"]}, which are among the {data["toggled"]}.</text>')

    stage_rows = "".join(
        f'<tr><td>{n}</td><td class="n">{v:,}</td><td class="n">{100*v/n_total:.2f}%</td></tr>'
        for n, v in [("Eligible runs", n_total), ("Turned roaming OFF at some point", data["toggled"]),
                     ("Left roaming OFF at the end", data["left_off"]),
                     ("Toggle alone decided the score", data["decisive"])])
    run_rows = "".join(
        f'<tr><td>{html.escape(r["agent"])}</td><td>{html.escape(r["user"])}</td><td>{r["policy"]}</td>'
        f'<td>{r["mode"]}</td><td class="n">{r["issues"]}</td><td class="n">{r["trial"]}</td>'
        f'<td class="n">{r["cf"]}</td><td>{"yes" if r["decisive"] else "no"}</td></tr>'
        for r in data["runs"])
    out = TEMPLATE
    for k, v in {
        "__ROWS__": "\n".join(rows), "__UNITS__": "".join(units),
        "__LABELS__": "\n".join(lab), "__LEGEND__": "\n".join(leg),
        "__STAGE_ROWS__": stage_rows, "__RUN_ROWS__": run_rows,
        "__DATA__": json.dumps(data), "__COLS__": str(COLS), "__CELL__": str(CELL),
        "__GAP__": str(GAP), "__ELIG__": f'{n_total:,}', "__TOG__": str(data["toggled"]),
        "__LEFT__": str(data["left_off"]), "__DEC__": str(data["decisive"]),
        "__FILES__": str(data["files"]),
    }.items():
        out = out.replace(k, v)
    return out


if __name__ == "__main__":
    data = load(sys.argv[1])
    open(sys.argv[2], "w").write(build(data))
    print({k: data[k] for k in ("eligible", "toggled", "left_off", "decisive", "files")})
