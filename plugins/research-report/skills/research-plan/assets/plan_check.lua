--[[ plan_check.lua: refuse a plan whose text a reader cannot decode, before it becomes a PDF.

Every rule here is a review comment that came back round after round on a real plan; references/plan-rules.md
gives the full list with the reason for each. A rule that a script can decide lives here,
so it cannot be skipped; the rest is the cold reader's job.

Run inside the PDF build (scripts/build_plan.sh), after share_note.lua has dropped the internal section. Settings
come from the plan's config (metadata key `plan-check`, see assets/plan.config.example.yaml); every key has a
default. The filter changes nothing in the document: it writes every decision to stderr, writes the list of every
number with its sentence to `numbers-out` when set, and stops the build naming each problem and its remedy.
]]

local S = pandoc.utils.stringify
-- The density measure lives once, in density.lua beside this filter (the explainer-page budget uses it too).
local density = dofile((PANDOC_SCRIPT_FILE or ""):match("^(.*[/\\])") .. "density.lua")[1]
local word_count = density.word_count

local function log(msg) io.stderr:write("plan_check: " .. msg .. "\n") end

-- Defaults, each overridable from the config.
local DEFAULT_SECTIONS = { "Words used", "What we have learned", "Plan at a glance", "Decisions" }
local DEFAULT_LESSONS_HEADING = "What we have learned"
local DEFAULT_ID_PATTERN = "^%u%d$"  -- plan item ids such as A1, B3, N2
local DEFAULT_GLYPHS = { "✓", "✔", "✗", "✘", "≈" }  -- symbols that stood in for words and read as noise
-- fact: a verdict that its own caveat undoes ("works ... one system only")
local CAVEATS = { "only", "one system", "one toy", "one case", "one problem" }
local SUCCESS_LABELS = { works = true, helps = true, fixes = true }
local EXCERPT = 70

local function trim(s) return (s:gsub("^%s+", ""):gsub("%s+$", "")) end
local function excerpt(s) s = trim(s); return #s > EXCERPT and (s:sub(1, EXCERPT) .. "...") or s end

-- True when `phrase` occurs in `lower` as whole words: no letter or digit just before or after it, so the banned
-- "our gpu" is found in "on our gpu," but not inside "four gpus".
local function has_whole_phrase(lower, phrase)
  local start = 1
  while true do
    local i, j = lower:find(phrase, start, true)
    if not i then return false end
    local before, after = lower:sub(i - 1, i - 1), lower:sub(j + 1, j + 1)
    if i == 1 then before = "" end
    if not before:match("%w") and not after:match("%w") then return true end
    start = i + 1
  end
end

-- A config value as a list of strings. pandoc 3 gives a YAML list as a "List" and a scalar as "Inlines"
-- (itself a list of words), so the type, not the shape, tells them apart.
local function list_of(value)
  if value == nil then return nil end
  local out = {}
  if pandoc.utils.type(value) == "List" then
    for _, item in ipairs(value) do table.insert(out, S(item)) end
  else
    table.insert(out, S(value))
  end
  return out
end

local function lowered_set(list)
  if not list then return nil end
  local set = {}
  for _, item in ipairs(list) do set[trim(item):lower()] = true end
  return set
end

-- Text of a run of inlines as a reader meets it, with links, maths and code masked, so a reference that sits
-- inside a link is not taken for a bare one and a formula is not read as prose.
local function text_of(inlines)
  local parts = {}
  for _, el in ipairs(inlines) do
    local t = el.t
    if t == "Link" then table.insert(parts, "<link>")
    elseif t == "Math" then table.insert(parts, "<math>")
    elseif t == "Code" then table.insert(parts, "<code>")
    elseif t == "Image" then table.insert(parts, "<image>")
    elseif t == "Space" or t == "SoftBreak" or t == "LineBreak" then table.insert(parts, " ")
    elseif t == "Str" then table.insert(parts, el.text)
    elseif t == "RawInline" or t == "Note" then -- nothing a reader sees in the body text
    elseif el.content then table.insert(parts, text_of(el.content))
    else table.insert(parts, S(el)) end
  end
  return table.concat(parts)
end

local function blocks_text(blocks)
  local parts = {}
  for _, b in ipairs(blocks) do
    if b.t == "Plain" or b.t == "Para" then table.insert(parts, text_of(b.content))
    else table.insert(parts, S(b)) end
  end
  return trim(table.concat(parts, " "))
end

-- A multiple written as 59×, 2.2x or "3 times", but not a grid size such as 64x64.
local function find_multiple(s)
  for num, sign, after in s:gmatch("(%d[%d%.,]*)%s?(×)(.?)") do
    if not after:match("%d") then return num .. sign end
  end
  for num, after in s:gmatch("(%d[%d%.,]*)x(.?)") do
    if not after:match("[%w]") then return num .. "x" end
  end
  local num = s:match("(%d[%d%.,]*)%s+times%f[%A]")
  if num then return num .. " times" end
  return nil
end

local function leading_strong(block)
  if (block.t == "Para" or block.t == "Plain") and block.content[1] and block.content[1].t == "Strong" then
    return trim(S(block.content[1]))
  end
  return nil
end

function Pandoc(doc)
  local cfg = doc.meta["plan-check"] or {}
  local function setting(key) return cfg[key] end
  local who_allowed = lowered_set(list_of(setting("who")))
  local verdict_labels = lowered_set(list_of(setting("verdict-labels")))
  local sections = list_of(setting("sections")) or DEFAULT_SECTIONS
  local lessons_heading = setting("lessons-heading") and S(setting("lessons-heading")) or DEFAULT_LESSONS_HEADING
  local max_lessons = setting("max-lessons") and tonumber(S(setting("max-lessons"))) or nil  -- else the reference's
  local reference = setting("reference") and S(setting("reference")) or nil
  local id_pattern = setting("id-pattern") and S(setting("id-pattern")) or DEFAULT_ID_PATTERN
  local glyphs = list_of(setting("glyphs")) or DEFAULT_GLYPHS
  local banned = {}
  if setting("banned") then
    for phrase, replacement in pairs(setting("banned")) do banned[phrase:lower()] = S(replacement) end
  end
  local numbers_out = doc.meta["numbers-out"] and S(doc.meta["numbers-out"]) or nil

  local problems, counts = {}, { tables = 0, cells = 0, numbers = 0 }
  local function refuse(rule, where, detail, remedy)
    table.insert(problems, string.format("[%s] %s: %s. %s", rule, where, detail, remedy))
  end

  local defined_ids, used_ids, numbers = {}, {}, {}
  local function note_ids(text, where)
    for token in text:gmatch("[%w]+") do
      if token:match(id_pattern) and not used_ids[token] then used_ids[token] = where end
    end
  end
  local function define_id_from(text)
    local id = text:match("^(%w+)[%s%.:]") or text:match("^(%w+)$")
    if id and id:match(id_pattern) then defined_ids[id] = true end
  end
  local function note_numbers(text, where)
    for sentence in (text .. " "):gmatch("(.-[%.%?!])%s") do
      if sentence:match("%d") then table.insert(numbers, where .. ": " .. trim(sentence)) end
    end
    local tail = text:match("[%.%?!]%s+([^%.%?!]*)$") or (text:find("[%.%?!]") and "" or text)
    if tail and tail:match("%d") then table.insert(numbers, where .. ": " .. trim(tail)) end
  end

  local function check_text(text, where)
    for _, glyph in ipairs(glyphs) do
      if text:find(glyph, 1, true) then
        refuse("glyph", where, "'" .. glyph .. "' in '" .. excerpt(text) .. "'",
          "Write the result in words (better, worse, level), not symbols")
      end
    end
    local lower = text:lower()
    for phrase, replacement in pairs(banned) do
      if has_whole_phrase(lower, phrase) then
        refuse("banned-phrase", where, "'" .. phrase .. "'", "Say '" .. replacement .. "'")
      end
    end
    note_ids(text, where)
  end

  local function check_references(block, where)
    local strong = leading_strong(block)
    if strong and (strong:match("^Figure %d") or strong:match("^Table %d")) then return end  -- a caption
    local text = text_of(block.content)
    for _, pattern in ipairs({ "Figure%s+%d+", "Table%s+%u?%.?%d+", "Appendix%s+%u%f[%W]" }) do
      local hit = text:match(pattern)
      if hit then
        refuse("unlinked-reference", where, "'" .. hit .. "' in '" .. excerpt(text) .. "'",
          "Link the report section it names")
      end
    end
  end

  local walk_blocks  -- forward declaration: tables and lists hold blocks

  local function check_table(tbl, where)
    counts.tables = counts.tables + 1
    local headers = {}
    for _, row in ipairs(tbl.head.rows) do
      for j, cell in ipairs(row.cells) do headers[j] = blocks_text(cell.contents) end
    end
    local verdict_col, who_col
    for j, h in pairs(headers) do
      if h:lower():find("verdict") then verdict_col = j end
      if trim(h):lower() == "who" then who_col = j end
    end
    for _, body in ipairs(tbl.bodies) do
      for r, row in ipairs(body.body) do
        local first = row.cells[1] and blocks_text(row.cells[1].contents) or ""
        local row_name = first ~= "" and first or ("row " .. r)
        local at = where .. ", table row '" .. excerpt(row_name) .. "'"
        if first == "" then
          local second = row.cells[2] and blocks_text(row.cells[2].contents) or ""
          refuse("blank-first-cell", where .. ", table row " .. r, "first cell empty, next cell '" ..
            excerpt(second) .. "'", "Name the idea or item in every row, even when rows are bundled")
        else
          define_id_from(first)
        end
        for j, cell in ipairs(row.cells) do
          counts.cells = counts.cells + 1
          local text = blocks_text(cell.contents)
          local col = headers[j] and headers[j] ~= "" and headers[j] or ("column " .. j)
          local cell_at = at .. ", " .. col
          check_text(text, cell_at)
          if text ~= "" and not text:find("%w") then
            refuse("symbol-cell", cell_at, "'" .. text .. "'", "Write the result in words, not symbols")
          end
          local multiple = find_multiple(text)
          if multiple then
            refuse("multiple-in-cell", cell_at, "'" .. multiple .. "' in '" .. excerpt(text) .. "'",
              "A table cell carries words; put the multiple in a sentence that names what it measures and " ..
              "what it is compared with, in the linked report or the text, or cut it")
          end
          if text:match("%d") then table.insert(numbers, cell_at .. ": " .. text) end
          if j == verdict_col and text ~= "" then
            local strong = cell.contents[1] and leading_strong(cell.contents[1])
            local label = strong and strong:gsub(":$", "") or text:match("^([^:]+):") or text
            label = trim(label):lower()
            local rest = text:lower():sub(#label + 1)
            if SUCCESS_LABELS[label] then
              for _, caveat in ipairs(CAVEATS) do
                if rest:find(caveat, 1, true) then
                  refuse("verdict", cell_at, "'" .. excerpt(text) .. "'",
                    "A verdict must survive its own caveat: say where it works ('works on X only') or 'unproven'")
                  break
                end
              end
            end
            if verdict_labels and not verdict_labels[label] then
              refuse("verdict", cell_at, "label '" .. label .. "'", "Use a verdict from the plan's verdict list")
            end
          end
          if j == who_col and who_allowed and text ~= "" then
            for name in (text:gsub("%s+and%s+", ",") .. ","):gmatch("([^,]+),") do
              if not who_allowed[trim(name):lower()] then
                refuse("who", cell_at, "'" .. trim(name) .. "'",
                  "Only the people in the plan's who list own work; name others as inputs in the Work cell")
              end
            end
          end
          walk_blocks(cell.contents, cell_at, true)
        end
      end
    end
  end

  local section = "(top)"
  walk_blocks = function(blocks, where, in_cell)
    for _, block in ipairs(blocks) do
      local t = block.t
      if t == "Header" then
        local text = text_of(block.content)
        if not in_cell and block.level <= 2 then section = trim(text); where = section end
        define_id_from(trim(text))
        check_text(text, where)
      elseif t == "Para" or t == "Plain" then
        local strong = leading_strong(block)
        if strong then define_id_from(strong) end
        if not in_cell then
          local text = text_of(block.content)
          check_text(text, where)
          check_references(block, where)
          note_numbers(text, where)
        else
          check_references(block, where)
        end
      elseif t == "BulletList" or t == "OrderedList" then
        for _, item in ipairs(block.content) do walk_blocks(item, where, in_cell) end
      elseif t == "BlockQuote" or t == "Div" then
        walk_blocks(block.content, where, in_cell)
      elseif t == "Table" then
        check_table(block, where)
      end
    end
  end
  walk_blocks(doc.blocks, section, false)

  -- Ids used but never defined: a reader meets "N1" or "B3" and cannot tell what it is.
  for id, where in pairs(used_ids) do
    if not defined_ids[id] then
      refuse("undefined-id", where, "'" .. id .. "' is used but never defined",
        "Define it (a table row, a bold run-in or a heading that starts with it) or write what it is")
    end
  end

  -- The plan's spine: the required sections, in order.
  local heads = {}
  for _, block in ipairs(doc.blocks) do
    if block.t == "Header" and block.level <= 2 then table.insert(heads, trim(S(block.content)):lower()) end
  end
  local last = 0
  for _, want in ipairs(sections) do
    local found
    for i, h in ipairs(heads) do
      if h:sub(1, #want) == want:lower() then found = i; break end
    end
    if not found then
      refuse("sections", "document", "no section starting '" .. want .. "'",
        "Use the plan skeleton's order: " .. table.concat(sections, ", "))
    elseif found < last then
      refuse("sections", "document", "'" .. want .. "' comes before an earlier section",
        "Use the plan skeleton's order: " .. table.concat(sections, ", "))
    else
      last = found
    end
  end

  -- Density: no paragraph, list item or table cell longer than the longest of its kind in the reference plan the
  -- reviewer approved (config `reference`). Length is not judged: a plan with more items may be longer.
  local here = density.measure(doc)
  if reference then
    local base = (PANDOC_STATE.input_files[1] or ""):match("^(.*[/\\])") or ""
    local path = reference:sub(1, 1) == "/" and reference or (base .. reference)
    local fh = io.open(path, "r")
    if not fh then error("plan_check: the reference plan '" .. path .. "' cannot be read; fix `reference` in the config") end
    local ref = density.measure(pandoc.read(fh:read("a"), "markdown"))
    fh:close()
    log(string.format("density against %s: longest paragraph %d (reference %d), list item %d (%d), cell %d (%d)",
      reference, here.max.paragraph, ref.max.paragraph, here.max.item, ref.max.item, here.max.cell, ref.max.cell))
    for _, u in ipairs(here.units) do
      if u.words > ref.max[u.kind] then
        local label = ({ paragraph = "a paragraph", item = "a list item", cell = "a table cell" })[u.kind]
        refuse("density", u.where, string.format("%s of %d words, the reference's longest is %d: '%s'", label,
          u.words, ref.max[u.kind], excerpt(u.text)),
          "Cut it to its claim; caveats and numbers stay in the linked report; a review fix replaces text, never only adds")
      end
    end
    if not max_lessons then  -- the reference's own count of lessons
      for heading, n in pairs(ref.items_in) do
        if heading:sub(1, #lessons_heading) == lessons_heading:lower() then max_lessons = n end
      end
    end
  else
    log(string.format("density NOT checked (no `reference` in the config; name a plan the reviewer approved): longest " ..
      "paragraph %d, list item %d, cell %d", here.max.paragraph, here.max.item, here.max.cell))
  end

  -- Lessons: a few long-term ones, not a list of per-system results. The count comes from the config's
  -- `max-lessons`, else from the reference plan; with neither it is not checked (logged).
  if not max_lessons then log("lesson count NOT checked (no `max-lessons` and no reference)") end
  for i, block in ipairs(doc.blocks) do
    if block.t == "Header" and trim(S(block.content)):lower():sub(1, #lessons_heading) == lessons_heading:lower() then
      for k = i + 1, #doc.blocks do
        local b = doc.blocks[k]
        if b.t == "Header" then break end
        if max_lessons and (b.t == "OrderedList" or b.t == "BulletList") and #b.content > max_lessons then
          refuse("lessons", lessons_heading, #b.content .. " lessons",
            "Keep at most " .. max_lessons .. " long-term lessons; single-system results stay in the linked report")
        end
      end
    end
  end

  counts.numbers = #numbers
  if numbers_out then
    local fh = assert(io.open(numbers_out, "w"))
    fh:write("# Every number in the plan, with its sentence\n\n")
    fh:write("Check each: does it say what it measures and what it is compared with?\n\n")
    for _, line in ipairs(numbers) do fh:write("- " .. line .. "\n") end
    fh:close()
    log(#numbers .. " sentences or cells with numbers listed in " .. numbers_out)
  end
  log(string.format("checked %d tables, %d cells; %d item ids defined", counts.tables, counts.cells,
    (function() local n = 0; for _ in pairs(defined_ids) do n = n + 1 end; return n end)()))
  if #problems > 0 then
    error("plan_check: " .. #problems .. " problem(s):\n  " .. table.concat(problems, "\n  "))
  end
  log("all rules passed")
  return nil
end
