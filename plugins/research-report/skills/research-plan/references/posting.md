# Posting a plan to a shared Notion workspace

Posting is sharing in the reviewer's name: nothing goes up without their go on the exact content, and the
collaborator who owns the workspace is never gated. The steps assume the Notion connector (an MCP server) is
connected; tool names differ between versions, so the steps name what to do, not which tool.

## The agreed practice (record yours in the plan's config folder)

Agree these with the workspace owner once, and write the answers beside the plan config; they change how every
later step runs.

- **Format.** A free workspace with two or more members was understood to cap at 1,000 blocks, and every
  paragraph, list item and table row is a block. The practice agreed on 30 November 2026: post plans and notes as
  a PDF with a short description (about ten lines), not as full pages. Changed 6 December 2026 (owner: the workspace
  is on a business account and the collaborator posts full notes there): a RESULTS note goes up as the full page
  (summary, the note's text with its figures uploaded, its tables) with the same note as a PDF at the end. A
  project's own converter does the text (autocast: `python -m autocast.figures.notion_page`, figures named in an
  uploads map; a research-report note with `--pandoc-note --bib <bib>`, which keeps the PDF's table, figure and
  equation numbers and its citations, and `--append <runbook.md>` for a companion section; never a scratch
  pre-filter beside it); each figure and the PDF go through the connector's file upload.
- **One home per item.** Results and anything the wider team reads stay where the team reads them (for example
  the repository's issues); the workspace only links to them. Nothing is copied into both.
- **Every plan or note is linked to its project** through the project relation field of its database.
- **Tasks** go in only where the task database has a project field and each project's board is filtered by it.
- **A task list is big tasks with their subtasks under them** (27 December 2026; the owner on a list split into "open" and "done": "a jumbled mess, very difficult to penetrate. What
  we want is big items, then subtasks under it").
  1. A big task is one kind of work, named by its aim ("Test it on real data"). Everything that belongs to it stands under it, done and open together. Never group by state, by date or
     by person: that spreads one topic over several places.
  2. The reader sees the big tasks alone first, on one screen: name, subtasks done ("6 of 7"), what is open in a few words. Phases, if there are any, are the only level above them.
  3. A subtask is one piece of work that could be handed to somebody. It has its state with the day, and the link to its note. An open one says what ends it. A big task has at least two
     subtasks, else it is a subtask of another, and about seven at most, else it is two.
  4. A task that waits names what it waits for. A question that a finished subtask left open is a subtask of its own, under the big task where the work will be done.
  5. In a database a subtask hangs on its big task by the parent relation. Give the list a table view of the big tasks alone (parent empty, sorted by name, with the state and the
     column of subtasks). Number with two digits ("02. ...", "02.1 ..."), because names are sorted as text and "10" would come before "2". A collaborator's task keeps its own name.
  6. Before the reviewer sees a list: count the subtasks against the numbers in the overview, compare it with the old list so that nothing is lost, and open the note of every "done" item to
     check that it holds the result and the day. On the first list done this way (35 subtasks of phase 1) that found four wrong days, one wrong note, and one finished task that still had
     an unexplained result.
- **The state of a task whose answer opens further work** (26 December 2026). A task asks one question. What is left decides its state:

  | What is left | State | On the task |
  |---|---|---|
  | something the claim needs: it is not safe without it | In progress | the needed work as a subtask under it |
  | optional ideas alone | Done | the tag "Further ideas"; the ideas stand in its note |
  | nothing | Done | no tag |

  An idea that somebody picks up is a new task, linked both ways; the finished one is not reopened. The last section of the note lists the further work, each entry marked
  needed or optional, in three lines: the idea, why it could help, the test that settles it. A task that a collaborator wrote or took keeps its words, its name and its state:
  what it raises is a new task beside it.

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

## Correcting pages that are posted

Corrected in place by the short way in the results-note skill, "Correcting notes that are posted": the changed passages alone, one reader for new text, fetched back and compared.
A page that a newer one replaces gets one line at its top with the link.

## When something lands wrong

Say so at once, plainly. Remove only what you posted, and only with the reviewer's agreement; the workspace's
trash keeps it restorable. Record the cause in the plan rules (rule 26 came from such a case).

## Asking the workspace owner

The reviewer sends the messages. Draft them as the ask only: what is wrong, the change you
propose, what happens once it is done.
