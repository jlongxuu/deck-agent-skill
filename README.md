# Deck Agent Skill

Deck Agent Skill is a Claude Skill that turns research notes into editable PowerPoint slides using a template tailored to a firm's brand and formatting rules. It can also edit existing decks and check layouts, source links, and chart labels before delivery.

![Research slide mapping data center projects and comparing them by region](docs/evidence/landscape-example.png)

*Example from a research deck on data center projects in desert regions.*

[More examples](docs/examples/README.md)

The [skill test deck example](docs/evidence/skill-output.png) shows an editable PowerPoint chart and linked sources.

The [skill folder](skill/dwdg-slides/) contains the PowerPoint template, layout and sourcing rules, working code examples, and the [deck checker](skill/dwdg-slides/scripts/check_deck.py). The folder is packaged as a zip for Claude, with `dwdg-slides/` as the root.

The same setup can work with another firm's PowerPoint template. Start with that firm's slide master, update the layout, typography, and sourcing rules in `reference/`, and change the brand-specific checks to match. For example, the checker uses DWDG's fonts and colours when reviewing slides.

## Run the checker demo

If someone changes the data behind a PowerPoint chart, a label written as text can still show the old number. The checker reads both values and tells the analyst where they disagree. It also checks for text overflow, overlapping shapes, and missing source links.

From the repository root, in a Python environment:

```bash
python3 -m pip install -r requirements.txt
python3 scripts/dev/fixture_chart_labels.py
```

The demo builds four small decks and runs the checker against each one. The clean slide passes. On the slide with the stale label, the checker identifies the chart and year and reports that the label says **2.6** while the chart data says **2.8**. The report for that slide says `FAIL`, and the script ends with `fixture PASS` when all four cases behave as expected. The demo runs locally with Python.

To check another deck, run `python3 skill/dwdg-slides/scripts/check_deck.py path/to/deck.pptx`. Add `--sources path/to/sources.yaml` to check the deck's citations against its source register.

## Why I switched to a skill

The first version filled fixed slots in PowerPoint and think-cell. It worked for the layouts I'd mapped. A page with bullets on the left and a small table in the lower-right corner still needed a new layout and slot mapping. The skill can compose that page within the same brand template, and consultants can load it in Claude without setting up a local engine.

The [handoff](docs/HANDOFF.md) covers the transition. The [original engine notes](docs/legacy-engine.md) explain the slot mapping, chart generation, and checks used in the first version.
