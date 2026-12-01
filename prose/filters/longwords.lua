--[[
longwords.lua: long words that would run off the page (a URL, a DNA sequence, an accession or file
name) given places to break, so every line stays inside the print area: in the body, two columns,
table cells, legends, headings, the title, footnotes and the reference list. prose.lua runs it before
it sets figures and tables as Typst or LaTeX of their own, and it runs again last, after pandoc's
citation processing, for the references' URLs and DOIs. The typing view marks the same words
(editor/src/longwords.js); the LaTeX package's BibTeX file gets its own (prose/longwords.py).

Typst (the pages, Pages Beside, the PDF) and LaTeX: a word of LONG characters or more (no ordinary
word is that long; "immunohistochemistry" has 20) may break after any of its characters, as a
browser breaks a word too long for its line. Typst: each character in a box of its own (nothing is
added to the text, so a sequence copied from the PDF is the sequence, and no hyphen is ever shown at
the break); LaTeX: \hspace{0pt} between them. A shorter word is left alone, so ordinary text breaks
as before.

Tables: pandoc sets a LaTeX table without column widths in columns that never wrap (l), so one with
long entries ran off the page: such a table, wider than the line as near as can be told (its longest
entry in each column, about half the text's size a character), gets column widths in proportion to
its entries, which pandoc sets as columns that wrap (p{}), together as wide as the line. Word breaks a
word too long for its line by itself, but its AutoFit widens a table's column past the margin for
one: a Word table with a long word gets the same widths, and Word then breaks the word in its cell.
]]

local LONG = 22
local is_typst = FORMAT:match("typst") ~= nil
local is_latex = FORMAT:match("latex") ~= nil
local is_word = FORMAT:match("docx") ~= nil

-- (Typst: a string literal)
local function typst_string(s)
  return '"' .. s:gsub("\\", "\\\\"):gsub('"', '\\"') .. '"'
end

local function chars_of(s)
  local out = {}
  for _, c in utf8.codes(s) do out[#out + 1] = utf8.char(c) end
  return out
end

-- A long word as pieces with a break allowed between each
local function broken(text, code)
  local cs = chars_of(text)
  if #cs < LONG then return nil end
  if is_typst then
    local parts = {}
    for i, c in ipairs(cs) do parts[i] = "box(" .. (code and ("raw(" .. typst_string(c) .. ")") or typst_string(c)) .. ")" end
    return pandoc.Inlines({ pandoc.RawInline("typst", "#{(" .. table.concat(parts, ", ") .. ").join()}") })
  end
  -- (LaTeX: the text's own characters, escaped by pandoc, with a break allowed between each)
  local out = pandoc.Inlines({})
  for i, c in ipairs(cs) do
    if i > 1 then out:insert(pandoc.RawInline("latex", "\\hspace{0pt}")) end
    out:insert(code and pandoc.Code(c) or pandoc.Str(c))
  end
  return out
end

local function Str(s)
  return broken(s.text, false)
end

-- (inline code is one element, spaces and all: broken only when one of its words is too long,
-- so "samtools sort -o x_1.bam" still breaks at its spaces)
local function Code(c)
  for w in c.text:gmatch("%S+") do
    if #chars_of(w) >= LONG then return broken(c.text, true) end
  end
  return nil
end

-- (a picture's description and a link's address aren't printed text: left as they are)
local function Image(img)
  return img, false
end

-- LaTeX tables wider than the line, Word tables with a long word: column widths in proportion to
-- their entries
local text_mm = nil
local function table_widths(tbl)
  for _, cs in ipairs(tbl.colspecs) do
    if type(cs[2]) == "number" then return nil end   -- (widths of its own: as they are)
  end
  local widest = {}
  local function rows_of(rows)
    for _, row in ipairs(rows) do
      local c = 1
      for _, cell in ipairs(row.cells) do
        if cell.col_span == 1 then
          local n = utf8.len(pandoc.utils.stringify(cell.contents)) or 0
          if n > (widest[c] or 0) then widest[c] = n end
        end
        c = c + cell.col_span
      end
    end
  end
  rows_of(tbl.head.rows)
  for _, body in ipairs(tbl.bodies) do rows_of(body.head); rows_of(body.body) end
  rows_of(tbl.foot.rows)
  local n = #tbl.colspecs
  local total, mm = 0, 0
  for i = 1, n do
    total = total + math.max(widest[i] or 0, 3)
    mm = mm + ((widest[i] or 0) * 0.5 * 10 + 12) * 25.4 / 72
  end
  if total == 0 then return nil end
  if is_word then
    -- (Word: a table with a long word, which Word's AutoFit would widen past the margin rather than break)
    local long = false
    tbl:walk({ Str = function(x) if (utf8.len(x.text) or 0) >= LONG then long = true end end })
    if not long then return nil end
  elseif mm <= (text_mm or 150) then
    return nil
  end
  -- (each column's share by its longest entry, none narrower than half an even share)
  local shares, sum = {}, 0
  for i = 1, n do
    shares[i] = math.max(math.max(widest[i] or 0, 3) / total, 0.5 / n)
    sum = sum + shares[i]
  end
  for i = 1, n do tbl.colspecs[i][2] = shares[i] / sum * 0.98 end
  return tbl
end

local function Pandoc(doc)
  local tw = doc.meta["prose-text-width-mm"]
  if tw then text_mm = tonumber(pandoc.utils.stringify(tw)) end
  if is_word then return doc:walk({ Table = table_widths }) end
  if not (is_typst or is_latex) then return doc end
  if is_latex then doc = doc:walk({ Table = table_widths }) end
  return doc:walk({ traverse = "topdown", Image = Image, Str = Str, Code = Code })
end

return { { Pandoc = Pandoc } }
