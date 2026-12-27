# Which repeats stay (brief for one reader)

A measurement showed that the tests in your part reach no branch of the code that another, kept test does not reach already (REPEAT), or only a few (NEAR-REPEAT). Most of them go. Yours is the one judgement a program cannot make: which of them check an ANSWER that no kept test would miss.

**Keep** a test only if all three hold:

1. it compares a computed value with one known independently (a closed form, a second way of calculating, a case worked out by hand, two routes that must agree), or it guards against losing data or a security hole;
2. if it broke, results would be wrong, data lost or access opened, and nothing would stop or complain;
3. no test in the file's STAYS list, and no other test you keep, would catch the same fault. One representative of a family is enough: keep the strongest.

**Delete** everything else: a refusal or its message, a shape, a default, a setting passed on, a log line, a file that exists, a constant restated, a behaviour that crashes when it breaks, a second or third variant.

**Fold** (NEAR-REPEAT only): if its one or two branches matter and one or two lines added to a test of the STAYS list would cover them, name that test. If they do not matter, delete.

The measurement does not see lines run in a child process: for a test that starts a program, read what that program does before calling the test a repeat.

About {keep_share} of the REPEATs are expected to be worth keeping. Going far above that means the rule is being read too kindly; a file where none is worth keeping is normal.

**Write** `decisions/<your part's name>.csv` beside the parts folder, one row for every test of your part and no other, with the header `test,decision,reason`; `decision` is `keep`, `delete` or `fold:<test that takes its lines>`.
