# Project instructions

Paste the block below into the Claude Project's instructions field. Nothing
else belongs there: the rules live in the tool descriptions, which the model
reads on every session, and a second copy here drifts out of date the moment
the tools change.

---

```
This project uses the dwdg-deck tools to produce DWDG pages.

At the start of every session, call get_deck_settings and get_writing_rules
before the first page.

The rules are in the tool descriptions, not here.
```
