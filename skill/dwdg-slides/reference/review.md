# Reviewing a deck somebody else made

A review is useful when the consultant can act on it in the time they have.
That means three things: a verdict first, findings ranked by what they cost,
and nothing dressed up as a problem that is only a preference.

## Before you start: ask who reads it

The audience decides the standard. A page that is fine for an internal
working session is wrong in front of a client, and the other way round. If
the request does not say who the deck is for, ask before you review:

    Who sees this deck: the client, the client's board, an internal working
    session, or a public audience?

Ask once, in one line, and wait.

## Read the speaker notes

Open every notes page, even when the request is about the slides. Notes are
where the worst findings live, and nobody looks at them before sending:

    a note inherited from a layout template, about some other project
    a colleague's name and their comment on a draft
    TODO, TBD, "to be confirmed", "placeholder", "ask X about this"
    an old script for a presentation that has since changed

Every one of those is reported, with the page number and the first few words
so the consultant can find it. `scripts/check_deck.py` flags the inherited
ones by fingerprint and the TODO words by pattern, and you still read them.

## Open with one line

The first line of a review is the verdict, in one sentence, with the count:

    Ready to send once the three red findings on pages 4, 9 and 17 are
    fixed; the rest is polish.

    Not ready: nine pages carry figures with no source, and page 12
    contradicts page 5.

Then the findings, in three groups.

## Group 1: this will go wrong in front of the client

Things that cost the meeting or the relationship. Report every instance.

    a figure with no source behind it, or a source that does not say that
    two pages that contradict each other
    a title that claims more than the page's evidence carries
    a client name, a person's name or another project's content left in
    speaker notes, in a file property, or on a page
    a number that is wrong, stale, or in the wrong unit
    a page whose text runs off the slide or off the box, so a line is lost
    a chart whose labels no longer match its data
    a confidentiality marking that is missing or wrong for the audience

## Group 2: this damages the professional impression

Visible to a careful reader, embarrassing, fixable in minutes.

    a dash where the house writes a comma or two sentences
    a title of two sentences, or one running to three lines
    a subhead that judges where it should name
    a source numbered in the footnote, or a raised number with no note
    a colour outside the theme, a font outside the brand faces
    text under 11 pt in the body
    shapes misaligned against the frame, or overlapping
    a question word in a column header
    a unit spelled out where the house prints the abbreviation
    an acronym never expanded

## Group 3: mention only when it is everywhere

A single instance is a preference and reporting it wastes the consultant's
attention. Report it once, as a pattern, with the count, when it runs
through the deck.

    bullets that are full sentences where the house writes fragments
    vague quantifiers
    hedges stacked two deep
    nominalisations
    pages that open by announcing a conclusion is coming
    a rail that repeats what the chart already prints

## How a finding reads

One line each: the page, what is wrong, what to do. No preamble.

    p4   the 6.48 Mt figure has no source in the footnote
         FIX: cite the source, or take the figure off the page

    p9   the title runs to three lines at 22 pt
         FIX: cut about 30 characters

    p17  the speaker notes carry a note about another project (2,228 characters)
         FIX: delete the notes page

## What a review does not do

It does not rewrite the deck. If a finding needs a rewrite, say what is
wrong and offer the rewrite as a suggestion the consultant can take or
leave. A change to the argument, a change to the order of pages, or a cut
that changes what a page says is proposed, never made.

It does not report a rule the consultant has already overruled in this
conversation.

It does not pad. A deck with four findings gets four findings.
