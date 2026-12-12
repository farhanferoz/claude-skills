--[[
auto_table_widths.lua — proportional table column widths at build time.

Problem this solves (recurring, user-flagged):
  Pandoc pipe tables with a uniform `|---|---|` delimiter give every column an
  equal share of the page. A two-column "Symbol | Meaning" table then hands the
  tiny symbol column half the width, leaving a large empty gap before the text.

  The naive fix — width proportional to each column's longest *cell* — fails the
  opposite way on a wide table with one long-prose column: that column's 150-char
  cell dominates the proportion and starves the short columns below the width of
  their own longest word, so a header like "Regulatory" wraps mid-word to
  "Regulator-y". (Observed: the venue-comparison table, 3 cols, one long-prose col.)

Fix (word-aware floor, then proportional remainder):
  1. floor[j] = the width the column needs so its longest UNBREAKABLE token (a
     word, splitting at spaces, hyphens, underscores, slashes — LaTeX's break
     points) never wraps mid-word. Expressed as a fraction of the text measure
     via CAP, an estimate of characters-per-line at the body size.
  2. Hand every column its floor first; distribute the LEFTOVER width
     proportional to each column's longest cell (so the prose column still gets
     the lion's share, the label column stays snug — the original intent).
  3. If the floors alone exceed the target (a genuinely too-dense table), scale
     them down proportionally rather than overflow.
  Authors write plain `|---|` and never tune dashes. Deterministic.

Heuristic for "rendered length":
  Stringify the cell, then discount LaTeX-math markup that inflates the raw
  character count ($, control words \foo, and { } _ ^), so `$\mu(x),\sigma(x)$`
  is measured at roughly its on-page width, not its source width.

Tuning knobs:
  TARGET  total width fraction (<1 leaves room for inter-column padding so the
          table never overflows the right margin).
  CAP     assumed characters-per-line for the full text measure at the body
          size; the word floor is longest-word / CAP. Lower = safer against
          mid-word wraps (wider floors), at the cost of denser tables degrading
          sooner. ~80 suits 11pt Palatino over the template's ~7.3in measure.
  FLOOR   hard minimum per-column fraction, a backstop for empty/symbol columns.
]]

local TARGET = 0.96
local CAP = 80
local FLOOR = 0.04
-- A table estimated at most this many text lines is kept whole: \keepspace (defined in
-- book_chapter.tex) moves it to the next page rather than split it. Longer tables may
-- split, as they must. 2026-11-30: a 3-row table split 2 + 1 across pages.
local KEEP_WHOLE_LINES = 30
-- The rules above, below and under the header take about this many lines of height.
local RULE_LINES = 2
-- Characters a full-measure line of TABLE text holds (tables are set \small, a step
-- below body type). Measured 2026-11-30 on the shared-note build (10pt body): ~130 a
-- line; 110 leaves room for column padding. CAP above stays the conservative figure
-- for the no-mid-word floor; this one estimates how many lines a header or a table takes.
local TABLE_CAP = 110
-- When every BODY cell fits on one line, give each column exactly that and no less.
-- Measured 2026-12-12 on the sphere note's build (11pt body, tables \small): table
-- glyphs 4.6-4.9 pt over a 527 pt measure, about 105 characters a line, and 12 pt of
-- \tabcolsep padding a column (about 3 characters). The proportional split below
-- ignored that padding and counted header length (headers are balanced onto two
-- lines anyway), so six short-celled tables there wrapped a 14-to-41-character label
-- with room to spare. FIT_CAP is set below the measured 105 so the fit test errs
-- toward the old split, never toward an overflow.
local FIT_CAP = 100
local PAD_CHARS = 3
-- A paragraph this short just before a table introduces it, and moves with it.
local LEAD_IN_CHARS = 200

-- Strip math markup so a cell is measured at ~its on-page glyph width.
local function clean(cell)
  local s = pandoc.utils.stringify(cell.contents)
  s = s:gsub('%$', '')              -- math delimiters take no width
  s = s:gsub('\\[a-zA-Z]+', 'xx')   -- a control word renders ~2 glyphs on average
  s = s:gsub('[{}_%^]', '')         -- grouping/scripts take no width
  return s
end

-- Whole-cell display length (drives the proportional remainder).
local function disp_len(cell)
  local s = clean(cell)
  local n = utf8 and utf8.len(s) or #s
  return math.max(n or #s, 1)
end

-- Longest unbreakable token: split at the points LaTeX can break a line
-- (space, hyphen, underscore, slash). Drives the per-column word floor.
local function word_len(cell)
  local s = clean(cell)
  s = s:gsub('[%-_/]', ' ')
  local longest = 1
  for tok in s:gmatch('%S+') do
    local n = (utf8 and utf8.len(tok)) or #tok
    if n and n > longest then longest = n end
  end
  return longest
end

local function scan(rows, natural, word)
  for _, row in ipairs(rows) do
    for j, cell in ipairs(row.cells) do
      local d = disp_len(cell)
      local w = word_len(cell)
      if not natural[j] or d > natural[j] then natural[j] = d end
      if not word[j] or w > word[j] then word[j] = w end
    end
  end
end

-- A header longer than its column wraps; left to LaTeX it leaves one orphan word on
-- the second line (2026-11-30, owner: "table headings badly formatted"). Break it
-- instead at the space nearest its middle, so it reads as two balanced lines.
local function balance_header(cell, frac)
  local blk = cell.contents[1]
  if #cell.contents ~= 1 or not (blk.t == 'Plain' or blk.t == 'Para') then return end
  local total = disp_len(cell)
  if total <= frac * TABLE_CAP then return end
  -- A header too long for two lines of its column is left to LaTeX: a forced break
  -- at its middle then only adds an orphan word (2026-12-12, 'CRPS window with the /
  -- the / light and heavy / networks' in a narrow last column).
  if total / 2 > frac * FIT_CAP then return end
  local best, best_gap, seen = nil, math.huge, 0
  for i, el in ipairs(blk.content) do
    if el.t == 'Space' then
      local gap = math.abs(seen - total / 2)
      if gap < best_gap then best, best_gap = i, gap end
      seen = seen + 1
    else
      local n = pandoc.utils.stringify(el)
      seen = seen + ((utf8 and utf8.len(n)) or #n)
    end
  end
  if best then blk.content[best] = pandoc.LineBreak() end
end

-- Rows of text the table takes, from each cell's length over its column's width.
local function estimated_lines(tbl, w)
  local function rows_lines(rows)
    local n = 0
    for _, row in ipairs(rows) do
      local tallest = 1
      for j, cell in ipairs(row.cells) do
        local per_line = math.max(w[j] * TABLE_CAP, 1)
        tallest = math.max(tallest, math.ceil(disp_len(cell) / per_line))
      end
      n = n + tallest
    end
    return n
  end
  local n = rows_lines(tbl.head.rows) + RULE_LINES
  for _, body in ipairs(tbl.bodies) do n = n + rows_lines(body.head) + rows_lines(body.body) end
  return n
end

function Table(tbl)
  local ncol = #tbl.colspecs
  if ncol == 0 then return nil end

  local natural, word = {}, {}
  scan(tbl.head.rows, natural, word)
  for _, body in ipairs(tbl.bodies) do
    scan(body.head, natural, word)
    scan(body.body, natural, word)
  end
  for j = 1, ncol do natural[j] = natural[j] or 1; word[j] = word[j] or 1 end

  -- 0. Every body cell on one line, when the table has room: each column gets its
  --    longest body cell (or its header's longest word) plus padding, scaled up to
  --    the target. Headers may still wrap; balance_header splits them evenly.
  local body_nat, head_word = {}, {}
  for _, body in ipairs(tbl.bodies) do
    scan(body.head, body_nat, {})
    scan(body.body, body_nat, {})
  end
  scan(tbl.head.rows, {}, head_word)
  local need, need_sum = {}, 0
  for j = 1, ncol do
    need[j] = math.max(body_nat[j] or 1, head_word[j] or 1) + PAD_CHARS
    need_sum = need_sum + need[j]
  end
  if need_sum <= TARGET * FIT_CAP then
    for j = 1, ncol do tbl.colspecs[j][2] = TARGET * need[j] / need_sum end
    for _, row in ipairs(tbl.head.rows) do
      for j, cell in ipairs(row.cells) do balance_header(cell, tbl.colspecs[j][2]) end
    end
    return tbl
  end

  -- 1. Per-column word floor: enough width that the longest word never breaks.
  local floor = {}
  local floor_sum = 0
  for j = 1, ncol do
    floor[j] = math.max(FLOOR, math.min(word[j] / CAP, 0.6))
    floor_sum = floor_sum + floor[j]
  end

  -- 2/3. Distribute the leftover proportional to each column's longest cell;
  --      if floors alone exceed the target, scale them down to fit.
  local nat_sum = 0
  for j = 1, ncol do nat_sum = nat_sum + natural[j] end

  local w = {}
  if floor_sum >= TARGET then
    for j = 1, ncol do w[j] = TARGET * floor[j] / floor_sum end
  else
    local leftover = TARGET - floor_sum
    for j = 1, ncol do
      local share = nat_sum > 0 and (natural[j] / nat_sum) or (1 / ncol)
      w[j] = floor[j] + leftover * share
    end
  end

  for j = 1, ncol do tbl.colspecs[j][2] = w[j] end
  for _, row in ipairs(tbl.head.rows) do
    for j, cell in ipairs(row.cells) do balance_header(cell, w[j]) end
  end
  return tbl
end

-- Lines a heading or lead-in paragraph takes, or nil if it is not one (a long
-- paragraph is not a lead-in and may stay on the page before).
local function lead_in_lines(blk)
  if blk.t == 'Header' then return 3 end
  if blk.t == 'Para' or blk.t == 'Plain' then
    local n = #pandoc.utils.stringify(blk)
    if n <= LEAD_IN_CHARS then return math.ceil(n / TABLE_CAP) + 1 end
  end
  return nil
end

-- Keep each short table whole, together with the heading or lead-in line above it:
-- \keepspace goes BEFORE the lead-in, so the two move to the next page as one
-- (2026-11-30: keeping the table alone left "C. Optional" and "A. Complete ..."
-- stranded at the foot of the page before).
local function keep_with_lead_in(blocks)
  if not FORMAT:match('latex') then return nil end
  local out, changed = pandoc.List(), false
  for _, blk in ipairs(blocks) do
    if blk.t == 'Table' then
      local w = {}
      for j, spec in ipairs(blk.colspecs) do w[j] = (type(spec[2]) == 'number') and spec[2] or (1 / #blk.colspecs) end
      local lines = estimated_lines(blk, w)
      if lines <= KEEP_WHOLE_LINES then
        local at = #out + 1
        -- The block just above, if it is a heading or lead-in; above a lead-in
        -- paragraph, its heading too (never a second paragraph).
        for k = 1, 2 do
          local prev = out[at - 1]
          local extra = prev and lead_in_lines(prev)
          if not extra or (k == 2 and prev.t ~= 'Header') then break end
          lines, at = lines + extra, at - 1
          if prev.t == 'Header' then break end
        end
        out:insert(at, pandoc.RawBlock('latex', string.format('\\keepspace{%d\\baselineskip}', lines)))
        changed = true
      end
    end
    out:insert(blk)
  end
  return changed and out or nil
end

return {
  { Table = Table },
  { Blocks = keep_with_lead_in },
}
