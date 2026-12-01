---
abstract: |
  This is a sample document: a short, made-up paper that shows what prose does, a feature in each section. Change anything you like. It's a copy that isn't saved anywhere until you choose File ▸ Save As, and Help ▸ Sample Document brings back a fresh one.
affiliations:
- id: 1
  name: Department of Examples, Sample University
authors:
- affiliation: 1
  corresponding: true
  family: Davis
  given: Matthew
- affiliation: 1
  family: Rivera
  given: Sam
keywords:
- sample
- sunflowers
title: Welcome to prose
---

# Writing

You write with a ribbon, styles and keyboard shortcuts, and the pages are laid out the way the journal lays them out. This one follows *Nature*'s template; Layout ▸ Journal switches it to any of the others, and the headings, numbering, references and figure labels follow.[^1] The page breaks you see are where the typeset pages break: View ▸ Typeset Pages shows those pages beside the text.

The ribbon follows what you select. Click the figure below and its Picture tab appears; click back into the text and you're back where you were.

# Figures

Figures are placed at their true size, so 5 pt text stays 5 pt, and each one stays linked to its file: export it again from R or mosaic and it updates here (@fig-heights). Insert ▸ Picture, or dragging a PDF, SVG or PNG onto the page, places one.

![Shoot height of sunflowers grown in shade and in full sun, four weeks after sowing (made-up data). Each bar is the mean of 12 plants. A figure's caption is numbered for you, and its references in the text follow when figures move.](assets/SAMPLE_FIGURE){#fig-heights page="1" width="SAMPLE_W" height="SAMPLE_H" alt="Bar chart: sunflowers grown in shade reached a mean of 38 cm, those in full sun 52 cm."}

# Tables and numbers from R

@tbl-heights gives the same numbers. Insert ▸ Table from File links a table to the CSV file R writes, and it updates when R runs again; Insert ▸ Value from File does the same for a single number in a sentence.

::: {#tbl-heights}
  Treatment      Plants   Mean height (cm)
  ------------- -------- ------------------
  Shade            12            38
  Full sun         12            52

  : Shoot height after four weeks.
:::

# Equations

Insert ▸ Equation (or ⌃=) puts an equation in the text, typeset as the journal prints it. A numbered one, @eq-growth, can be referred to like a figure:

[$$h(t) = h_0 \, e^{rt}$$]{#eq-growth}

where $h_0$ is the height at sowing and $r$ the growth rate.

# Citations

Citations come from Zotero, Paperpile or a .bib file, and the reference list is written in the journal's style as you go [@darwin1859; @watson1953]. References ▸ Insert Citation adds one; References ▸ Check References looks for retracted papers and preprints that have since been published.

# Working with co-authors

Track Changes and comments keep who made them, also in the Word files you send to co-authors and get back. Sam suggested a change to the next sentence, and left a comment on it: Review ▸ Accept or Reject decides.

[Sunflowers in shade grew taller.]{.deletion author="Sam Rivera" date="2026-11-01T09:30:00Z" sid="1"}[Sunflowers in full sun grew taller, as expected for a plant that tracks the sun.]{.insertion author="Sam Rivera" date="2026-11-01T09:30:00Z" sid="2"} []{.comment-start comment-id="sample-c1"}The difference was 14 cm.[]{.comment-end comment-id="sample-c1"}

Review ▸ Combine brings in several co-authors' copies of a Word file at once, and Review ▸ Annotated PDF brings in the notes someone made on a PDF.

# Code

Command-line text goes in a code box (Insert ▸ Code Box, or type three backticks), kept exactly as typed:

``` bash
Rscript figures.R --out figures/
```

# Submitting

Review ▸ Check for Submission lists what the journal would send back: missing sections, word limits, figures over the column width, references without a DOI. File ▸ Submission Package then makes every file the journal asks for in one folder, with the cover letter (File ▸ Cover Letter…) and the figures given the journal's panel labels.

[^1]: Footnotes are numbered as the journal numbers them.
