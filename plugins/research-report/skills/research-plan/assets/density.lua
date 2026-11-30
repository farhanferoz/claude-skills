--[[ density.lua: how text-heavy a document is, by measures that do not grow with its length.

A plan with more items may be longer; it must not be denser. So the measures are maxima per unit, never totals:
the longest prose paragraph, the longest list item (a lesson is one), the longest table cell. A document is judged
against a REFERENCE the reviewer approved (named in the plan's config), never against a typed number.

Two uses:
  * as a module: `local density = dofile(dir .. "density.lua")[1]`, then `density.measure(doc)` -> { units = every
    paragraph, list item and cell with its words and place, max = the longest of each kind, items_in = items per
    section };
  * as a filter: `pandoc REF.md -L density.lua -M density-out=OUT.json -o /dev/null` writes those maxima as JSON
    (the explainer-page budget reads a reference this way, so the measure exists once).
A section whose heading starts with "Internal sources" is skipped: it is dropped before a plan is shared.
]]

local S = pandoc.utils.stringify
local M = {}

function M.word_count(s)
  local n = 0
  for _ in s:gmatch("[%w][%w'%.,%%%-/]*") do n = n + 1 end
  return n
end

-- Every unit of the document: { kind = "paragraph"|"item"|"cell", words = n, where = "...", text = "..." }, plus the
-- longest of each kind (`max`) and the number of items in each section (`items_in`, for a lesson count).
function M.measure(doc)
  local units, max, items_in = {}, { paragraph = 0, item = 0, cell = 0 }, {}
  local section, skipping = "opening", false
  local function add(kind, text, where)
    local words = M.word_count(text)
    table.insert(units, { kind = kind, words = words, where = where, text = text })
    if words > max[kind] then max[kind] = words end
  end
  local function walk(blocks)
    for _, b in ipairs(blocks) do
      if b.t == "Header" then
        section = S(b.content)
        skipping = b.level <= 2 and section:lower():find("^internal sources") ~= nil
      elseif skipping then
        -- dropped when shared
      elseif b.t == "Para" or b.t == "Plain" then
        add("paragraph", S(b), section)
      elseif b.t == "OrderedList" or b.t == "BulletList" then
        items_in[section:lower()] = (items_in[section:lower()] or 0) + #b.content
        for n, item in ipairs(b.content) do add("item", S(item), section .. ", item " .. n) end
      elseif b.t == "Table" then
        for _, body in ipairs(b.bodies) do
          for r, row in ipairs(body.body) do
            for _, cell in ipairs(row.cells) do add("cell", S(cell.contents), section .. ", row " .. r) end
          end
        end
      elseif b.t == "BlockQuote" or b.t == "Div" then
        walk(b.content)
      end
    end
  end
  walk(doc.blocks)
  return { units = units, max = max, items_in = items_in }
end

-- As a filter: write the maxima of the document to `density-out`. (The module table is also the filter, so
-- `dofile` and `-L` share one file.)
function M.Pandoc(doc)
  local out = doc.meta["density-out"] and S(doc.meta["density-out"])
  if not out then return nil end
  local m = M.measure(doc).max
  local fh = assert(io.open(out, "w"))
  fh:write(string.format('{"paragraph": %d, "item": %d, "cell": %d}\n', m.paragraph, m.item, m.cell))
  fh:close()
  return nil
end

return { M }  -- a list of one filter: pandoc runs M.Pandoc; dofile(...)[1] is the module
