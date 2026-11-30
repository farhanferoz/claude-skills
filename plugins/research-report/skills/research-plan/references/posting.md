# Posting a plan to a shared Notion workspace

Posting is sharing in the reviewer's name: nothing goes up without their go on the exact content, and the
collaborator who owns the workspace is never gated. The steps assume the Notion connector (an MCP server) is
connected; tool names differ between versions, so the steps name what to do, not which tool.

## The agreed practice (record yours in the plan's config folder)

Agree these with the workspace owner once, and write the answers beside the plan config; they change how every
later step runs.

- **Format.** A free workspace with two or more members was understood to cap at 1,000 blocks, and every
  paragraph, list item and table row is a block. The practice agreed on 30 November 2026: post plans and notes as
  a PDF with a short description (about ten lines), not as full pages. A paid plan may lift the cap; post the same
  way until the owner says otherwise.
- **One home per item.** Results and anything the wider team reads stay where the team reads them (for example
  the repository's issues); the workspace only links to them. Nothing is copied into both.
- **Every plan or note is linked to its project** through the project relation field of its database.
- **Tasks** go in only where the task database has a project field and each project's board is filtered by it.

## Before posting: read the workspace as it is now

The owner of the workspace changes it. Every time, before saying where anything will land:

1. Fetch each database you will write to and read its schema: the title field, the project relation, required
   fields, the option names (status, priority).
2. For every board or table shown on a project page, fetch the view and note its data source. If the same data
   source appears on several project pages with no filter, it is one shared list: anything posted there shows on
   every project. Never describe it as the project's own database.
3. Look at what the owner added since the last post (recent pages, new databases, new conventions in their own
   pages) and follow it, or ask.
4. Show the reviewer the draft of what goes where (the page text, the files attached, the rows), with headings that
   name the content. Wait for their go.

## Posting

1. Build every PDF with `scripts/build_plan.sh` (plans) or the same sharing filter (notes): the build refuses a
   private link or path.
2. Upload each PDF through the connector's file upload (create the upload, then send the file in one multipart
   request with the headers it returns), and place it with a PDF block that references the upload.
3. Create the page in its database with its name and the project relation; the body is the short description,
   then the PDF. Link related pages with page mentions, not pasted URLs.
4. Fetch the page back and check the text, the attachments and the relation.
5. Write the page links into the plan's source file and the session notes, and tell the reviewer exactly where to
   click (the page, the project tab that lists it).

## When something lands wrong

Say so at once, plainly. Remove only what you posted, and only with the reviewer's agreement; the workspace's
trash keeps it restorable. Record the cause in the plan rules (rule 26 came from such a case).

## Asking the workspace owner

The reviewer sends the messages. Draft them in two or three sentences, the ask only: what is wrong, the change you
propose, what happens once it is done.
