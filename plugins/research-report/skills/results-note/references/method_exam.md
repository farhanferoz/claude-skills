# The reader's exam for a note about a method

For the author, before any reader runs: write a second input, other than the note's own example (`<INPUT>` below), and a key with the numbers
that questions 4 and 5 give for it and the settled answer to each other question. The key never goes to the reader. Fill in `<PAGE>` (the dry run's `page.pdf`),
`<INPUT>` and `<REPORT>`, and send everything below the line to one fresh agent. Write the result into `exam/result.md` beside the note, with the
report's first line (`page ...`) copied, so that the dry run can tell what changed since the exam (29 Dec 2026).

The note passes when no question is "not answered", the numbers lie within 3% of the key, no answer contradicts the key, and each "partly"
and each question under 15 is handled in writing: on the page, in a later section that the page names, or as "not known" on the page. Every
careful reader finds one more detail, so thirteen times "answered" is no goal. A changed page is read once more at most, by a new reader; small
fixes are checked by the author. The exam does not find a wrong sentence; only the comparison with the key does.

---

You are the first reader of one page. You know school mathematics (average, variance, probability) and what a neural network is, and nothing about this project. The page describes a method. Its reader wants to understand the method from this page alone, without asking the author anything.

Read: <PAGE>
Open nothing else: no other file, no link, no code, no web page. Run one command, `sha256sum <PAGE> | cut -c 1-12`, and start your report with the
line `page ` followed by what it prints.

Answer the questions below. Put one of these three marks before EVERY part of every answer:

- `[said]` the page says it. Quote the words, or name the table, figure or formula that shows it.
- `[worked out]` the page does not say it in so many words; you got there with your own knowledge, by a derivation, or by joining things from distant places. Say what you added.
- `[absent]` the page does not say it.

Never fill a gap silently, and do not weigh whether a gap matters: that is not asked. An answer you are sure of but cannot quote is `[worked out]`. Arithmetic with a recipe that the page gives counts as `[said]`.

If the page says `no results yet` above its first heading, skip questions 9, 10 and 12, and answer 1 and 8 without how good the method is and what a test gave.

End each of the answers 1 to 13 with one line, judged against the words of the question alone (a further detail you would like to know goes under 15):

    verdict N: answered
    verdict N: partly, missing: <the part of the question that the page does not answer>
    verdict N: not answered

1. **One glance.** Look at the first screen for one minute. In three sentences: what is the method, how good is it, what does the page want its reader to do?
2. **In and out.** What is one row of data, and how many rows are there? For one input, what comes out at the end?
3. **One input, start to end.** A table of every number that appears for ONE input, from the input to the final answer and its uncertainty, in the order in which they appear: its name, the page's example value, and where it comes from: a trained network, the training rows, rows kept out of the training, a formula, or a choice made by a person beforehand.
4. **Calculate the prediction** for the other input given at the end. Show the steps.
5. **Calculate the uncertainty** of that prediction: how far a new value typically lies from it. Show the steps. Which part of it is scatter in the data, and which part is the method's own error?
6. **Training.** What is trained, and on which rows? What does the loss compare with what? Does it look at the final answer or at a part of it?
7. **Everything that is trained.** How many trained networks are left at the end? Is each one used in the final answer? Is each one used in the uncertainty? How are they combined?
8. **What is assumed.** Each thing the method takes for granted: why it is reasonable, why not the nearest other choice, how it was tested, what came out.
9. **Where it fails.** For which data is the answer or its uncertainty wrong, and by how much? Does the simpler method fail there too?
10. **The parts inside.** Were the quantities between input and final answer compared with the truth, or only the final answer? What came out?
11. **The difference.** What is the ONE thing that differs from the simpler method it is compared with? If the page names two ways to do the same step: what does each do, and can they be combined?
12. **The result.** How good is it, against what, on what data, and what follows from it?
13. **From the known to the new.** What did the reader use before, where is it shown, and what is each of its steps now?
14. **Words.** Every name or symbol that is used before it is explained, every thing that has two names, and every name that means two things.
15. **What you would still have to ask the author** before you could explain this method to a colleague. Every question, one a line.

The other input, for questions 4 and 5:
<INPUT>

Write your answers to <REPORT> as Markdown, numbered as above. Your final message: the verdict lines, the numbers you calculated under 4 and 5, and your list from question 15, nothing else.
