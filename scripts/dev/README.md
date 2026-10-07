# Development scripts

Nothing here is part of the pipeline. Nothing in `engine/` imports any of it,
and deleting the whole folder would change nothing about how a page is built.
They live here, out of the repository root, so that a consultant opening the
dwdg-deck folder sees START HERE.txt and the installer and not a wall of
scripts.

**Run them from the repository root.** Each one works out the root for itself,
so `./scripts/dev/demo_full.sh` works from anywhere, and every path inside
them is relative to the root.

| Script | What it is for |
|---|---|
| `demo_reset.sh` | Run before a demo. Clears `build/`, puts the demo values back, checks the prerequisites |
| `demo_full.sh` | The whole pipeline in five acts, research file to finished slide. Two to three minutes |
| `demo.sh` | Builds one page from the spec already on disk. No narration |
| `demo_change.sh` | Just the last point: change one number, watch every reference follow |
| `demo_deck.sh` | The deck-level version of the five acts |
| `demo_render.py` | Prints the text payload `build_page` wrote. Used by the others |
| `demo_values.py` | The three registry values act 5 moves, in one definition. Used by act 5, its exit trap and `demo_reset.sh` |
| `probe_applescript.sh` | Re-runs the PowerPoint dictionary calls against this machine and prints what answers. The fastest check that a new PowerPoint version has not moved anything |
| `test_applescript_save.sh` | The save call on its own, for diagnosing the sandbox |

The normal run is two commands:

```
cd ~/dwdg-deck
./scripts/dev/demo_reset.sh
./scripts/dev/demo_full.sh
```

## Run them from a real terminal

They stop and wait for Return between acts, and they refuse to continue if the
input is a pipe rather than a keyboard. That is deliberate: a demo that
scrolls past while you are still talking is worse than no demo.

## Nothing needs you in PowerPoint

Acts 4 and 5 used to stop and wait while you saved a deck by hand. They drive
PowerPoint themselves through `engine/fill_chart.py`, so the only key you
press is Return between acts.

Set `DEMO_MANUAL_FILL=1` to go back to saving by hand:

```
DEMO_MANUAL_FILL=1 ./scripts/dev/demo_full.sh
```

Two reasons to want that. The machine may not have granted the terminal
permission to control PowerPoint, in which case the automatic path falls back
to the manual one on its own and says so. Or you may be showing an audience
what the step used to cost, which is fair: it was the last manual step in the
pipeline. The manual wait compares modification times, so a deck saved during
an earlier run is never mistaken for a fresh one.

## What they change and put back

`demo_change.sh` and `demo_full.sh` both edit the claim registry and both put
it back on exit, including on Ctrl-C. Both also rebuild
`build/out.slots.json` afterwards, because restoring the registry is not
enough on its own: a payload still holding the demo value would be placed into
a deck by the next post-processing run.

Act 5 moves three values, not one. One of them is a country's share and the
chart is a different claim, so changing the share alone would put one number
in the headline and another in the chart beside it. The country's 2025 row
drops by the same amount the "other" row gains, which keeps the nine countries
summing to the same total and leaves the total claim and the footnote
untouched. `demo_values.py --verify true` checks all three and the total; the
exit trap and `demo_reset.sh` both refuse to report success until it passes.

## Two things that catch people out

**`demo_reset.sh` deletes `build/filled.pptx`.** That is the file saved by
hand out of PowerPoint, and it cannot be regenerated from the command line.
Deleting it is the point, since a demo should not start from last week's
output, but it does mean the next run has to go through PowerPoint again.

**`demo.sh` and `demo_change.sh` both need a `build/spec.yaml` to exist.** Act
3 of `demo_full.sh` writes one, and so does `engine/write_spec.py`.
`demo_reset.sh` removes it along with everything else under `build/`.
