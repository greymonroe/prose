---
abstract: |
  We describe a made-up study of leaf shape in a fictional orchard, written only to test prose's conversions. Every element a paper needs appears once.
affiliations:
- id: 1
  name: Department of Examples, Sample University
authors:
- affiliation: 1
  corresponding: true
  family: Writer
  given: Test
keywords:
- testing
- conversion
title: A sample paper for prose's tests
---

# Introduction

Leaves vary in *shape* and **size**, and CO~2~ uptake scales with area^2^ in this toy model [@smith2020; @jones2019]. The layout is in @fig-layout and the counts in @tbl-counts.[^1]

![The orchard layout, a test figure placed at its true size.](assets/0123abcd.pdf){#fig-layout page="1" width="180mm"}

The expected value follows @eq-mean, where $\mu$ is the mean and $n$ the sample size:

[$$\bar{x} = \frac{1}{n}\sum_{i=1}^{n} x_i$$]{#eq-mean}

::: {#tbl-counts}
+------------+---------------------------+
| Block      | Trees                     |
|            +-------------+-------------+
|            | Affected    | Healthy     |
+============+=============+=============+
| North      | 10          | 3           |
+------------+-------------+-------------+
| South      | 2           | 7           |
+------------+-------------+-------------+

: Trees per block. The header cells are merged.
:::

# Methods

1.  Measure every leaf.
2.  Record the `width` in millimetres.

> A quoted passage, for blockquotes.

Code and links: see [the pandoc manual](https://pandoc.org/MANUAL.html). Fonts: [this phrase]{font="Arial"} and [this one]{size="14"}.

::: pagebreak
:::

::: landscape
A wide section on a landscape page.
:::

[^1]: A footnote with $x^2$ inside.
