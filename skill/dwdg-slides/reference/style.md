# Style: colour, type, tables, labels, ratings

Every value here was read off the brand master's theme and its own pages.
Never choose a colour or a size that is not on this page.

## Colour

The theme carries these roles. Always write the ROLE, never the hex: a brand
change is then one edit to the master and every page follows.

    role      hex       what it is
    dk1       262626    body text, the house dark
    lt1       FFFFFF    white, text on a filled block
    dk2       00C259    the brand green  (also addressed as tx2)
    lt2       D3F2E1    the pale green shade row  (also addressed as bg2)
    accent1   008F43    the deep green
    accent2   00C259    the brand green again
    accent3   CFFFE2    the light green
    accent4   2683C6    blue
    accent5   FFC000    amber
    accent6   6C6C6C    grey
    hlink     2582C6    a hyperlink

`tx1` is another name for dk1, `tx2` for dk2, `bg1` for lt1 and `bg2` for
lt2; python-pptx spells them `MSO_THEME_COLOR.TEXT_1`, `TEXT_2`,
`BACKGROUND_1`, `BACKGROUND_2`, `ACCENT_1` and so on.

**Emphasis order.** Wherever a page needs an emphasis colour, take them in
this order, first place first:

    tx2, accent1, accent5, accent4, accent2, accent3, accent6

The table header, a highlight frame, a tag and the first chart series all
take the first. Colour by category means naming roles in this order, never
one colour per column for its own sake.

**Role by job.**

    page title                tx2
    body text                 dk1
    a filled row label        fill tx2, text lt1
    a shaded row              fill lt2
    a card head block         fill tx2, text lt1
    the sidebar block         fill lt2, text dk1
    table header row          fill tx2 (emphasis 1), text lt1
    table body text           dk1
    a rating, strong          tx2
    a rating, partial         accent3
    a rating, none            lt1 darkened 5 percent
    a negative rating, strong accent6 (grey)
    a negative rating, none   tx2
    a legend or a note        accent6 at 8 pt
    a source hyperlink        hlink, underlined

There is no red anywhere in this pipeline. A bad thing is grey.

## Type

    face           where
    Trebuchet MS   the page title and the cover title (the master names it)
    Arial          everything else, and the theme's minor font
    Futura Medium  the theme's major font, for anything that asks for +mj-lt

**Declared sizes.** These are fixed by the master or by
`brand/dwdg/mapping.yaml` and never move:

    what                     size   weight
    page title                22    bold, tx2, 90 percent line spacing
                                    (master txStyles titleStyle)
    cover title               36    bold, tx2
    cover subtitle            20    regular
    section statement         22    regular (mapping role_bands)
    subhead under the title   14    bold, tx1 (the layout's own placeholder)
    chart header, line one    14    bold   (mapping font_sizes [14, 12])
    chart header, line two    12    regular (the unit's full name)
    sidebar block             12    (mapping font_size 12)
    footnote                   8    regular (the layout's own placeholder)
    rating legend              8    regular (mapping footer_roles)

**The content size: ONE size for the page, the largest that fits.** Every
other text on the page takes it: body text, row labels, row bodies, column
heads and bodies, rail headers and rail entries, card heads and card bodies,
table headers and table cells.

    the band          11 to 14 pt (mapping typography content_pt)
    the rule          take the LARGEST size in the band at which every
                      content block still fits its box. Start at 14 and come
                      down a point at a time; 11 is the floor.
    one page one size  all the content blocks on a page share it, so nothing
                      on the page reads as a different rank by accident
    the floor          when the copy does not fit at 11, the copy is too
                      long. Shorten it, or split the page. The size is
                      never dropped under 11 to make room.

The brand master's own example pages ship 12, and that is where the capacity
model is calibrated; 12 is NOT the default to write. A page whose content
fits at 14 is set at 14, and a page set at 12 when 14 would have fitted is
a page that looks half empty for no reason. `recipes.md` has the helper that
picks the size.

Nothing on a page goes under 11 except the footnote and a rating legend,
which are 8.

Line spacing is 1.0 for body text. Paragraph spacing: 0 before and after
inside a block, one empty paragraph between entries of a rail.

Bullets: a round bullet in tx2, Arial, at 100 percent, with `marL` 171450
and `indent` -171450. An EMPTY paragraph, the gap between two entries of a
rail, carries no bullet: clear the bullet on it or the page shows a bullet
with nothing beside it.

## Units

Every unit prints as its abbreviation, next to a figure: %, GWh, MWh, kWh,
TWh, Mt, kt, M, bn, the euro sign with M or bn, $M, $bn, MAD M, MAD bn, km,
m2. A count keeps its word: "3.5 million vehicles".

    write     50% of demand, a EUR 1.2bn expansion, 200 GWh in 2024
    avoid     50 percent of demand, a 1.2 billion euro expansion

## Tables

The table is a native PowerPoint table, built at the size its content needs.

    font                Arial
    header row          fill tx2, text lt1, bold, centred, 11 pt
    corner cell         fill lt1 (empty unless the page sets a row header)
    row label           dk1, bold
    data cell           dk1, regular
    shaded row          fill lt2
    inner lines         76200 EMU in lt1, so the cells read as blocks
    outer border        none
    cell margin         36000
    side margin         91440 inside the table region
    minimum column      900000
    row label column    at most 35 percent of the table width
    highlight frame     a tx2 line 19050 wide, label cell filled tx2 with lt1 text

A cell holds one to four telegraphic fragments: no subject, no articles, no
closing punctuation.

**Bullets in a cell, and which columns are centred** (house rule of
2026-10-26; the frozen engine bullets every data cell and left aligns them
all, and the brand master carries no real table, so this one is a decision
and not a reading):

    one fragment in the cell    no bullet. A bullet in front of a single
                                value is a list of one, and "-48%" with a
                                bullet in front of it reads as debris
    two or more fragments       one bullet each, as anywhere else
    the row label column        no bullet, left aligned, bold
    the header row              no bullet, CENTRED
    a column of numbers         CENTRED, header and cells together. A column
                                is a number column when every one of its
                                body cells is a figure: digits with an
                                optional sign, decimal point, thousands
                                space, and a trailing %, pt or unit
    every other column          left aligned

Column headers are nouns. No question words: "Scope", "Players and timing",
"Difficulty", never "What it is" or "Who and by when". A status label is one
word or one noun phrase.

### Ratings

A qualitative judgement of several objects against the same criteria is a
rating cell, never a word. Write `strong`, `partial` or `none` and draw a
colour block, with a legend under the table at 8 pt.

    positive scale   strong tx2, partial accent3, none lt1 darkened 5 percent
                     legend words: Strong / Partial / None
    negative scale   strong accent6, partial accent3, none tx2
                     legend words: High / Moderate / Low

A negative scale is for a table where a strong rating is a bad thing: a risk
register, an exposure, a difficulty column. A table may set the direction for
the whole table, and one column may differ from the rest.

"Yes", "no", "high", "medium" and "low" as cell TEXT are the wrong form for
that judgement. Text cells carry facts: names, figures, examples.

### Legend

    swatch           140487 x 128012, gap to the word 43225
    gap between items 300000
    size             11 pt for the legend row under a table, 8 pt for a footer legend

## Row labels and cards

A row label is a filled rectangle: fill tx2, text lt1, bold, LEFT aligned,
middle anchored, 90 percent line spacing, insets 91425 / 45700. python-pptx
centres the text of an autoshape unless you say otherwise, so set the
alignment every time. The body beside it is a plain box with bullets, insets
91425 / 45700, middle anchored, left aligned.

A card head is a filled rectangle in tx2 with CENTRED bold lt1 text at
14 pt, and the card body is a plain box under it at 12 pt, left aligned.

## What the page may not do

    no hex colour written out, no colour outside the theme
    no font outside Arial, Trebuchet MS and Futura Medium
    no size under 11 pt except the footnote and a rating legend at 8
    no em dash, no en dash, anywhere
    no CJK character, anywhere
    no shape over the title, the footer rule, the logo, the copyright or the page number
    no photograph, no logo wall, no map, no icon the brand pack does not carry
