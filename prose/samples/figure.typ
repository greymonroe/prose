// The sample document's figure (Help ▸ Sample Document): a bar chart of made-up data, drawn by Typst
// when the sample opens, at Nature's single-column width.
#set page(width: 89mm, height: 58mm, margin: 0pt)
#set text(font: ("Helvetica", "Arial", "Liberation Sans", "DejaVu Sans"), size: 6pt)
#let x0 = 13mm          // the y axis
#let y0 = 50mm          // the x axis
#let k = 42mm / 60      // millimetres per centimetre of height
#let bar(x, v, colour) = place(top + left, dx: x, dy: y0 - v * k, rect(width: 20mm, height: v * k, fill: colour, stroke: none))
#let label(x, body) = place(top + left, dx: x, dy: y0 + 1.6mm, box(width: 20mm, align(center, body)))

#place(top + left, dx: 1mm, dy: 1.5mm, [Shoot height (cm)])
#place(top + left, dx: x0, dy: y0 - 42mm, line(start: (0mm, 0mm), end: (0mm, 42mm), stroke: 0.5pt))
#place(top + left, dx: x0, dy: y0, line(start: (0mm, 0mm), end: (72mm, 0mm), stroke: 0.5pt))
#for v in (0, 20, 40, 60) {
  place(top + left, dx: x0 - 1.2mm, dy: y0 - v * k, line(start: (0mm, 0mm), end: (1.2mm, 0mm), stroke: 0.5pt))
  place(top + left, dx: 0mm, dy: y0 - v * k - 1.1mm, box(width: x0 - 2mm, align(right)[#v]))
}
#bar(24mm, 38, rgb("#5b7fb8"))
#bar(54mm, 52, rgb("#e3a72f"))
#label(24mm)[Shade]
#label(54mm)[Full sun]
#place(top + left, dx: 24mm, dy: y0 - 38 * k - 3mm, box(width: 20mm, align(center)[38]))
#place(top + left, dx: 54mm, dy: y0 - 52 * k - 3mm, box(width: 20mm, align(center)[52]))
