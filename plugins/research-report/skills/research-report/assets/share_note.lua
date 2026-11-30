--[[ share_note.lua: make a Markdown note safe to share as an attachment (a Notion page with PDFs).

Four rules, from a reviewer's sharing tiers (30 Nov 2026): a shared document links only to the
web or to documents attached beside it; disk links live only in an internal section that sharing drops.
  1. The section whose heading is `drop-section` (metadata, default "Internal sources") is removed, with every
     block under it up to the next heading of the same or a higher level.
  2. A link to a document named in `attached` (metadata, a list of file names) becomes its text plus a label
     (metadata `attached-label`, default "(attached)"; e.g. "(in Research Notes)" when each note is its own page).
  3. Any other link that is not http(s), mailto or an in-page anchor is a disk link: the build stops and names it.
  4. So is a path written as plain text or code under a private root (metadata `private-roots`, default /home/,
     /mnt/ and ~/): a reader cannot open our machines. Repository paths and shared cluster paths (/projects/...) stay.
Every decision is written to stderr, kept links included. ]]

local SHARE_SCHEMES = { "^https?://", "^mailto:", "^#" }  -- fact: link targets that leave no reader at our disk

local DEFAULT_PRIVATE_ROOTS = { "/home/", "/mnt/", "~/" }  -- fact: where our own machines' files live

local function private_root(text, roots)
  for _, root in ipairs(roots) do
    if text:sub(1, #root) == root or text:find("[%s(`'\"]" .. root:gsub("%p", "%%%0")) then return root end
  end
  return nil
end

local function basename(path)
  return (path:gsub("[?#].*$", ""):match("([^/]+)$")) or path
end

local function is_shareable(target)
  for _, pattern in ipairs(SHARE_SCHEMES) do
    if target:match(pattern) then return true end
  end
  return false
end

local function log(msg) io.stderr:write("share_note: " .. msg .. "\n") end

function Pandoc(doc)
  local meta = doc.meta
  local drop = meta["drop-section"] and pandoc.utils.stringify(meta["drop-section"]) or "Internal sources"
  local label = meta["attached-label"] and pandoc.utils.stringify(meta["attached-label"]) or "(attached)"
  local attached = {}
  if meta.attached then
    local list = meta.attached
    if list.t ~= "MetaList" and type(list) ~= "table" then list = { list } end
    for _, item in ipairs(list) do attached[pandoc.utils.stringify(item)] = true end
  end

  -- Rule 1: drop the internal section.
  local kept, dropping, drop_level = {}, false, nil
  for _, block in ipairs(doc.blocks) do
    if block.t == "Header" then
      if dropping and block.level <= drop_level then dropping = false end
      if pandoc.utils.stringify(block.content) == drop then
        dropping, drop_level = true, block.level
        log("dropped section '" .. drop .. "'")
      end
    end
    if not dropping then table.insert(kept, block) end
  end
  doc.blocks = kept

  local roots = DEFAULT_PRIVATE_ROOTS
  if meta["private-roots"] then
    roots = {}
    for _, item in ipairs(meta["private-roots"]) do table.insert(roots, pandoc.utils.stringify(item)) end
  end

  -- Rules 2 to 4: attached links, refused disk links, refused private paths.
  local refused = {}
  local function check_text(text)
    if private_root(text, roots) then table.insert(refused, text) end
  end
  doc = doc:walk({
    Str = function(el) check_text(el.text) end,
    Code = function(el) check_text(el.text) end,
    CodeBlock = function(el) check_text(el.text) end,
    Link = function(link)
      local target = link.target
      if is_shareable(target) then
        log("kept link " .. target)
        return nil
      end
      if attached[basename(target)] then
        log("attached: " .. target)
        local out = link.content
        out:insert(pandoc.Str(" " .. label))
        return out
      end
      table.insert(refused, target)
      return nil
    end,
  })
  if #refused > 0 then
    error("share_note: " .. #refused .. " disk link(s) or private path(s) left: " .. table.concat(refused, ", ")
      .. ". Attach the document (attached=<file name>), link its web copy, or move it under '" .. drop .. "'.")
  end
  return doc
end
