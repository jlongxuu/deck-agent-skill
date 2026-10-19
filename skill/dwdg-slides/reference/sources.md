# sources.yaml: the deck's own source file

There is no source library on anybody's machine. A deck carries its sources
in one file beside it, `sources.yaml`, and that file travels with the deck
every time. Hand both back together, and ask for both back when a consultant
sends a deck for a change.

## The record

One record per source. The fields are the ones the house has always used.

```yaml
- key: usgs_phosphate_2026
  label: USGS 2026
  kind: url
  url: https://example.org/report.pdf
  tier: T1
  what: what the document is and what it says
  as_of: 2026-02
  evidence: the sentence or the figures read at the time, one or two lines
  verified_at: 2026-10-19T11:04:00
  verified_by_words: "I opened all four and they say what the pages claim"
```

    key                lowercase letters, digits and underscores, starting
                       with a letter. It is how a page refers to the source.
    label              what the footnote prints: at most three words, the
                       organisation and a year.
    kind               model | document | url
    url                required when kind is url, http or https
    tier               T1 | T2 | T3 | T4 | UNKNOWN
    what               required when kind is document: the file or the
                       publication named, and what it says. An organisation
                       name alone is not a source.
    as_of              the data cut-off or the publication date
    evidence           the figures or the sentence that carry the claim
    verified_at        when a PERSON opened it (see below)
    verified_by_words  what that person wrote when they said so

The tiers: T1 is a primary or audited document (a statistical agency, an
annual report, a filing). T2 is a reputable secondary source. T3 is an
analyst opinion and never goes on a client page as a cited claim. T4 is
weaker than that.

A T3 judgement may still be STATED by the page in the firm's own words and
backed by the T1 and T2 claims underneath it. Never cite a T3 source to
smuggle its sentence onto a page.

## Verification

`verified_at` and `verified_by_words` record that a PERSON opened the source
and confirmed it carries what the page claims.

**Never write them because you read the source, followed the link, or
believe it is fine.** The stamp is a consultant's. Write them only after the
consultant has told you, in their own words, that they went and looked, and
copy their words verbatim into `verified_by_words`. The two fields go
together; one without the other is a record of nothing.

Their words have to name what they checked. A blanket phrase ("all of
them", "every one") covers the lot; otherwise record only the keys they
actually mentioned, by key or by label, and ask about the rest. "Both" means
the two they just named.

When a page cites a url nobody has opened, say so in the answer that
delivers the page: give the consultant the list of keys, say that a page
meant for a client is not ready until they are checked, and ask them to
look. `scripts/check_deck.py --sources sources.yaml` lists them for a whole
deck so they can be done in one sitting.

## Correcting a record

Correct the record in place. Do not delete a cited source: the pages would
be left citing a label that is no longer defined. If a source turns out to
be wrong, the pages that hang on it change too, and that is a change to
propose before making.

## Copying sources between decks

A copy, never a reference. The two files are independent afterwards, so a
later correction in one is not silently carried by the other. If a key
exists in both files with different content, stop and name it: only a person
knows which version is right.

## How a source reaches the page

The footnote prints the labels, separated by "; ", in the order a reader
meets them on the page. A record with a url prints its label as a hyperlink
to that url, underlined, in the theme's `hlink` colour. A record with no url
prints as plain text. Sources are never numbered and nothing on the page
raises a number pointing at one.

    Sources: USGS 2026; CRU Sulphur; Argus 2023

A page whose figures all come from one source still prints that one source.
