// The comment cards' places in the margin (comments.js), on their own so they can be tested

// Where each card goes down the margin: tops, where each one's words are (in order); heights, the
// cards'. One under another, none overlapping; the active card (its index) level with its words, as
// Word lines up the comment you're in, the cards above moved up and those below down to make room.
// The active card is always level with its words: if those above would go off the top (more cards
// than room above it), the first of them are stacked at the top, overlapping, each a little below
// the one before (step), so the card beside the words is always theirs
export function cardTops(tops, heights, active = -1, gap = 8, step = 6) {
  const n = tops.length, y = new Array(n);
  const down = (from) => { for (let i = from; i < n; i++) y[i] = Math.max(tops[i], i ? y[i - 1] + heights[i - 1] + gap : 0); };
  if (active < 0 || active >= n) { down(0); return y; }
  y[active] = Math.max(tops[active], 0);
  down(active + 1);
  for (let i = active - 1; i >= 0; i--) y[i] = Math.min(tops[i], y[i + 1] - heights[i] - gap);
  if (n && y[0] < 0) for (let i = 0; i < active; i++) y[i] = Math.min(Math.max(y[i], i * step), y[active]);
  return y;
}

// The same in the comments' column, which is at the page's zoom (it hangs inside the page: app.css
// #comments): tops, where each one's words are on screen; heights, the cards' on screen; base, the
// column's top on screen; k, the zoom (and a pinch's stretch). The cards' tops in the column's own
// pixels, which the zoom stretches back to screen: each card level with its words at any zoom, the
// gap between cards zoomed with them
export function columnPlaces(tops, heights, base, k = 1, active = -1, gap = 8, step = 6) {
  if (!(k > 0)) k = 1;
  return cardTops(tops.map((t) => (t - base) / k), heights.map((h) => h / k), active, gap, step);
}
