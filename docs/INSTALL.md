# Installing dwdg-deck on your own Mac

**Not technical? Read START HERE.txt instead.** It has five steps and one
double-click, and the installer does everything below for you. This file is
the long version, for someone who wants to run the steps by hand or to work
out why the installer stopped.

For a consultant who wants the deck tools in their own Claude Desktop. Every
step below is a command you can paste. Run them in Terminal, in order.

The whole install is: have the right software, clone the repository, install
four Python packages, point Claude Desktop at one file, restart Claude.

---

## 1. What has to be on the machine first

### 1.1 macOS and Python

```bash
sw_vers -productVersion
python3 --version
```

macOS 13 or later. Python **3.9 or later**. macOS ships 3.9.6 at
`/usr/bin/python3` and that is what this was built and tested on. If
`python3` is missing, install Apple's command line tools:

```bash
xcode-select --install
```

### 1.2 PowerPoint for Mac, with think-cell

```bash
ls -d /Applications/Microsoft*PowerPoint*.app
osascript -e 'tell application id "com.microsoft.Powerpoint" to get name'
```

The first line must find an app. The second must print the application's
name, whatever it happens to be: this pipeline addresses PowerPoint by its
**bundle id**, never by its name, because an installer can leave a second
copy behind and rename the first. The machine this was built on answers
`Microsoft PowerPoint 2`, and that is fine.

Do not test with `osascript -e 'id of app "Microsoft PowerPoint"'`: on a
machine where the app has been renamed that fails with `Can't get
application`, while everything actually works.

think-cell must be installed and licensed, and PowerPoint must show its
toolbar. Check by opening PowerPoint and looking for the think-cell toolbar;
without it, charts cannot be built at all.

Check the version too:

```bash
/usr/libexec/PlistBuddy -c "Print :CFBundleShortVersionString" \
  /Applications/think-cell/ppttchdl.app/Contents/Info.plist
```

The machine this pipeline was built and measured on runs **think-cell
14.0.38775** (read 2026-10-07). Nothing checks the version at run time, so a
different one is not refused; it is the number to quote if think-cell starts
drawing something the measurements here do not describe, in particular the
label behaviour in section 1.4.

### 1.3 Fonts

Two faces are measured directly when the pipeline decides whether text fits.

```bash
ls /System/Library/Fonts/Supplemental/Futura.ttc
ls /System/Library/Fonts/Supplemental/Arial.ttf
ls "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
```

- **Futura Medium** (inside `Futura.ttc`) is the deck's title face. It ships
  with macOS.
- **Arial** and **Arial Bold** are the body face. They come with Microsoft
  Office; if the two Arial lines above fail, install Office first.

If a face cannot be read the pipeline does not stop: it falls back to the
character model and prints a WARNING line saying so. Titles then get measured
by an average, and a long title can then slip through at three lines. Fix
the fonts; the fallback is a last resort.

### 1.4 Region, and the first page you build

The machine this pipeline was developed on runs a **French PowerPoint**: the
system locale is `en_FR`, the text runs the template writes carry
`lang="fr-FR"`, and think-cell's own settings inside the chart object hold a
**comma** as the decimal symbol. That is the reason the pipeline rewrites the
numbers printed on a chart as plain text instead of leaving think-cell's live
fields in place: the live field prints at think-cell's own precision and
separator, and the house prints `41`, never `41.0` and never `41,0`.

On an English install the same code runs unchanged, and you should still
**look at the first chart page you build**:

- The numbers on the bars should read `41`, `226`, `751`: no decimal, and a
  full stop if a decimal ever appears.
- The thousands separator should be the one your deck expects.

If they come out differently, say so before building a deck on top of it. The
measurement on the French machine (2026-10-06) found the comma in think-cell's
stored settings but a full stop in everything it actually drew, so the two do
not always agree, and an English machine is the case nobody has measured yet.

---

## 2. The repository

Put it anywhere you like; this guide uses your home directory.

```bash
cd ~
git clone <the repository URL> dwdg-deck
cd ~/dwdg-deck
```

If you were given a zip, unzip it so that
`~/dwdg-deck/mcp/server.py` exists:

```bash
ls ~/dwdg-deck/mcp/server.py
```

---

## 3. Python packages

Four packages, listed in `requirements.txt`:

```bash
cd ~/dwdg-deck
cat requirements.txt
python3 -m pip install --user -r requirements.txt
```

That installs `pyyaml`, `pydantic` (version 2), `python-pptx` and
`jsonschema`. `Pillow` comes with `python-pptx`; the font measurement needs
it, so check all five import:

```bash
python3 -c "import yaml, pydantic, pptx, jsonschema, PIL; print('all five imported')"
```

Expected output: `all five imported`.

---

## 4. Generate the layout templates

A fresh clone does **not** carry `brand/dwdg/layouts/`. The twenty-two
single-slide templates are cut from the master by a script, and `.gitignore`
keeps the output out of the repository so that nobody edits a generated file
by hand. Cut them now:

```bash
cd ~/dwdg-deck
python3 engine/split_layouts.py
ls brand/dwdg/layouts | wc -l
```

Expected: the script ends with `22 layout(s) written and verified against the
master`, and the count is `22`. Without this step every page build fails with
a missing template, and four of the self-tests below fail too.

Re-run it whenever the master changes. It never writes to the master.

---

## 5. Check the install before touching Claude Desktop

### 5.1 The self-tests

```bash
cd ~/dwdg-deck
for f in qa/selftest_*.py; do python3 "$f" > /dev/null 2>&1 && echo "PASS $f" || echo "FAIL $f"; done
```

Expected on a fresh clone: **10 PASS and 4 SKIPPED**. The four that skip
(`block_evidence`, `live_deck`, `mcp`, `vacuous`) check behaviour against
pages that have already been built, and a fresh clone has none; each one says
which directory it wanted. They start passing once you have built a page.

**No line may say FAIL.** A FAIL is an install problem on this machine, so
read it before going on:

```bash
python3 qa/selftest_render.py
```

### 5.2 The server answers

```bash
cd ~/dwdg-deck
echo '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"t","version":"0"}}}' | python3 mcp/server.py
```

Expected: one line of JSON containing `"name": "dwdg-deck"`. No output at all
means the Python path or the file path is wrong.

### 5.3 The tools are there

```bash
cd ~/dwdg-deck
printf '%s\n%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"t","version":"0"}}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}' \
  | python3 mcp/server.py | python3 -c "import sys,json; [print('tools:', len(json.loads(l)['result']['tools'])) for l in sys.stdin if json.loads(l).get('id')==2]"
```

Expected: a number, and the same number the installer reports. The exact
count moves whenever a tool is added; what matters is that the list comes
back and carries `render_page`, `start_deck` and `propose_deck_plan`.
qa/selftest_mcp.py is the one place that pins the full list.

---

## 6. Point Claude Desktop at it

### 6.1 The config file

```bash
ls ~/Library/Application\ Support/Claude/claude_desktop_config.json
```

If the file does not exist, create it:

```bash
mkdir -p ~/Library/Application\ Support/Claude
echo '{"mcpServers": {}}' > ~/Library/Application\ Support/Claude/claude_desktop_config.json
```

You can also reach the same file from the app: **Claude Desktop → Settings →
Developer → Edit Config**.

### 6.2 What to put in it

Open it:

```bash
open -e ~/Library/Application\ Support/Claude/claude_desktop_config.json
```

Make the contents look like this, with **your own username** in the path:

```json
{
  "mcpServers": {
    "dwdg-deck": {
      "command": "python3",
      "args": ["/Users/YOURNAME/dwdg-deck/mcp/server.py"]
    }
  }
}
```

If the file already has other servers under `mcpServers`, add only the
`"dwdg-deck"` block, and keep the commas valid JSON.

Print your own path to paste:

```bash
echo "$HOME/dwdg-deck/mcp/server.py"
```

Check the file is still valid JSON before restarting:

```bash
python3 -m json.tool ~/Library/Application\ Support/Claude/claude_desktop_config.json
```

### 6.3 Restart Claude Desktop

**Cmd+Q**, not closing the window. Claude Desktop only reads the config at
launch, and it keeps the MCP server process alive behind a closed window.

```bash
osascript -e 'tell application "Claude" to quit'
open -a Claude
```

Do the same Cmd+Q every time the repository code changes.

---

## 7. Confirm it is connected

1. Open a new conversation in Claude Desktop.
2. Click the tools icon under the message box.
3. You should see **dwdg-deck** with its tools listed: render_page, deck_map,
   get_deck_settings, update_deck_settings, save_source, list_sources,
   update_source, get_writing_rules, start_deck, refresh_toc, open_deck,
   edit_page, get_layout_catalogue, move_page, delete_page, copy_sources,
   assemble_pages, propose_deck_plan, confirm_deck_plan. The list grows when
   a tool is added, so read the names rather than counting them.
4. Type: `show me the layout catalogue`. You should get a list of the twelve
   page types the tools can build.

---

## 8. First run of PowerPoint

The first time a page is built, macOS asks PowerPoint for permission to reach
the build directory. A **Grant File Access** dialog appears, sometimes behind
other windows.

- Click **Select**, then grant `~/dwdg-deck/build/pp_io`.
- A build that seems to hang is almost always this dialog waiting behind
  another window. Bring PowerPoint to the front and look.

PowerPoint is only ever granted that one directory. Deck files on the Desktop
are written by the tools themselves, not by PowerPoint's sandbox.

---

## 9. When something is wrong

| Symptom | Where to look |
|---|---|
| dwdg-deck missing from the tools list | `~/Library/Logs/Claude/mcp-server-dwdg-deck.log` and `mcp.log`, where a startup traceback lands |
| Tools listed but every call fails | Run section 5.1; a failing self-test names the module |
| A build hangs for minutes | PowerPoint has a dialog open (section 8) |
| "another fill has held the PowerPoint lock" | Another build is running, in this conversation or another one. Wait, or check for a PowerPoint window waiting on a dialog. Only one build may drive PowerPoint at a time |
| Titles come out three lines | The WARNING about the title face: check section 1.3 |

---

## Appendix: when something goes wrong, the longer list

Section 9 above covers the install. This covers running the pipeline
afterwards, and is the material that used to live in a separate SETUP.md
(removed 2026-10-07; this file replaced it).

### A1. Grant File Access, once per directory

PowerPoint is a sandboxed application. **The first time it saves into a given
directory, macOS raises a Grant File Access dialog**, and it will not write
until somebody answers it. A dialog appears naming the folder, with a
**Select** button; click Select to allow it. The grant is remembered, so this
is a once-per-directory cost and not a once-per-run one.

**The grant is per directory PATH, so PowerPoint is kept to one flat
directory.** Established 2026-08-31, after assembly experiments raised a fresh
dialog for every new subdirectory they created. The standing rule: every file
PowerPoint has to open or save - template copies, fill targets, merge targets
- lives flat in `build/pp_io/`, one grant for the life of the machine, with
the deck and page in the FILENAME and never in a subdirectory. Finished
artefacts are moved into their own folders by Python afterwards, which does
not touch the sandbox. This applies to experiments too.

Two things make it confusing when it happens. **The dialog can open behind
another window**, so a build that looks hung is often a build waiting for a
click nobody has seen. And **a denied save does not report an error**: the
AppleScript call returns success and no file arrives. That is why the build
checks for the file afterwards and reports `no-file` rather than trusting the
return value.

### A2. A fill timeout that is really a quarantine denial

**Symptom: `--fill` reports "cannot fill the chart (timeout): no new
presentation after 120s"**, looking exactly like think-cell being slow.
Observed 2026-08-28 on the first fill against a newly split template.

Files written by sandboxed tooling can carry the `com.apple.quarantine`
extended attribute, and the template copy used to carry it along. PowerPoint's
sandbox answers the first .ppttc naming a quarantined path with a Grant File
Access dialog, and after the dialog is dismissed or missed it **denies
silently on every retry**. The two failures look identical in the log.

Checks, in order:

1. Look at PowerPoint: a **Grant File Access** dialog in front means it is
   waiting for authorisation, not being slow. (The fill checks this too and
   says so in the timeout message.)
2. `xattr build/_template/<layout>.pptx` - `com.apple.quarantine` in the list
   is the cause. build_page strips it at copy time; a stale copy from before
   can still carry it.
3. The manual path always works: `open build/<page>.ppttc` by hand and save
   the presentation think-cell creates. Use it to rescue a page while
   diagnosing.

### A3. A fill that "succeeds" with the template's placeholder data

**Symptom: the fill completes, the structure checks pass, and the chart still
shows the template's placeholder numbers.** Cause: the think-cell chart FRAME
was moved by tooling (a raw XML edit, or AppleScript position properties).
think-cell then silently stops applying .ppttc data to that chart and no error
appears anywhere. Move think-cell chart frames only by hand in PowerPoint, or
let think-cell move them; headers and plain text boxes are safe for tooling.
`qa_pptx.py --ppttc <the .ppttc>` exists precisely for this failure.

### A4. Automation permission, once per machine

Separately from the sandbox, the terminal needs permission to control
PowerPoint. If a call fails mentioning permission rather than a missing
application, open **System Settings > Privacy and Security > Automation**,
allow your terminal to control Microsoft PowerPoint, and run it again.

### A5. Everything else

| What you see | What it means |
|---|---|
| `ModuleNotFoundError: No module named 'yaml'` | the Python packages are not installed (section 3) |
| `no API key` | there is no `.env`, or the line in it is misspelled. Copy `.env.example` to `.env` and paste the key |
| `The .ppttc file is bad. The template failed to load.` | the layout file is missing. Run `python3 engine/split_layouts.py` (section 4) |
| `no output written. Fix the blocks above` | a gate refused the page. The reasons print above the line |
| `role 'filler' failed after 3 attempts` | the model could not produce a draft that passes. The last problems print; usually a claim id does not fit the layout |
| A split layout file changed unexpectedly | something edited it directly. It is generated: re-run `engine/split_layouts.py` and make the change in the master |
| Red spelling underlines under correct English | the language stamp was skipped or `--lang` was set to something else |
| `tc_tagged changed` from `qa_pptx.py` | a think-cell shape went missing between the fill and post-processing. Do not work around it; find what removed it |
| `cannot fill the chart (no-file)` | the sandbox refused the save without saying so. A1 |
| `--fill` appears to hang | a Grant File Access dialog is waiting behind another window. A1 |
| `cannot fill the chart (no-permission)` | the terminal may not control PowerPoint yet. A4 |
| `cannot fill the chart (no-app)` | PowerPoint did not answer on its bundle id. Check it launches by hand; addressing it by NAME is what fails on a machine with a renamed copy |
| `cannot fill the chart (timeout)` | no new presentation appeared. think-cell may need longer, so raise `--timeout`; it can also mean think-cell wrote into a document that was already open |
| `cannot fill the chart (save-refused)` | PowerPoint rejected the save call itself. The message carries its error number |
| `cannot fill the chart (busy)` | another build is driving PowerPoint. Only one at a time; wait, or look for a dialog it is stuck on |
| `scripts/dev/demo.sh` stops with `build/spec.yaml not found` | run `scripts/dev/demo_full.sh`, or `engine/write_spec.py`, first |

---

## Appendix: how the PowerPoint step works

For when you need to change it, or work out why it did something.

### B1. Address PowerPoint by bundle id, not by name

This is the whole trick, and getting it wrong looks like a locked-down
application rather than a typo. Telling PowerPoint by name returns
`Can't get application "Microsoft PowerPoint"`, which reads as though
scripting is disabled. It is not: a machine can carry the application as
`/Applications/Microsoft PowerPoint 2.app`, a second copy left by an
installer, so the name matches nothing. Address it by bundle id and the name
stops mattering:

```applescript
tell application id "com.microsoft.Powerpoint"
    save active presentation in POSIX file "/full/path/to/filled.pptx"
end tell
```

Note the lower-case `p` in `Powerpoint`. That is what the bundle declares.
Everything in `engine/fill_chart.py` goes through the bundle id, and nothing
in the repository addresses PowerPoint by name.

### B2. What the dictionary answers, on PowerPoint 16.107.4

```
count of presentations                          -> 1
name of active presentation                     -> the file name
full name of active presentation                -> the full path
save active presentation in POSIX file <path>   -> writes the file
```

`documents` is not in this build's vocabulary: `count of documents` answers 0
and `name of document 1` errors. `presentations` is the term that works. Use
an absolute path; a relative one is resolved against PowerPoint's own working
directory, not yours.

`./scripts/dev/probe_applescript.sh` re-runs these against your machine and
prints what answers, which is the fastest way to check that a new PowerPoint
version has not moved anything.

### B3. What fill_chart.py does, in order

```
1. take the one-fill-at-a-time lock (build/pp_io/.fill.lock)
2. count the presentations already open
3. open the .ppttc, which is what a double-click does
4. poll until the count rises
5. wait --settle seconds for think-cell to finish drawing
6. save the new presentation to the target path
7. close it without leaving a window behind
```

Step 5 exists because `open` returns as soon as the document is created, which
is before think-cell has drawn into it. Step 7 exists because a deck build
would otherwise leave one window open per page. Step 1 exists because
PowerPoint is a single application: two fills at once save each other's
documents.

The target file is deleted before the save. Without that, a silently refused
save leaves the previous run's file in place and every check downstream passes
on a stale deck.

### B4. The failure codes

Each one leads somewhere different, which is why they are separate:

| Code | Meaning | What to do |
|---|---|---|
| `no-app` | PowerPoint did not answer on its bundle id | check it launches by hand |
| `no-permission` | the terminal may not control PowerPoint | A4 |
| `timeout` | no new presentation appeared | raise `--timeout`, or check whether think-cell wrote into an already-open document |
| `save-refused` | PowerPoint rejected the save call | read the error number in the message |
| `no-file` | the call succeeded and nothing landed | A1, the sandbox |
| `busy` | another fill holds the lock | wait for it, or look for a dialog it is stuck on |

`no-file` is separate from `save-refused` on purpose. A sandbox denial neither
errors nor writes, so a caller that only checked the return value would report
success over an empty directory.
