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

Expected: `tools: 17`.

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
3. You should see **dwdg-deck** with **17 tools**: render_page, deck_map,
   get_deck_settings, update_deck_settings, save_source, list_sources,
   update_source, get_writing_rules, start_deck, refresh_toc, open_deck,
   edit_page, get_layout_catalogue, move_page, delete_page, copy_sources,
   assemble_pages.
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
