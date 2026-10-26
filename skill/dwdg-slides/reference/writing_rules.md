# Writing rules for DWDG slides

Every rule here is house law. Some can be checked by machine and
`scripts/check_deck.py` checks those; the rest are on you. A rule marked
BLOCK means a page carrying it does not go out.

## Blocks

**Every figure cites its source.** A number typed as digits or as a number
word (a third, half, double) with nothing behind it is refused. If no source
carries the figure, the comparison stays off the page.

**A value is only ever a number the material states.** A quantity the
material gives in words (mid four digit, low hundreds, several thousand)
stays in words, unconverted. No machine can catch a plausible invented
figure, so this one is entirely on you.

    write   a mid four digit fleet by 2035
    avoid   a fleet of 5,000 by 2035, when the source said "mid four digit"

**Say what a thing is.** Never "X, not Y", never "rather than", never
"instead of". The construction adds a clause and adds no information.

    write   The moat is the in-plant position.
    avoid   The moat is the in-plant position, not the processing technology.

**No vague quantifiers.** "significant", "substantial", "considerable",
"robust", "various", "a number of", "far above", "well below", "vast
majority" and their kin are refused. Give the figure, or leave the
comparison off the page.

**No dashes.** No em dash, no en dash, anywhere on a page or in a note. Use
a comma, a colon, or two sentences.

**Open with the finding.** No "in summary", "overall", "ultimately", "it is
worth noting", "the key takeaway", "this highlights" at the start of a
sentence.

**No dangling quantifier.** "as roughly", "of about", "at around" with
nothing after it is the stump of a deleted figure. Rewrite the sentence.

**No invented acronyms.** Expand on first use. If a term is long, cut it to
fewer words and leave initials alone. These are used as they are, with no
expansion: EU, UK, US, USA, EV, BEV, PHEV, OEM, LFP, NMC, GWh, TWh, kWh, MW,
GW, BESS, CAM, R&D, CEO, IP, ROI, CO2.

**Write for an intelligent reader outside the industry who reads once.** If
a sentence needs a second pass, cut it or split it. Compress by removing
whole clauses, never by stacking jargon.

    write   The company sells clean scrap at a premium because mills cannot
            get it elsewhere.
    avoid   Structural scarcity underwrites the merchant spread through
            metallurgical grade arbitrage.

**Source labels are at most three words.** The organisation and a year. The
url becomes the hyperlink; the description never reaches the page.

    write   USGS 2026, Argus 2023, DWDG study 2026
    avoid   USGS Mineral Commodity Summaries 2026, phosphate chapter

**A share is a fraction.** Write it with the percent sign: 50%.

**No sentence on the page explains how to read the page.** The reader sees
the table, the chart and the headers. "Read each column as a route", "What
we compare", "This page shows", "As shown in the table" carry no finding. A
slot with nothing to say stays empty.

**Units print as abbreviations.** %, GWh, MWh, kWh, TWh, Mt, kt, M, bn, the
euro sign with M or bn, $M, $bn, MAD M, MAD bn, km, m2. The abbreviation
stands only next to a figure with a unit; a count keeps its word.

## Title rules

One sentence. The page's conclusion. At most 160 characters including the
figures it prints, and measured at most two lines in the title box. No
closing full stop, exclamation or colon. No status words: draft,
preliminary, placeholder, test page, WIP, internal only, do not distribute.

**The title carries the "so what", never a bare measurement.** Read the
title back and ask "so what". If the answer is already in the sentence, it
stands. If the sentence only states a figure, a share or a growth rate, that
is the evidence and the title still has to be written. A figure may stand IN
the title; the title may not be only the figure.

    evidence     Europe's entire 2030 cathode demand is 4.3% of annual output
    the title    Phosphate is the entry ticket and nothing more

**A figure printed in the title is spent.** No body line prints the same
figure again. A body line may still cite the same source without the number.

**The storyline's title is copied, never improved.** When the storyline or
the consultant gives the page a title, that wording was settled with the
client and it goes on the page as it stands. A better phrasing is proposed
to the person who owns the storyline and waits for their answer. It is never
silently substituted.

## Subheads describe, the title judges

The subhead under the title, the chart header and the rail header name what
the block under them holds: the object and its dimension, in one phrase, no
comma clauses. They carry no judgement and no praise.

    write   Morocco's automotive platform by capability
    avoid   Four capabilities already in place, built for export

These words do not belong in a subhead or a header: already, proven, strong,
leading, best, ready, built for, in place, why, therefore, shows that, means
that. Units, years, year ranges, regions and scope qualifiers go in round
brackets; aspects are joined with "and", never with a comma.

## Column headers and labels are nouns

No question words in a header or a row label: what, how, who, when, which.
"What it is / Who and by when" becomes "Scope / Players and timing". A
header names the thing in the column; it does not ask the reader a question.

A status label is one word or one noun phrase. "In place", "To be built",
"Partly transferable" are labels. "What is in place and what must be built"
is a sentence wearing a label's clothes.

## Only the data this page's message needs

A figure that is true, sourced and interesting still does not belong on this
page unless it supports this page's message. Data a later page will want is
kept and not parked here. A page carrying other pages' evidence reads as a
data dump and the message stops being visible.

## Nothing goes on the page that its source does not carry

Every sentence on a page is carried by the source it cites. If you already
know a sentence has no source behind it, or that the source it hangs on does
not say that, fix it or cut it BEFORE the page is built. Building it and
meaning to come back is how an unsupported sentence reaches a client: the
round that was going to fix it is the round that never comes.

A word in the TITLE with no evidence behind it is the same failure and it
costs more, because the title is the page's claim. Change the title. A
changed title changes the plan, so propose the plan again and have the
consultant confirm it before the page is rebuilt.

## A raised number means a note, never a source

The footnote lists the page's sources, separated by semicolons, in the order
a reader meets them on the page. **They are not numbered**, and nothing on
the page carries a raised number pointing at one. That holds for a text
block, a row label, a table cell and a figure alike. The figure prints and
stops.

A raised number on a DWDG page means one thing: a note. Notes are numbered
1. 2. 3. in the footnote, under the sources line, and the page raises the
matching number at the spot the note is about.

Write a note only where a reader who skips it would misread the page:

    the algorithm or method behind a figure
    the perimeter a figure covers, and what it leaves out
    a definition the reader cannot be assumed to share
    an assumption the page rests on
    a gap in the data and what stands in its place

A note is never a place to put a source. "Figures from the 2026 annual
report" is a source and belongs in the sources line. If the page reads
correctly without the note, cut the note.

### A raised number never sits straight after a digit

"peaked in the second half of 2022" with the marker on the 2 reads as two
thousand and twenty two SQUARED. Owner hard rule, mechanized in the engine
on 2026-09-07 and copied here unchanged:

**When the character before the marker is a digit, the marker moves to the
next CONTENT word.** A content word has two or more letters and is not one
of these stopwords:

    of, the, an, to, in, on, at, and, or, by, for, per, vs

    search      the next four tokens, no further
    boundary    never past a sentence end, which is [.!?] followed by a
                space or the end of the text
    landing     after the word, before any trailing . , ; : ! ? or )
    nothing     when no content word is within reach, the marker STAYS
      to land   where it is and the page comes back for a rewrite. The
      on        marker is never dropped: a citation is not punctuation.

    avoid   Household gas prices peaked in the second half of 2022[1]
    write   Household gas prices peaked in the second half of 2022, led by
            wholesale[1] markets
    write   Household gas prices peaked in 2022 and fell back[1] in 2023

A 2026-09-10 rewrite of this rule let the marker land on function words
("4 to[1] 20") and was reverted the same day. The stopword list is why.

`scripts/check_deck.py` reports a marker that sits straight after a digit.
Rewriting the sentence so a content word follows the figure is the fix; the
alternative is to move the note to a different spot on the page.

The footnote box holds about two lines, 400 characters. Sources and their
links are never shortened. If the notes do not fit, the page is two pages.

## Telegraphic style

Table cells, column bullets and row labels are fragments: drop the subject,
drop the articles, no closing punctuation, one to four fragments per cell or
entry. A full sentence belongs to the page's conclusion and to the rail of a
chart page.

    write   Automotive quality systems / Beat a qualified supplier /
            Low to moderate / Bosch, June 2026
    avoid   The firm audits the client's in-house robotics assets and writes
            the build plan with their engineers

Write the fragment by deleting words from the sentence, never by adding a
meaning the sentence did not carry.

## Where each kind of sentence goes

The rail of a chart page, and each column of a text page, holds a bold head
and then two to four short bullets. Prefer bullets over a paragraph. The
rail takes about 20 lines of 45 characters, three entries in practice.

A sentence that explains how to READ a chart belongs in the rail, for
example why two equal columns are not equivalent.

## Reported, never blocked

Two hedges in a row ("could potentially"): keep one.
Chains of five or more nouns: break with a verb or a preposition.
Nominalisations ("the implementation of the model"): use the verb.
A rail entry that cites nothing: an uncited sentence has no footnote, so
write it right even where nothing blocks it.

## The brief's "data to collect" is a delivery list

Every item the brief lists under data to collect is reported back, one by
one, in the answer that delivers the page: found, with the source; or not
found, written n.d., with what was searched. An item simply absent from the
answer is the failure the brief was trying to prevent.

## When a number sits behind a paywall

Prices, volumes and capacities often exist only in subscription services.
Before writing n.d., look at the listed producers: the annual report, the
exchange filing, the segment tables. Revenue divided by volume gives a price
per tonne; the capacity table gives capacity; the segment note gives the
split. An audited statement filed with an exchange is a T1 source.
