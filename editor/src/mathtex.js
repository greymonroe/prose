// The equation editor's tables, kept apart from the DOM so they can be tested on their own:
//   EQUATION_SHORTCUTS  what typed letters turn into (MathLive's own table, trimmed)
//   MATH_PALETTE        the Equation dialog's tabs of symbols and structures, in Word's words
//   searchPalette       the dialog's search box ("multiply", "times", "divide" …)
//   portableTex         MathLive's own commands written as standard LaTeX, for the pages, PDF,
//                       Word and LaTeX (pandoc reads only standard LaTeX maths)

// After anything but a letter: "sin" typed after "u" (as in "using") stays letters. MathLive's
// own guard, as it writes it for its Greek letters.
const NOT_AFTER_LETTER = "nothing+digit+function+frac+surd+binop+relop+punct+array+openfence+closefence+space+text";
const word = (value) => ({ after: NOT_AFTER_LETTER, value });

// Typed letters that become a function, a Greek letter or a structure. MathLive's defaults also
// turn letter pairs into operators (ch, sh, th, tg, lb, ii, ee, dx, deg …), so "chr", "change"
// and "the" came out as function names: those are gone, as are words (and, or, not, of, mod,
// mean …), units (mm, kg …), two-letter Greek (pi, mu, nu, xi: in "pin", "must", "number") and
// int/prod (in "integer", "product"). Backspace straight after one puts the letters back.
export const EQUATION_SHORTCUTS = {
  // Functions (amsmath's own names) and erf, which statistics uses
  sin: word("\\sin"), cos: word("\\cos"), tan: word("\\tan"), cot: word("\\cot"), sec: word("\\sec"), csc: word("\\csc"),
  arcsin: word("\\arcsin"), arccos: word("\\arccos"), arctan: word("\\arctan"),
  sinh: word("\\sinh"), cosh: word("\\cosh"), tanh: word("\\tanh"), coth: word("\\coth"),
  log: word("\\log"), ln: word("\\ln"), exp: word("\\exp"),
  lim: word("\\lim_{#?\\to#?}"), liminf: word("\\liminf_{#?}"), limsup: word("\\limsup_{#?}"),
  max: word("\\max"), min: word("\\min"), det: word("\\det"), gcd: word("\\gcd"), arg: word("\\arg"),
  argmax: word("\\operatorname*{arg\\,max}_{#?}"), argmin: word("\\operatorname*{arg\\,min}_{#?}"),
  erf: word("\\operatorname{erf}"), erfc: word("\\operatorname{erfc}"),
  // Greek letters by name (three letters or more)
  alpha: word("\\alpha"), beta: word("\\beta"), gamma: word("\\gamma"), Gamma: word("\\Gamma"),
  delta: word("\\delta"), Delta: word("\\Delta"), epsilon: word("\\epsilon"), varepsilon: word("\\varepsilon"),
  zeta: word("\\zeta"), eta: word("\\eta"), theta: word("\\theta"), Theta: word("\\Theta"), vartheta: word("\\vartheta"),
  iota: word("\\iota"), kappa: word("\\kappa"), lambda: word("\\lambda"), Lambda: word("\\Lambda"),
  rho: word("\\rho"), sigma: word("\\sigma"), Sigma: word("\\Sigma"), tau: word("\\tau"), upsilon: word("\\upsilon"),
  phi: word("\\phi"), Phi: word("\\Phi"), varphi: word("\\varphi"), chi: word("\\chi"),
  psi: word("\\psi"), Psi: word("\\Psi"), omega: word("\\omega"), Omega: word("\\Omega"),
  // Symbols and structures by name
  infty: word("\\infty"), infinity: word("\\infty"), nabla: word("\\nabla"), partial: word("\\partial"),
  forall: word("\\forall"), exists: word("\\exists"), times: word("\\times"), divide: word("\\div"),
  sum: word("\\sum_{#?}^{#?}"), sqrt: word("\\sqrt{#?}"), frac: word("\\frac{#?}{#?}"),
  // Typed symbols
  "+-": "\\pm", "-+": "\\mp", "!=": "\\ne", ">=": "\\ge", "<=": "\\le", "<<": "\\ll", ">>": "\\gg", "~~": "\\approx",
  "-=": "\\equiv", "->": "\\to", "<-": "\\leftarrow", "<->": "\\leftrightarrow", "=>": "\\Rightarrow", "<=>": "\\Leftrightarrow",
  "|->": "\\mapsto", "...": "\\ldots", "*": "\\cdot", "''": "^{\\prime\\prime}", "'''": "^{\\prime\\prime\\prime}",
  "%": "\\%", "&": "\\&", "$": "\\$",
  // Characters typed with Option on a Mac keyboard (MathLive made ∂ and ∆ a differential d, Ω an omega)
  "∂": "\\partial", "∆": "\\Delta", "∑": "\\sum", "∞": "\\infty", "≠": "\\ne", "≥": "\\ge", "≤": "\\le",
  "≈": "\\approx", "÷": "\\div", "¬": "\\neg", "µ": "\\mu", "Ω": "\\Omega", "π": "\\pi",
};

// The dialog's palette. Each item: [glyph, LaTeX inserted, Word's name, other words to find it by].
// #? is a box to fill in; #0 takes what is selected (or a box).
const item = ([glyph, tex, name, words = ""]) => ({ glyph, tex, name, words });
const greek = (pairs) => pairs.map(([g, tex, name]) => item([g, tex, name, "greek letter"]));

export const MATH_PALETTE = [
  { id: "operators", name: "Operators", items: [
    ["×", "\\times", "Multiply", "times multiplication product cross"],
    ["÷", "\\div", "Divide", "division divided by over"],
    ["·", "\\cdot", "Multiply (dot)", "dot product times centre dot middle dot"],
    ["±", "\\pm", "Plus or minus", "plus minus"],
    ["∓", "\\mp", "Minus or plus", "minus plus"],
    ["∝", "\\propto", "Proportional to", "proportional varies as"],
    ["≡", "\\equiv", "Identical to", "identical equivalent congruent defined as"],
    ["≈", "\\approx", "Almost equal to", "approximately about almost equal"],
    ["≠", "\\ne", "Not equal to", "not equal unequal different"],
    ["≤", "\\le", "Less than or equal to", "less equal at most"],
    ["≥", "\\ge", "Greater than or equal to", "greater equal at least"],
    ["≪", "\\ll", "Much less than", "much less"],
    ["≫", "\\gg", "Much greater than", "much greater"],
    ["∈", "\\in", "Element of", "in member element belongs"],
    ["⊂", "\\subset", "Subset of", "subset contained"],
    ["∪", "\\cup", "Union", "union or"],
    ["∩", "\\cap", "Intersection", "intersection and"],
    ["∇", "\\nabla", "Nabla", "del gradient nabla"],
    ["∂", "\\partial", "Partial differential", "partial derivative differential"],
    ["∞", "\\infty", "Infinity", "infinity infinite"],
    ["°", "\\degree", "Degree", "degree degrees celsius temperature angle"],
    ["′", "^{\\prime}", "Prime", "prime derivative minute"],
  ].map(item) },
  { id: "arrows", name: "Arrows", items: [
    ["→", "\\rightarrow", "Right arrow", "arrow right to tends yields gives"],
    ["←", "\\leftarrow", "Left arrow", "arrow left from"],
    ["↔", "\\leftrightarrow", "Left-right arrow", "arrow both ways"],
    ["⇒", "\\Rightarrow", "Implies", "double arrow right implies then"],
    ["⇔", "\\Leftrightarrow", "If and only if", "double arrow both iff equivalent"],
    ["⇌", "\\rightleftharpoons", "Equilibrium", "equilibrium reversible reaction harpoons"],
    ["↦", "\\mapsto", "Maps to", "maps to function"],
    ["↑", "\\uparrow", "Up arrow", "arrow up increase"],
    ["↓", "\\downarrow", "Down arrow", "arrow down decrease"],
  ].map(item) },
  { id: "large", name: "Large Operators", items: [
    ["∑", "\\sum_{#?}^{#?}", "Summation", "sum summation sigma total add"],
    ["∏", "\\prod_{#?}^{#?}", "Product", "product multiply pi"],
    ["∫", "\\int_{#?}^{#?}", "Integral", "integral integrate area"],
    ["∬", "\\iint", "Double integral", "double integral"],
    ["∮", "\\oint", "Contour integral", "contour line integral"],
    ["lim", "\\lim_{#?\\to#?}", "Limit", "limit tends lim"],
    ["∪", "\\bigcup_{#?}", "Union (large)", "union big"],
    ["∩", "\\bigcap_{#?}", "Intersection (large)", "intersection big"],
  ].map(item) },
  { id: "greek", name: "Greek", items: greek([
    ["α", "\\alpha", "alpha"], ["β", "\\beta", "beta"], ["γ", "\\gamma", "gamma"], ["δ", "\\delta", "delta"],
    ["ε", "\\varepsilon", "epsilon"], ["ϵ", "\\epsilon", "epsilon (lunate)"], ["ζ", "\\zeta", "zeta"], ["η", "\\eta", "eta"],
    ["θ", "\\theta", "theta"], ["ϑ", "\\vartheta", "theta (variant)"], ["ι", "\\iota", "iota"], ["κ", "\\kappa", "kappa"],
    ["λ", "\\lambda", "lambda"], ["μ", "\\mu", "mu"], ["ν", "\\nu", "nu"], ["ξ", "\\xi", "xi"], ["ο", "o", "omicron"],
    ["π", "\\pi", "pi"], ["ρ", "\\rho", "rho"], ["σ", "\\sigma", "sigma"], ["τ", "\\tau", "tau"], ["υ", "\\upsilon", "upsilon"],
    ["φ", "\\varphi", "phi"], ["ϕ", "\\phi", "phi (variant)"], ["χ", "\\chi", "chi"], ["ψ", "\\psi", "psi"], ["ω", "\\omega", "omega"],
    ["Α", "\\mathrm{A}", "Alpha"], ["Β", "\\mathrm{B}", "Beta"], ["Γ", "\\Gamma", "Gamma"], ["Δ", "\\Delta", "Delta"],
    ["Ε", "\\mathrm{E}", "Epsilon"], ["Ζ", "\\mathrm{Z}", "Zeta"], ["Η", "\\mathrm{H}", "Eta"], ["Θ", "\\Theta", "Theta"],
    ["Ι", "\\mathrm{I}", "Iota"], ["Κ", "\\mathrm{K}", "Kappa"], ["Λ", "\\Lambda", "Lambda"], ["Μ", "\\mathrm{M}", "Mu"],
    ["Ν", "\\mathrm{N}", "Nu"], ["Ξ", "\\Xi", "Xi"], ["Ο", "\\mathrm{O}", "Omicron"], ["Π", "\\Pi", "Pi"],
    ["Ρ", "\\mathrm{P}", "Rho"], ["Σ", "\\Sigma", "Sigma"], ["Τ", "\\mathrm{T}", "Tau"], ["Υ", "\\Upsilon", "Upsilon"],
    ["Φ", "\\Phi", "Phi"], ["Χ", "\\mathrm{X}", "Chi"], ["Ψ", "\\Psi", "Psi"], ["Ω", "\\Omega", "Omega"],
  ]) },
  { id: "accents", name: "Accents", items: [
    ["x̂", "\\hat{#0}", "Hat", "hat circumflex estimate estimator"],
    ["x̄", "\\bar{#0}", "Bar", "bar mean average overbar"],
    ["x⃗", "\\vec{#0}", "Vector", "vector arrow"],
    ["ẋ", "\\dot{#0}", "Dot", "dot derivative rate"],
    ["ẍ", "\\ddot{#0}", "Double dot", "double dot second derivative"],
    ["x̃", "\\tilde{#0}", "Tilde", "tilde median approximately"],
    ["x̅", "\\overline{#0}", "Overbar", "overline overbar line above mean"],
  ].map(item) },
  { id: "structures", name: "Structures", items: [
    ["a/b", "\\frac{#?}{#?}", "Fraction", "fraction divide over ratio"],
    ["√", "\\sqrt{#?}", "Square root", "root square radical"],
    ["ⁿ√", "\\sqrt[#?]{#?}", "Root", "root nth cube radical"],
    ["xⁿ", "^", "Superscript", "superscript power exponent squared"],
    ["xₙ", "_", "Subscript", "subscript index"],
    ["xₙⁿ", "#@_{#?}^{#?}", "Subscript and superscript", "subscript superscript both"],
    ["( )", "\\left(#?\\right)", "Brackets", "brackets parentheses round"],
    ["[ ]", "\\left[#?\\right]", "Square brackets", "square brackets"],
    ["{ }", "\\left\\{#?\\right\\}", "Braces", "braces curly set"],
    ["| |", "\\left|#?\\right|", "Absolute value", "absolute value modulus bars"],
    ["⟨ ⟩", "\\left\\langle#?\\right\\rangle", "Angle brackets", "angle brackets mean expectation"],
    ["(⋮)", "\\begin{pmatrix}#?&#?\\\\#?&#?\\end{pmatrix}", "Matrix", "matrix 2x2 array"],
    ["[⋮]", "\\begin{bmatrix}#?&#?\\\\#?&#?\\end{bmatrix}", "Matrix (square brackets)", "matrix square brackets array"],
    ["(ⁿₖ)", "\\binom{#?}{#?}", "Binomial", "binomial choose combinations"],
  ].map(item) },
];

// Items whose name or words start with each word of the query ("mult" finds Multiply)
export function searchPalette(query) {
  const terms = String(query || "").toLowerCase().split(/\s+/).filter(Boolean);
  if (!terms.length) return [];
  const seen = new Set(), out = [];
  for (const tab of MATH_PALETTE) {
    for (const it of tab.items) {
      const hay = `${it.name} ${it.words}`.toLowerCase().split(/[\s()-]+/).filter(Boolean);
      if (!terms.every((t) => hay.some((w) => w.startsWith(t)))) continue;
      if (seen.has(it.tex)) continue;
      seen.add(it.tex);
      out.push({ ...it, tab: tab.name });
    }
  }
  return out;
}

// MathLive's own commands as standard LaTeX. MathLive writes \differentialD, \exponentialE,
// \degree, \doubleprime, \mleft( … and leaves \placeholder{} where a box wasn't filled in; pandoc
// doesn't know them, so they reached the pages, the PDF and Word as raw TeX. Run on what the
// dialog saves and again on every equation sent to pandoc (documents saved before this).
const NAMED = {
  differentialD: "\\mathrm{d}", capitalDifferentialD: "\\mathrm{D}", exponentialE: "\\mathrm{e}",
  imaginaryI: "\\mathrm{i}", imaginaryJ: "\\mathrm{j}", rd: "\\mathrm{d}", rD: "\\mathrm{D}",
  mleft: "\\left", mright: "\\right",
};
// A superscript just before (^2, ^{…}, ^\prime): a degree sign after it needs its own base
const SUP_BEFORE = /\^(?:\{[^{}]*\}|\\[a-zA-Z]+|[^\s{\\])\s*$/;

export function portableTex(tex) {
  let s = String(tex ?? "");
  if (!s.includes("\\")) return s;
  // Boxes left empty: nothing
  s = s.replace(/\\placeholder(?:\[[^\]]*\])?\{([^{}]*)\}/g, "$1");
  for (const [name, std] of Object.entries(NAMED)) {
    // (a command name ends where its letters do; "\mathrm{d}x" needs no space after it)
    s = s.replace(new RegExp(`\\\\${name}(?![a-zA-Z])\\s?`, "g"), (m, at, all) => {
      const next = all[at + m.length];
      return std + (next && /[a-zA-Z]/.test(next) && /[a-zA-Z]$/.test(std) ? " " : "");
    });
  }
  // Two primes: as a superscript of their own, or inside one
  s = s.replace(/\^\{\s*\\doubleprime\s*\}|\^\s*\\doubleprime(?![a-zA-Z])\s?/g, "''");
  s = s.replace(/\\doubleprime(?![a-zA-Z])\s?/g, "\\prime\\prime ");
  // The degree sign: a superscript ring (gensymb's \degree isn't in every journal's LaTeX)
  let out = "", rest = s, m;
  const DEG = /\\degree(?![a-zA-Z])\s?/;
  while ((m = DEG.exec(rest))) {
    const before = out + rest.slice(0, m.index);
    out = before + (SUP_BEFORE.test(before) ? "{}^{\\circ}" : "^{\\circ}");
    rest = rest.slice(m.index + m[0].length);
  }
  return out + rest;
}
