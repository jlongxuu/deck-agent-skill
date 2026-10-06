# Setup and run

Everything you need to do once, then everything you do each time.

This is the operator's manual: install it, configure it, run it, fix it when it
stops. For why it is built the way it is, read README.md.

| | |
|---|---|
| Section 1 | install, once |
| Section 2 | build a page, each time |
| Section 3 | editing house style |
| Section 4 | reviewing extracted claims |
| Section 5 | when something goes wrong |
| Section 6 | the demo scripts |
| Section 7 | how the PowerPoint step works |

---

## 1. Install, once

### 1.1 Unpack

Download `dwdg-deck-phase3.tar.gz`, then in Terminal:

```
cd ~/Downloads
tar xzf dwdg-deck-phase3.tar.gz
```

That creates `~/dwdg-deck`. NEVER place the project under ~/Downloads - macOS TCC blocks app-spawned subprocesses there (broke the MCP layer, 2026-09-09), cleanup tools empty it, and backups often exclude it.

If you already have a `dwdg-deck` folder from an earlier phase, rename the old
one first so nothing is lost:

```
cd ~/Downloads
mv dwdg-deck dwdg-deck-old
tar xzf dwdg-deck-phase3.tar.gz
```

### 1.2 Put the template back, then split it

The tarball does not carry the template, so copy yours in:

```
cp ~/dwdg-deck-old/brand/dwdg/master_all_layouts.pptx \
   ~/dwdg-deck/brand/dwdg/
```

If you kept it somewhere else, copy from there. The path it has to end up at is
`~/dwdg-deck/brand/dwdg/master_all_layouts.pptx`.

Then generate the per-layout files:

```
cd ~/dwdg-deck
python3 engine/split_layouts.py
```

That writes one single-slide .pptx per layout into `brand/dwdg/layouts/` and
checks each one against the page it came from. Those files are generated, so
they are not in the tarball and not in git; **never edit one directly**, since
the next split overwrites it. Edit the page in `master_all_layouts.pptx` and
run the split again.

The reason for the split is decision D3: the .ppttc `template` field names a
file and cannot select a slide inside it, so each layout needs a file of its
own. Keeping one master by hand and generating the rest means a brand change is
made once.

### 1.3 Install the Python packages

```
cd ~/dwdg-deck
pip3 install -r requirements.txt
```

If pip refuses with `externally-managed-environment`:

```
pip3 install --break-system-packages -r requirements.txt
```

### 1.4 Put your API key in

```
cd ~/dwdg-deck
cp .env.example .env
open -e .env
```

TextEdit opens. Replace `sk-ant-...` with your real key so the line reads:

```
ANTHROPIC_API_KEY=sk-ant-api03-your-actual-key-here
```

Save and close.

`.env` is already in `.gitignore`, so the key will not be committed if this
folder ever becomes a git repo.

If you would rather not keep a file, export it in each terminal session
instead. The code checks the environment variable first:

```
export ANTHROPIC_API_KEY=sk-ant-api03-your-actual-key-here
```

### 1.5 Check the install

```
cd ~/dwdg-deck
python3 -c "
import sys; sys.path.insert(0,'.')
from engine.research import load_registry
from engine.style import load_style_rules
from engine.llm import load_api_key, load_profile
print('claims  ', len(load_registry('claims/bcm')))
print('rules   ', len(load_style_rules('config/style_rules.md')))
print('model   ', load_profile('filler').model)
print('api key ', 'found' if load_api_key() else 'missing')
print('master  ', __import__('pathlib').Path('brand/dwdg/master_all_layouts.pptx').exists())
print('layouts ', len(list(__import__('pathlib').Path('brand/dwdg/layouts').glob('*.pptx'))))
"
```

Expected:

```
claims   81
rules    9
model    claude-opus-5
api key  found
master   True
layouts  1
```

Any line that disagrees points at the step above it.

The `model` line is the resolved id for the `filler` role, not what
`config/profiles.yaml` says. That file names a tier (`opus`), and
`engine/llm.py` maps it to the current id. So this line changes when the alias
is repointed, and that is expected.

---

## 2. Build a page, each time

Two commands. The old four are still there, in section 2.6, for when the
machine cannot drive PowerPoint.

### 2.0 What changed since this guide was first written (2026-08-30)

- write_spec is thesis-first: give `--thesis "one sentence"`, or omit it
  and pick from the printed candidates (data gaps land in
  build/data_gaps.md). The chart claim is chosen for the thesis, the
  title is written before the body, and the filler is told the title.
- Chartless layouts (most of the 16) build without PowerPoint at all:
  build_page copies the template and postprocess fills it.
- think-cell chart frames are hand-maintained (section 5.1c and
  revision_01 section 22): never move them with scripts; rebuild
  instructions per layout are in docs/build_sheets_batch4.md.
- After any fill, `qa/qa_pptx.py final.pptx --ppttc the.ppttc` proves
  the chart data was actually applied.

### 2.1 Let the model write the spec

```
cd ~/dwdg-deck
python3 engine/write_spec.py \
    --claims claims/bcm \
    --layout stacked_column_with_insights \
    --genre proposal \
    --use c213,c215,c218,c201 \
    -o build/spec.yaml
```

`--use` is the list of claim ids this page may draw on. The model picks from
those and may not reach for others.

Open `build/spec.yaml` and read it. This is where you edit wording, not
PowerPoint. Change a sentence, save, carry on.

### 2.2 Render, fill and finish

```
python3 engine/build_page.py build/spec.yaml \
    --claims claims/bcm \
    --mapping brand/dwdg/mapping.yaml \
    -o build/out.ppttc \
    --fill
```

Gates run first. If anything blocks, nothing is written and the reasons print.
Fix `build/spec.yaml` and run it again.

Then `--fill` does the rest by itself: it opens the .ppttc the way a
double-click does, waits for think-cell, saves the result through AppleScript,
and runs the text pass. You get `build/out.final.pptx` and nobody has to be in
front of PowerPoint. `--filled` and `--final` change where the two outputs go.

**You do not need to close the template first.** The .ppttc names a copy of
the template rather than the brand pack, so the template cannot be the file
think-cell writes into. That is what makes finding F9 unreachable rather than
merely avoided. The copy is deleted when the build finishes.

The first run on a machine may stop at the save. That is the sandbox, and
section 5.1 says what to click.

### 2.3 Check it, optional

```
python3 qa/qa_pptx.py build/out.final.pptx --reference build/out.filled.pptx \
    --expect-shapes "slot_title,slot_left_header,slot_right_header,slot_right_body,slot_footnote"
```

This must pass with no flags and no allowances. postprocess adds no shape and
removes none, so the think-cell fingerprint crosses it untouched.

### 2.4 What `--fill` needs

PowerPoint and think-cell on this machine, permission to control PowerPoint
(section 5.2), and a directory PowerPoint is allowed to write into
(section 5.1). It is off by default because a machine without those should get
a .ppttc and a message, not a failure.

### 2.5 The manual path

Leave `--fill` off and the build stops after the .ppttc, printing what to open.
Then:

```
open build/out.ppttc
```

PowerPoint opens a new deck with the chart filled and the text still showing
the template's placeholder copy. Save it as `build/filled.pptx`, then:

```
python3 engine/postprocess.py build/filled.pptx \
    --slots build/out.slots.json \
    -o build/final.pptx
```

One thing happens in that step that is not just text. Every generated run is
stamped `en-GB`, because the template inherits French on some paragraphs and
PowerPoint underlines English copy that inherits it. `--lang` changes it, on
either path.

---

## 3. Editing house style

`config/style_rules.md` holds the rules that ban dashes, negation contrasts,
summary openers and so on. Add a rule and both the model prompt and the gate
pick it up. No code change.

Two keys are worth knowing before you edit. `severity: block` refuses the page
and makes the model try again; `warn` reports and builds anyway. Use `warn`
only where routing around the rule would still improve the copy, because a
model reads a warning as optional and will find the cheapest way past it.
`scope` limits where a rule runs, and `scope: !notes` keeps it off the model's
own explanation, which is not slide copy. The file's own Format section carries
the full reasoning for both.

Copy an existing block and change it:

```markdown
## no-rhetorical-question

severity: block
match: regex
pattern: \?\s*$

why: Do not ask the reader a question. State the finding.

bad: So what does this mean for BCM?
good: BCM has two years before the pool bottoms.
```

Then check it parses and does what you meant:

```
cd ~/dwdg-deck
python3 -c "
import sys; sys.path.insert(0,'.')
from engine.style import load_style_rules
r = load_style_rules('config/style_rules.md')
print('rules:', len(r))
for hit in r.check('So what does this mean for BCM?'):
    print(' fires:', hit.rule, repr(hit.matched))
"
```

Run this after every edit. A broken regex raises here rather than halfway
through a build.

---

## 4. Reviewing extracted claims

```
python3 engine/review.py research/research_master.md --claims claims/bcm --out build/review.html
open build/review.html
```

Source text on the left, extracted claims on the right, source labels linked.
Green numbers are captured by a claim, orange ones are not, which is how you
spot something extraction left behind.

`research/research_master.md` has to be in the folder for this. It is not in the
tarball, so copy your own in.

---

## 5. When something goes wrong

### 5.1 Grant File Access, once per directory

PowerPoint is a sandboxed application. **The first time it saves into a given
directory, macOS raises a Grant File Access dialog**, and it will not write
until somebody answers it.

> A dialog appears naming the folder, with a **Select** button. Click
> **Select** to allow it.

The grant is remembered, so this is a once-per-directory cost rather than a
once-per-run one. Two directories come up in practice:

| Directory | When it prompts |
|---|---|
| `build/` | the first `--fill` run, or the first demo |
| `/private/tmp` | only if you run `probe_applescript.sh`, which saves there |

Both were observed prompting exactly once during testing and never again.

**The grant is per directory PATH, so keep PowerPoint on one flat
directory.** Established 2026-08-31 after the assembly experiments raised
a fresh dialog for every new subdirectory they created. The standing rule:
every file PowerPoint has to open or save - template copies, fill
targets, merge targets - lives flat in `build/pp_io/`, one grant for the
lifetime of the machine, with deck and page encoded in the FILENAME
(`bcm_rfp__p06.filled.pptx`), never in a subdirectory. Finished artefacts
are moved into `build/decks/<id>/` by Python afterwards, which does not
touch the sandbox. This applies to experiments too: anything that opens
PowerPoint works out of `build/pp_io/`, not out of a new folder.

Two things make this confusing when it happens. **The dialog can open behind
another window**, so a build that looks hung is often a build waiting for a
click nobody has seen. And **a denied save does not report an error**: the
AppleScript call returns success and no file arrives. That is why the build
checks for the file afterwards and reports `no-file` rather than trusting the
return value.

If you answer the dialog and rerun, the step completes normally.

### 5.1b Fill timeout that is really a quarantine denial (BT3)

**Symptom: `--fill` reports "cannot fill the chart (timeout): no new
presentation after 120s"** - looking exactly like think-cell being slow.
Observed 2026-08-28 on the first fill against a newly split template.

What actually happens: files written by sandboxed tooling can carry the
`com.apple.quarantine` extended attribute, and `resolve_template` used to
copy it along to `build/_template/`. PowerPoint's sandbox answers the first
.ppttc naming that quarantined path with a Grant File Access dialog - and
after the dialog is dismissed (or missed), it **denies silently on every
retry**, which surfaces as the timeout above. The two failures are
indistinguishable from the log alone.

Checks, in order:

1. Look at PowerPoint: a **Grant File Access** dialog in front means it is
   waiting for authorisation, not slow. (The fill also checks this now and
   says so - see the timeout message.)
2. `xattr build/_template/<layout>.pptx` - if `com.apple.quarantine` is
   listed, that is the cause. build_page strips it at copy time since
   2026-08-28; a stale copy from before can keep it.
3. The manual path always held: `open build/<page>.ppttc` by hand, then
   save the presentation think-cell creates. Use it to rescue a page while
   diagnosing.

### 5.1c A fill that "succeeds" with template placeholder data (CA1)

**Symptom: the fill completes, qa structure checks pass, but the chart
still shows the template's placeholder numbers.** Cause: the think-cell
chart FRAME was moved by tooling (raw XML edit, or AppleScript position
properties). think-cell silently stops applying ppttc data to that chart;
no error appears anywhere. Move tc chart frames only by hand in
PowerPoint (or let think-cell move them); headers and plain text boxes
are safe for tooling. Run `qa_pptx.py --ppttc <the .ppttc>` - the
chart-data-applied check exists precisely for this failure.

### 5.2 Automation permission, once per machine

Separately from the sandbox, the terminal needs permission to control
PowerPoint. If a call fails mentioning permission rather than a missing
application, open

    System Settings > Privacy and Security > Automation

and allow your terminal to control Microsoft PowerPoint, then run it again.

### 5.3 Everything else

| What you see | What it means |
|---|---|
| `ModuleNotFoundError: No module named 'yaml'` | step 1.3 not done |
| `no API key` | step 1.4 not done, or the `.env` line is misspelled |
| `The .ppttc file is bad. The template failed to load.` | the layout file is missing. Run `python3 engine/split_layouts.py`, and check step 1.2 put the master where it belongs |
| `no output written. Fix the blocks above` | a gate refused the page. The reasons are printed above the line |
| `role 'filler' failed after 3 attempts` | the model could not produce a draft that passes. The last problems print; usually a claim id in `--use` does not fit the layout |
| A split layout file changed unexpectedly | something edited it directly. It is generated: re-run `engine/split_layouts.py` and make the change in `master_all_layouts.pptx` |
| Red spelling underlines under correct English | step 2.4 was skipped, or `--lang` was set to something else |
| `tc_tagged changed` from `qa_pptx.py` | a think-cell shape went missing between the double-click and postprocess. Do not work around it, find what removed it |
| `cannot fill the chart (no-file)` | the sandbox refused the save without saying so. Section 5.1 |
| `--fill` appears to hang | a Grant File Access dialog is waiting behind another window. Section 5.1 |
| `cannot fill the chart (no-permission)` | the terminal may not control PowerPoint yet. Section 5.2 |
| `cannot fill the chart (no-app)` | PowerPoint did not answer on its bundle id. Check it launches by hand. Scripting is not disabled; addressing it by name is what fails on this machine |
| `cannot fill the chart (timeout)` | no new presentation appeared. think-cell may need longer, so raise `--timeout`. It can also mean think-cell wrote into a document that was already open |
| `cannot fill the chart (save-refused)` | PowerPoint rejected the save call itself. The message carries its error number |
| `demo.sh` stops with `build/spec.yaml not found` | run `demo_full.sh`, or `engine/write_spec.py` per step 2.1, first. See section 6.4 |

---

## 6. The demo scripts

Six scripts show the pipeline to someone who does not read code. None of them
is part of the pipeline, and nothing in `engine/` imports them. Deleting all
six would change nothing about how a page is built.

| Script | What it is for |
|---|---|
| `demo_reset.sh` | Run before a demo. Clears `build/`, puts c215 back to 0.30, checks the prerequisites |
| `demo_full.sh` | The whole pipeline in five acts, research file to finished slide. Two to three minutes |
| `demo.sh` | Builds one page from the spec already on disk. No narration |
| `demo_change.sh` | Just the last point: change one number, watch every reference follow |
| `demo_render.py` | Prints the text payload `build_page` wrote. Used by the other four |
| `demo_values.py` | The three registry values act 5 moves, in one definition. Used by act 5, its exit trap and `demo_reset.sh` |

The normal run is two commands:

```
cd ~/dwdg-deck
./demo_reset.sh
./demo_full.sh
```

### 6.1 Run them from a real terminal

They stop and wait for Enter between acts, and they refuse to continue if the
input is a pipe rather than a keyboard. That is deliberate: a demo that scrolls
past while you are still talking is worse than no demo.

### 6.2 Nothing needs you in PowerPoint

Acts 4 and 5 used to stop and wait while you saved a deck by hand. They now
drive PowerPoint themselves through `engine/fill_chart.py`, so the only key you
press is Enter between acts.

Set `DEMO_MANUAL_FILL=1` to go back to saving by hand:

```
DEMO_MANUAL_FILL=1 ./demo_full.sh
```

Two reasons to want that. The machine may not have granted the terminal
permission to control PowerPoint, in which case the automatic path falls back
to the manual one on its own and tells you. Or you may be showing an audience
what the step used to cost, which is a fair thing to demonstrate given it was
the last manual step in the pipeline.

The manual wait compares modification times, so a deck saved during an earlier
run is never mistaken for a fresh one.

### 6.3 What they change and put back

`demo_change.sh` and `demo_full.sh` both edit the claim registry and both put
it back on exit, including on Ctrl-C. Both also rebuild
`build/out.slots.json` afterwards, because the registry being restored is not
enough on its own: a payload still holding the demo value would be placed into
a deck by the next `postprocess` run.

Act 5 moves three values, not one. c215 is Germany's share and the chart is
c213, so changing the share alone puts 28 percent in the headline and leaves 30
percent in the chart beside it. Germany's 2025 row drops by the same amount the
Other EU row gains, which keeps the nine countries summing to 6.48 and leaves
c201 and the footnote untouched. `demo_values.py --verify true` checks all
three and the total; the exit trap and `demo_reset.sh` both refuse to report
success until it passes.

### 6.4 Two things that catch people out

**`demo_reset.sh` deletes `build/filled.pptx`.** That file is the one you saved
by hand out of PowerPoint, and it cannot be regenerated from the command line.
Deleting it is the point, since a demo should not start from last week's
output, but it does mean the next run has to double-click again.

**`demo.sh` and `demo_change.sh` both need a `build/spec.yaml` to exist.** Act
3 of `demo_full.sh` writes one, and so does `engine/write_spec.py` per section
2.1. `demo_reset.sh` removes it along with everything else under `build/`.

---

## 7. How the PowerPoint step works

Section 2 uses it and section 5 says what to click. This section is for when
you need to change it or work out why it did something.

### 7.1 Address PowerPoint by bundle id, not by name

This is the whole trick, and getting it wrong looks like a locked-down
application rather than a typo. Telling PowerPoint by name returns:

```
Can't get application "Microsoft PowerPoint"
```

which reads as though scripting is disabled. It is not. This machine carries
the application as `/Applications/Microsoft PowerPoint 2.app`, a second copy
left behind by an installer, so the name matches nothing. Address it by bundle
id and the name stops mattering:

```applescript
tell application id "com.microsoft.Powerpoint"
    save active presentation in POSIX file "/full/path/to/filled.pptx"
end tell
```

Note the lower-case `p` in `Powerpoint`. That is what the bundle declares.
Everything in `engine/fill_chart.py` goes through the bundle id, and nothing in
the repository addresses PowerPoint by name.

### 7.2 What the dictionary answers, on PowerPoint 16.107.4

```
count of presentations                          -> 1
name of active presentation                     -> the file name
full name of active presentation                -> the full path
save active presentation in POSIX file <path>   -> writes the file
```

`documents` is not in this build's vocabulary: `count of documents` answers 0
and `name of document 1` errors. `presentations` is the term that works.

Use an absolute path. A relative one is resolved against PowerPoint's own
working directory, not yours.

`./probe_applescript.sh` re-runs these against your machine and prints what
answers, which is the fastest way to check a new PowerPoint version has not
moved anything.

### 7.3 What `fill_chart.py` does, in order

```
1. count the presentations already open
2. open the .ppttc, which is what a double-click does
3. poll until the count rises
4. wait --settle seconds for think-cell to finish drawing
5. save the new presentation to the target path
6. close it without leaving a window behind
```

Step 4 exists because `open` returns as soon as the document is created, which
is before think-cell has drawn into it. Step 6 exists because a deck build
would otherwise leave one window open per page.

The target file is deleted before the save. Without that, a silently refused
save leaves the previous run's file in place and every check downstream passes
on a stale deck.

### 7.4 The failure codes

Each one leads somewhere different, which is why they are separate:

| Code | Meaning | What to do |
|---|---|---|
| `no-app` | PowerPoint did not answer on its bundle id | check it launches by hand |
| `no-permission` | the terminal may not control PowerPoint | section 5.2 |
| `timeout` | no new presentation appeared | raise `--timeout`, or check whether think-cell wrote into an already-open document |
| `save-refused` | PowerPoint rejected the save call | read the error number in the message |
| `no-file` | the call succeeded and nothing landed | section 5.1, the sandbox |

`no-file` is separate from `save-refused` on purpose. A sandbox denial neither
errors nor writes, so a caller that only checked the return value would report
success over an empty directory.

### 7.5 Why this matters beyond convenience

think-cell no longer imposes a manual step on the pipeline. That retires the
main argument for rebuilding the charts natively, which is decision D6, and it
is finding F14 in `docs/ROADMAP_v2_revision_01.md`.
