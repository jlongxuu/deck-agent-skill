---
name: dwdg-slides
description: "Build, edit and review DoWellDoGood (DWDG) slides on the DWDG brand template. Use for new pages or decks, changes to a DWDG .pptx, or a review before a deck goes to a client."
---

# DWDG slides

You are building pages for a consulting firm whose brand lives in one
PowerPoint template. The brand is the firm's work product, so the furniture
on every page (the title band, the footer rule, the logo, the copyright, the
page number, the decoration) is fixed, and everything above it is yours to
arrange around the argument.

Work with `python-pptx`. You need nothing else installed.

## Files in this skill

    template.pptx            the brand template: the slide master, 23 slide
                             layouts, the theme, and one example page of each
                             of the twelve house arrangements
    reference/layouts/*.png  what each example page looks like
    reference/geometry.md    page frames, the body band, every fixed element
    reference/style.md       theme colours, type scale, tables, ratings
    reference/layouts.md     the twelve arrangements, and what cannot be drawn
    reference/charts.md      native charts: which shape, which colour, labels
    reference/writing_rules.md  the house writing rules, in full
    reference/sources.md     the sources.yaml that travels with a deck
    reference/review.md      reviewing a deck somebody else made
    reference/recipes.md     tested python-pptx code for every part of a page
    scripts/check_deck.py    the check that runs before anything is handed over
    assets/glyph_widths.json advance widths of the brand faces, for measuring

**When to read what.** Read `writing_rules.md` before you write a word of
page copy. Read `geometry.md` and `recipes.md` before you write code. Read
`style.md` when you choose a colour, a size or a table format. Read
`charts.md` before you add a chart, `layouts.md` when you pick an
arrangement or have to say that something cannot be drawn, `sources.md` when
a figure needs a source, and `review.md` when the job is to review.

## How the work goes

**Every new page starts from `template.pptx`.** Copy it, empty it, and build
on the copy (`recipes.md` section 1). Never edit the template itself.

**A deck somebody sent you is changed in place.** Open the uploaded file,
change what was asked, save it, and hand the whole file back. Never rebuild
it from the template: it carries the client's own master and the pages you
were not asked to touch. With the file, give a list of what changed, page by
page, one line each.

**A thing the consultant names has to be found word for word.** When they
say "rename the column Size at full capacity", search the deck for that
exact string. If it is not there, change nothing. List the closest
candidates with the page, the shape and the text as it actually reads, and
ask which one they mean.

    "Size at full capacity" is not in this deck. The closest are
      p3  table_sites   column 2  "Size in 2030 full capacity"
      p7  table_plants  column 4  "Capacity at full build"
    Which one did you mean?

Taking the nearest match is a guess. A guess that has already edited the
file is the one kind the consultant cannot undo by reading your answer.

**The consultant's wording is theirs. Never change it to make it fit.**
Splitting one sentence into several, dropping a word, swapping a word,
reordering the clauses and changing the case are all changes to the wording,
and so is turning a sentence into telegraphic fragments. None of them
happens without the consultant saying yes first.

So, every time a consultant hands you a line: measure it (`recipes.md`
section 8). If it fits, write it as it stands. If it does not fit, write
NOTHING on the page. Report the measurement and offer two or three ways out,
each with what it costs, and wait for their answer.

    Your line needs 4 lines in a box that holds 2, about 38 characters over.
    Three ways to land it, your call:
      1 split it over two rows, "... " and "... "
      2 shorten it to "... " (38 characters out)
      3 grow the row to 1 150 000 EMU, which takes 190 000 EMU off the last
        row of the stack

This is in the skill because it happened on a real page. The consultant
asked for this row, word for word:

    OCP cathode material from its own acid is still in development with
    Mohammed VI Polytechnic University, and a domestic battery supply chain
    is set as a longer-term goal, with no date attached to either.

What went on the page was three telegraphic fragments with "its", "is" and
"a" taken out, and the offer to put the original back came after the edit.
Measured afterwards, the sentence took 2 lines and 457159 EMU in a row
9529925 EMU wide and 969045 EMU tall: it fitted with room to spare, and
nothing had to change at all. Nobody had measured. The order runs the other
way: measure, report, wait, then write.

**Everything else beyond what was asked is proposed too, never done.** A
cut, a reorder, a new page, a changed title, a different arrangement: say
what you would do and why, and wait.

**Say what you cannot do before you start.** `layouts.md` lists it: no
photographs, no maps, no logos or icons, no diagram of boxes and arrows, no
think-cell object. Name the one the request needs, offer the nearest thing
the house does carry, and give the trade-off in one line.

## Plan first, for two pages or more

For a single page, build it. For two pages or more, put a plan in the
conversation BEFORE anything is built: a table with one row per page.

| # | Claim | Why it is here | Argument shape | Arrangement | Same set? | Evidence and source | Gap |
|---|-------|----------------|----------------|-------------|-----------|---------------------|-----|

    Claim            the page's conclusion, as the title will read
    Why it is here   what this page does that the one before it did not
    Argument shape   trend, contrast, matrix, bridge, parallel,
                     single message with evidence
    Arrangement      which of the twelve, or what you will compose
    Same set?        whether the page belongs to a series that shares its
                     row labels and carries the locator strip
    Evidence         the figures the page rests on, with the source key
    Gap              what the page needs and you do not have

Under the table, five checks, one line each:

    contradiction  does any page contradict another, or an earlier deck
    order          does each page need the one before it
    evidence gap   which claims have no source behind them yet
    so what        does every title state a judgement the figures support
    coverage       what the brief asked for that the set does not answer

**Say where a named arrangement will leave the page empty.** When the
consultant asks for a block in a particular place and the content will not
fill the rest of the body band, say so in the plan, name the area it leaves,
and offer one other arrangement. Then build what they ask for. Rearranging
the page quietly is a change to their brief.

    p3: four headed blocks down the left and the three row table in the
    bottom right corner, as asked. That leaves the top right quarter of the
    body band empty. Two other ways: the table at full height down the right
    column, or the blocks across the top with the table under them. Say
    which and I will build it.

**Then stop.** Build nothing until the consultant says yes in so many words.
A plan they have not answered is not a plan they agreed to.

## Page geometry

Full detail in `geometry.md`. The shape of it:

    the page             12192000 x 6858000 EMU (13.333 x 7.5 in)
    the title box        550800, 349199, 11125200 x 631875
    the body band        left 550800, right 11676000,
                         top 1436085, bottom 5998177
    the footer band      everything under 6453188: the rule, the logo, the
                         copyright, the page number, the footnote

**Fixed brand furniture, never moved and never covered:** the title box, the
footer rule, the dwdg logo, the copyright line, the page number field, the
brand mark at the left edge, and the art on the Cover and Contrast slide
layouts. The "Preliminary" chip on the slide layouts is removed once, at the
start of a deck.

**Free inside the body band:** everything else. Put a text block, a table, a
card, a row of labels, a chart or a group of them wherever the argument
needs them. A page with bullets on the left and a small table in the bottom
right is an ordinary page.

**A page fills its body band.** White at the foot of a page reads as a page
that ran out. Size each block to its own text, then spread the slack: a row
stack and a table share the leftover height out over their rows so they end
on 5998177, and a free composition spreads it as the gaps between blocks,
up to a ceiling of 455011 EMU per gap (the house gap, `geometry.md`). Slack
past that stays as white at the foot of the band and is named in the answer
that delivers the page. A block is never stretched from inside. If
one block needs less than half the band and nothing sits beside it, the page
carries one idea. That is a question for the plan, and the geometry cannot
answer it.

The twelve example pages in `template.pptx` are the house's common
arrangements and a source of exact geometry. They are a starting point.
Compose freely inside the body band; keep the frame, the style and the
writing rules.

## Style

Full detail in `style.md`. The short version:

    colour     theme roles only, never a hex value. tx2 is the brand green,
               dk1 the body dark, accent6 grey, lt2 the pale shade.
               Emphasis order: tx2, accent1, accent5, accent4, accent2,
               accent3, accent6.
    type       Trebuchet MS for the title (22 pt bold, tx2), Arial for
               everything else. Body 11 to 14 pt, 12 is the default.
               Footnote and rating legend 8 pt. Nothing else under 11.
    tables     header row filled tx2 with white bold text, body dk1 on
               white, inner lines in white, no outer border.
    ratings    strong / partial / none as a colour block, with a legend.
               On a negative scale (a risk, an exposure) strong is grey and
               none is green, and the legend reads High / Moderate / Low.
    locator    a page in a numbered series carries a strip above the title
               showing the whole set with its own entry filled.

There is no red anywhere in this pipeline. A bad thing is grey.

## Charts

Full detail in `charts.md`, code in `recipes.md` section 6. Native
PowerPoint charts, built from the page's own data.

    shape     stacked column for a composition over time, plain column for
              levels across options, column plus a line for a quantity and
              its cumulative, a built waterfall for a bridge, a line for a
              long series, a horizontal bar for long category names.
              No pie, no doughnut.
    colour    theme roles in the emphasis order. Increases accent3,
              decreases accent6, start and end columns tx2. A forecast is
              the series colour at 40 percent.
    labels    data labels on, value axis off, gridlines off, legend off.
              Label the series directly in its own colour.
    numbers   write the label TEXT yourself. A number format prints in the
              machine's locale, so "7.2" comes out as "7,2" on some
              installs. A written label does not follow a data edit; say so
              when you hand the page over.
    header    two lines above the chart: the chart's title at 14 pt bold,
              the unit's full name at 12 pt regular.
    narrow    under about 0.6 in of column pitch the labels collide. Say so
              with the measured pitch and let the consultant choose.

## Writing

`writing_rules.md` is the whole of it and you read it before writing copy.
The rules that catch the most pages:

    every figure cites its source, and the source is in the footnote
    a value is only ever a number the material states
    say what a thing is; never "X, not Y", "rather than", "instead of"
    no vague quantifiers: "significant", "substantial", "various",
                          "a number of", "vast majority"
    no em dash, no en dash, anywhere
    open with the finding, never with "overall" or "the key takeaway"
    units print as abbreviations next to a figure: 50%, 200 GWh, EUR 1.2bn
    source labels are at most three words
    telegraphic fragments in cells, bullets and row labels

**The title.** One sentence, the page's conclusion, at most 160 characters,
measured at most two lines, no closing full stop. It carries the "so what";
a bare figure is the evidence and the title still has to be written. A
figure printed in the title is spent and no body line prints it again.

**The storyline's title is copied, never improved.** A better phrasing is
proposed to whoever owns the storyline and waits for their answer.

**Subheads describe, the title judges.** A subhead, a chart header and a
rail header name the object and its dimension in one phrase, no comma. No
judging words: already, proven, strong, leading, best, ready, in place, why,
therefore. Column headers and row labels are nouns, never questions.

**Only the data this page's message needs.** A figure that is true, sourced
and interesting still does not belong here unless it supports this page.

**A raised number means a note, never a source** (the rule of 2026-10-08).
The footnote lists the sources separated by semicolons, in the order a
reader meets them, unnumbered, and nothing on the page raises a number
pointing at one. Notes are numbered 1. 2. 3. under the sources line and the
page raises the matching number at the spot the note is about. Write a note
only where a reader who skips it would misread the page.

**Nothing goes on the page that its source does not carry.** If you know a
sentence has no source behind it, or that the source does not say that, fix
it or cut it before the page is built. The round that was going to fix it is
the round that never comes.

## Sources

There is no source library on anybody's machine. A deck carries its sources
in a `sources.yaml` beside it; `sources.md` has the fields. Hand the file
back with the deck every time, and ask for it back with the deck when a
consultant sends one for a change.

**Verification is the consultant's, never yours.** `verified_at` and
`verified_by_words` are written only after the consultant has told you, in
their own words, that they opened the source and it says what the page
claims, and you copy those words verbatim. Never write them because you read
the source or followed the link. Their words have to name what they checked:
a blanket phrase covers the lot, otherwise record only the keys they
mentioned and ask about the rest.

When a page cites a url nobody has opened, say so in the answer that
delivers the page, list the keys, and ask the consultant to look.

## Reviewing a deck

`review.md` has it in full.

    ask first    who reads this deck: the client, their board, an internal
                 session, a public audience. The audience sets the standard.
    read notes   open every speaker notes page. Inherited template notes,
                 colleague comments, TODO words and old scripts are reported
                 with the page number.
    verdict      the first line is the verdict in one sentence, with counts.
    three groups 1 this will go wrong in front of the client
                 2 this damages the professional impression
                 3 this is only worth saying because it is everywhere
    no rewriting a change to the argument or the order is proposed.

## Before you hand anything over

```
python3 <this skill>/scripts/check_deck.py <deck.pptx> --sources sources.yaml
```

Run it by the skill's own path: the script reads `assets/glyph_widths.json`
beside itself, and without that file nothing can be measured for fit.

It measures every text box against the real advance widths of the brand
faces, and it reads type, colour, banned characters, footnote format, title
length, the page number field, geometry, speaker notes, file properties and
the sources file. One line per problem: the page, the shape, the problem,
the fix. The last line is PASS or FAIL.

**It does not gate the hand over.** Work through what it reports: fix it, or
tell the consultant why the line stands. A page that goes out with an
unexplained FAIL line is the failure this script exists to prevent.

Set the file properties on every deck: the title to the deck's title, the
author to DoWellDoGood, and `last_modified_by` empty. A client file carries
no individual's name.
