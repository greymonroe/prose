// prose: a cover letter's pages (the Cover Letter template). The letterhead is your details (File ▸
// Your Details…), the date the day's, the editor's address and the manuscript's details from the
// manuscript; the body is the letter as written. Its PDF is typeset in LaTeX (journal.latex), the
// same design.

// A figure at its true size, with any crop (millimetres off each edge), centred over the text
// block even when it is wider; its alt text for screen readers
#let truesize(path, width: auto, page: none, alt: none, crop-top: 0mm, crop-bottom: 0mm, crop-left: 0mm, crop-right: 0mm) = layout(size => {
  let img = if page == none { image(path, width: width, alt: alt) } else { image(path, width: width, page: page, alt: alt) }
  let cropped = crop-top > 0mm or crop-bottom > 0mm or crop-left > 0mm or crop-right > 0mm
  let shown = if cropped {
    let full = measure(img)
    // (the picture at its full height as well as its width: given only a width, Typst fits it to
    // the shorter box by centring it, and the crop lands (top + bottom) / 2 too far down it)
    let whole = if page == none { image(path, width: full.width, height: full.height, alt: alt) } else { image(path, width: full.width, height: full.height, page: page, alt: alt) }
    box(width: full.width - crop-left - crop-right, height: full.height - crop-top - crop-bottom, clip: true,
      move(dx: -crop-left, dy: -crop-top, whole))
  } else { img }
  let w = if type(width) == length { width - crop-left - crop-right } else { none }
  // (wider than the text: centred on it, over both margins alike. Typst centres it itself in a figure,
  // so it's moved from the left of a box the text's width, not from where Typst put it, which moved
  // it 10 mm too far left for a 180 mm figure on A4)
  if w != none and w > size.width {
    box(width: size.width, align(left, move(dx: -(w - size.width) / 2, box(width: w, shown))))
  } else { shown }
})

#let horizontalRule = line(start: (25%, 0%), end: (75%, 0%))
#let divider = horizontalRule

#set document(title: [Cover letter])
#set page(paper: "$if(paper)$$paper$$else$us-letter$endif$", margin: (x: 25.4mm, top: 20mm, bottom: 25mm), numbering: none)
#set text(font: ("Palatino", "Palatino Linotype", "Book Antiqua", "TeX Gyre Pagella", "P052", "URW Palladio L", "Georgia"), size: $if(normal-size)$$normal-size$pt$else$11pt$endif$, lang: "en")
#set par(justify: $if(ragged)$false$else$true$endif$, leading: 0.62em, spacing: 0.95em)
#set text(hyphenate: $if(hyphenate)$true$else$false$endif$)   // (a word broken with a hyphen at a line's end only with Layout ▸ Hyphenate on: never in the title, the authors or a heading)
#show heading: set text(size: 1em, weight: "bold")
#show heading: set block(above: 1.2em, below: 0.6em)
// (a figure floated to a page's top or bottom stays in the section it's placed in: those still to be
// placed go before the next heading, of any level)
#show heading: it => { place.flush(); it }
#show raw.where(block: true): it => block(fill: luma(245), inset: (x: 8pt, y: 6pt), radius: 3pt, width: 100%, par(leading: 0.5em, justify: false, text(size: 0.85em, it)))
#set list(indent: 1em)
#set enum(indent: 1em)
// (anything else a letter may hold: equations, figures, tables)
#set math.equation(numbering: "(1)", supplement: [equation])
#show figure.where(kind: image): set figure(supplement: [Fig.])
#show figure.where(kind: table): set figure(supplement: [Table])
#show figure.where(kind: table): set figure.caption(position: top)
#show figure.caption: set align(left)
#set table(inset: 6pt, stroke: none)

// The letterhead: your name in small capitals over a thin rule, the rest on the right
#grid(columns: (1fr, auto), align: (left + bottom, right + bottom), column-gutter: 14pt,
  [#text(size: 17pt, tracking: 0.03em)[#smallcaps[$if(letterhead.name)$$letterhead.name$$else$Your Name$endif$]]$if(letterhead.position)$ \ #text(size: 9.5pt, fill: luma(80))[$letterhead.position$]$endif$],
  text(size: 8.5pt, fill: luma(70))[$if(letterhead.department)$$letterhead.department$ \ $endif$$if(letterhead.institution)$$letterhead.institution$ \ $endif$$for(letterhead.address)$$it$ \ $endfor$$if(letterhead.email)$$letterhead.email$$endif$$if(letterhead.phone)$ · $letterhead.phone$$endif$])
#v(3pt)
#line(length: 100%, stroke: 0.6pt + luma(130))
#v(14pt)
$if(date)$
#align(right)[$date$]
#v(4pt)
$endif$
$if(recipient)$
$for(recipient)$$it$$sep$ \ $endfor$
#v(10pt)
$endif$

$body$

#v(8pt)
$if(closing)$$closing$$else$Sincerely,$endif$
#v(30pt)
$if(letterhead.name)$$letterhead.name$$else$Your Name$endif$$if(letterhead.position)$ \ #text(size: 10pt)[$letterhead.position$]$endif$$if(letterhead.institution)$ \ #text(size: 10pt)[$letterhead.institution$]$endif$
