# What this tool set cannot draw

Hand-written, because it names things that do not exist: nothing in
brand/dwdg/mapping.yaml describes a scatter chart or a locator map, so no
generator can derive this list. engine/layout_catalogue.py reads it verbatim
and puts it under the catalogue, so the agent can quote it before any page is
built rather than after three layouts have failed.

Keep it to what a consultant actually asks for, in their words. One line each.

## Charts the think-cell objects on the master cannot draw

- Scatter chart, one variable against another.
- Bubble chart.
- Horizontal bar chart (the columns on the master stand upright).
- Pie or doughnut chart.
- Area chart, radar chart, box plot, histogram.
- A second value axis, or a log axis.

## Things drawn on top of a chart

- A threshold, target or average line across the plot.
- Arrows, callouts, annotation boxes, a highlighted band or region.
- A label moved, a segment pulled out, a series drawn in a second style.

## Pictures

- Photographs.
- Maps, including a small locator inset.
- Logos, flags, icons, screenshots, QR codes.
- Anything pasted from another file as an image.

## Page composition

- More than one think-cell chart on a page.
- A chart and a picture on the same page.
- A free arrangement of boxes and arrows: a process chain, an org chart, a
  timeline, a value-chain diagram with its own connectors.
- Any geometry set by hand: a box moved or resized, the title moved, a font
  size chosen for one slot, a colour outside the brand roles.

## What to do instead

Say which of these the request needs, then offer the nearest thing the
catalogue does carry, with the trade-off in one line. Two examples:

- Two variables against each other: the catalogue has no scatter. A table
  with one row per option and one column per variable carries the same
  comparison and reads without a legend (data_table), or two columns of a
  chart page if one variable is the point.
- A value chain with a locator map: the diagram and the map are both out.
  A table with one column per link of the chain, one row per attribute,
  carries the same content (data_table); the locations become a column.
