# Your first day with the deck tools

One page. Read it once, then start.

## Say two things

```
start_deck morocco_cells
```

Then say what the first page has to say. Not what it should look like:

> First page: European cell capacity grows from 180 GWh today to 540 by 2030,
> and three quarters of the additions are outside Germany.

It picks the layout, writes the page, and shows you a preview in the
conversation. The deck itself lands on your Desktop.

## What it will ask you

It asks when the answer changes the page and it cannot know it:

- **Which numbers, and from where.** Give it the figure and the source, or
  tell it to go and find one.
- **What the page concludes.** It will not invent a judgement for you.
- **Scope and perimeter.** "Europe" can mean EU27, EU27 plus UK, or EU27 plus
  UK plus Turkey, and the three give different numbers.

Answer those. For everything else (layout, font size, colours, where the
footnote goes, how the labels are formatted) say **"you decide"**. Those are
house rules, and it knows them better than you do. Arguing with them costs
you time and the page comes out the same.

## When it says it cannot do that

It will say so before it starts, and offer the nearest thing it can draw.
**Take the alternative.** It is right most of the time, and a scatter chart
you cannot have is still a scatter chart you cannot have after twenty
minutes of trying. If the alternative really does not carry your point, say
what the point is and let it propose again.

Things it genuinely cannot draw: scatter and bubble charts, pie charts,
horizontal bars, maps, photographs, logos, a threshold line across a chart,
two charts on one page, a process diagram with its own arrows. Ask for the
catalogue and you will see the whole list.

## Once the page exists

- The **preview** is in the conversation. Look at it before asking for more.
- The **deck** is on your Desktop. Open it, read it, close it.
- To change wording, position, a cell, the speaker notes: **say what to
  change, in words**. "On page 4, change the second card's heading to
  'Capacity, not chemistry'." That is `edit_page`, and nothing is
  re-rendered.
- To rebuild the whole page from new content: **say replace page N**. That
  throws the old page away and makes a new one.
- To move or drop a page: say so. It closes the deck first, changes it, and
  reopens it.

## If you edit a chart's data in think-cell

Two things do not follow your edit, and both have a one-line fix:

- **The numbers printed on the bars are static text.** The bars move, the
  numbers do not. Say **"run relabel on page N"**.
- **Colours you were given on forecast years are lost** when think-cell
  rebuilds the chart. Say **"run recolor on page N"**.

Do both after any datasheet edit, and look at the page afterwards: if
think-cell has rebuilt the chart it can also flip the stacking order, and
that needs the page re-rendering, not relabelling.

## Four things not to do

- **Do not copy anything while a page is being added to the deck.** Some
  paths still use the system clipboard, and your copy lands in the slide.
  It takes a few seconds; wait them out.
- **Do not keep the deck open from a shared drive** while the tools work on
  it. Two writers, one file, and the loser is whoever saved last.
- **Do not hand-edit the YAML.** If the page is wrong, say what is wrong.
  The YAML is an intermediate, and your edit is lost the next time the page
  is rebuilt.
- **Do not run two builds at once**: a second conversation, or a colleague
  on the same machine. PowerPoint can only build one chart at a time. The
  tools now make the second one wait, and tell you so.

## Sources

- **What it looks up, it stores.** Anything it finds goes into the deck's own
  source store with a tier, so the next page can cite the same thing without
  you retyping it. `list_sources` shows you everything the deck knows.
- **What you supply, you have to qualify.** Handing over a workbook is not
  enough. Say which tab, and what may be taken from it:

  > Use the costing workbook I sent, the "Costing - vDWDG" tab only,
  > percentages only. No absolute cost figure leaves that file.

  That becomes a rule the deck remembers, and every later page obeys it.
- **If a figure does not exist in a published source, it will say so** rather
  than estimate. That is deliberate. Give it a source or accept the gap.

## One more thing

Tell it the deck's own rules once, at the start, and it keeps them for every
page: banned sources, pages nobody may touch, how each figure must be
labelled, which language. Say them in your own words ("never cite BNEF",
"pages 1 to 7 are finished, leave them alone") and ask for
`get_deck_settings` any time to see what it is holding.
