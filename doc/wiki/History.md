### Dev Branch

2026 12 14
- [[Meclib Workbench]]: `ordergreat`/`orderless` in the question variables work as in STACK - run before all other question variables, and each evaluation starts with `unorder()`; before, the second evaluation of such a question failed with "ordergreat: reordering is not allowed." and the order was lost (TM3 13 T03 Matrixform)
- [[Meclib Workbench]]: the input dialog's "vector / matrix of expressions" uses `[txt, isOK]: fb_floats_matrix(S_X, X, 0)` (decimal numbers allowed); review rule `matrix.fb-floats` converts `txt: fb_vars_matrix(S, T, [])` to it, `matrix.feedback` converts old per-component feedback to it (`fb_vars_matrix()` stays where a list of variables is checked)
- [[fb_floats_matrix()]]: new, element-wise [[fb_floats()]] for vector and matrix answers, `[txt, isOK]` like [[fb_unit_matrix()]] (TM1 13 04a). [[fb_floats()]]: no more "Sorry, I have no more specific hints" (no text instead); a variable where the model answer is 0 is reported as unexpected; an answer 0 gets no unit message

2026 12 10
- [[fb_unit_matrix()]], [[fb_vars_matrix()]]: work in a PRT with simplification off (as recommended with fb_unit) - the loop over the elements counted 1, 1+1, ... and stopped with "apply: subscript must be an integer; found: 1+1" (TM1 13 02 Ballon)
- [[Meclib Workbench]], question tests: in test mode the cells of a matrix input take CAS expressions with question variables (`FC3[1,1]`, ...), stored as `matrix([FC3[1,1]],...)` - the test holds for every variant; before, the cells were read as a student's answer (question variables forbidden) and the test kept the numbers of one variant (TM1 13 02 Ballon)

2026 12 07
- [[Meclib Workbench]], answers to a units input are validated as STACK does (number * units; a sum of quantities such as `12*kg+300*g` or `m_A*kg+3`, units alone, a missing or an extra unit: invalid with STACK's note, the PRT does not run) - in the preview, the test mode and question test runs; before, such an answer reached the PRT and `fb_unit` reported "dimensionless" (TM1 12 04)
- [[Meclib Workbench]], engine API: grading answers where no PRT runs (all inputs invalid) no longer ends the request without answer; "Tests on deployed" with the API also works for questions with `<span class="multilang" lang="de">` (its language was still seen after the [[lang]] markers were removed)
- [[Meclib Workbench]], review rules `units.double` (stackunits(X, U) in a test input, model answer or TAns where X has a unit already - the unit twice; the fix writes X) and `text.unit-twice` (hint: {@X@} followed by a unit in TeX where X has a unit) - TM1 12 03 Lagerzapfen, test 1 with stackunits(M0, N*m)
- [[Meclib Workbench]], Markdown texts: `\,` inside an HTML block (`<p>...</p>`) showed as line break and comma since 12 03 (TM1 12 03): the backslash kept for Moodle's Markdown is now a placeholder restored after marked, the same inside and outside HTML blocks
- [[Meclib Workbench]], question tests: a differing answer note is shown with its node - the node's description, else its test (SAns, answer test, TAns), e.g. `FB: last note prt1-2-F, expected prt1-2-T (node 2: S_FB AlgEquiv ...)`; notes such as prt1-2-F stay from a PRT's earlier name and say little

2026 12 03
- [[Meclib Workbench]], Markdown texts: a backslash before a character that Moodle's Markdown (MarkdownExtra) does not escape stays, as in Moodle - `\\\(A_1={@A1@}\,\mathrm{mm}\\\)` showed a comma instead of the small space (TM3 11 T03): the workbench's Markdown (marked) drops the backslash before any punctuation
- [[Meclib Workbench]], Questions: view **Moodle** (instead of the editor, like Tests) for question files in a qbank_gitsync repository - course and bank with links into Moodle (bank, versions of the open question), the state of every question of the repository (in Moodle, changed, committed but not imported, new, deleted; also as marks ● ↑ + ✕ in the file tree), **Commit** of all changes with a suggested message, **Import to Moodle** and **Export from Moodle** (gitsync's scripts for the whole repository, output shown, its "Abort? y/n" answered with Continue/Abort; refused with uncommitted changes). `gitsync_wb.py`, routes `/api/git/...`; gitsync's `config.php` (token) is never read
- [[Meclib Workbench]], STACK API: several STACK versions can be built side by side (`settings-<number>.json`); the API follows the STACK version chosen in the header - before a run the workbench switches the containers to that version's images (seconds, no build), and a version not built yet is reported with the `build` command to use; `python stackapi.py up --stack <number>`

2026 11 27
- [[fb_unit]], [[fb_floats]], [[fb_vars]], fb_coeffs, fb_dimension: answers in STACK's display form (`displaydp`, as from `dispsf(x,4)` or `dispdp()` in a question test) are taken by their value (new helper `fb_nodisp()`); before, `fb_unit` reported "not a real number", or with units declared the feedback failed with "Unknown format directive ~,2.0f" (TM1 11 04)
- [[Meclib Workbench]], review: new rule `tests.empty` - a question test without inputs: with no expected results it tests nothing (recommended), with expected results it checks the empty answer (hint; no finding when an input is bound to a graphic, whose initial state gives feedback). The fix replaces it by a test "TAns" with the model answers, which the page then runs to take its result as expected (as after `tests.none`); a further empty test, or one next to a test with the model answers, is deleted
- [[Meclib Workbench]], Tests column: a click on a cell of the matrix makes that test the active one (✎ edit, ✕ delete in the bar) with every engine - before, only a run in the preview did
- [[Meclib Workbench]], review: new rule `text.math-space` - a letter or digit directly before or after a math region (`\( \)`, `\[ \]`, also with the Markdown backslashes, and `{@...@}` outside math), e.g. `Kraft\(F\)wirkt`; punctuation, hyphen, brackets, HTML tags and everything inside math are fine; the fix inserts the space
- [[Meclib Workbench]], Tests column: the result of a test run (Maxima or API: passed/failed, the failed tests with their reasons) goes to the test messages, no longer to the status line at the top
- [[Meclib Workbench]], Tests column: during a test run the question notes of the variant table no longer flicker between raw TeX and MathJax - a redraw keeps the notes typeset before

2026 11 23
- [[Meclib Workbench]], code editors: the completion list shows an exact match first (e.g. `fb_unit` next to `fb_unit_matrix`, `fb_unitOK`), so a known name is confirmed; picking a name in front of an existing `(` adds no second bracket
- [[Meclib Workbench]], review: new rule `text.html-attributes` - an HTML tag in castext whose quoted attribute value is directly followed by the next attribute (`width="330 "class=...`, TM3 09 03): browsers repair it, but Markdown may show the tag as text (the workbench preview did); the fix inserts the space

2026 11 18
- [[Meclib Workbench]], test details: **Accept** in the head line of a failed run takes its result as the expected result of the test (score, penalty and full route per PRT; inputs and description unchanged); after a failed run with the API it first offers a run with Maxima in the preview, whose result the next Accept takes
- [[Meclib Workbench]], preview: the switch **Maxima | API** moved to the preview bar, below **Check**, and holds for Check and the question tests (the Tests column keeps only "preview") - with API the answers as typed are graded by STACK itself (STACK API in Docker, routes `grade` and `validate`, POST `/api/q/stackcheck`) on the variant in the preview; the preview shows STACK's validation, PRT feedback (with STACK's standard feedback), specific feedback, plots and the `[[jsxgraph]]` frames of the feedback, with score, mark, penalty and answer notes per PRT (no route through the PRTs). Test mode checks in the workbench as before
- [[Meclib Workbench]]: Check hung with Maxima 5.48.1 (Windows) for a question that sets `simp` in its question variables (TM3 09 02): before a run the workbench removed the names of the previous run with `kill()`, including `simp`, and Maxima 5.48.1 does not survive `kill(simp)` ("The variable $SIMP is unbound", the run never ended; 5.46 only warns). Now `meclib_kill()` (`tools/workbench/meclib_kill.lisp`) leaves Maxima's option variables alone
- [[Meclib Workbench]]: a syntax error in a model answer or a question test input no longer stops the whole evaluation - the expressions go to Maxima as strings (`eval_string()` inside `errcatch()`), so the question text shows and such a test input is invalid (NULL), as in Moodle; before, Maxima's batch stopped at the parse error and the preview stayed empty without a message (TM3 09 02, test 4 `c/2(2*sin(phi_2)*l-b)^2`)
- [[Meclib Workbench]]: a question whose Maxima session fails (timeout, process ended) gets a new session on the next run - before, the dead session was kept and every run failed with "Maxima process is not running" until the workbench was restarted; on Windows a Maxima that does not quit is stopped with its whole process tree (`taskkill /T`), not only `maxima.bat`
- [[Meclib Workbench]], Tests column: the survey of variants has a start seed (default 1), and a further survey adds to the table - e.g. seeds 21 to 30 after 1 to 20
- [[Meclib Workbench]], validation of answers: names are checked as STACK checks them for students - the forbidden words of the input are now rejected ("Forbidden variable or constant: F.", TM1 10 01), forbidden function calls too ("Forbidden function: solve."), and names of more than two characters that STACK does not know and that are no allowed words (e.g. `Fhat`, `phi_dot`; before, only names of question variables were rejected); allowed words beat forbidden words; names with underscores part by part, as in STACK. New review hint `inputs.word-lists`: placeholders such as `[[BASIC-ALGEBRA]]` in the word lists are not resolved by the workbench

2026 11 17
- [[Meclib Workbench]], Tests column: button **Missing** runs only the tests without a pass of the chosen engine on the deployed variants (not run, failed, or stored for an older version of the question); Shift+click on a test number or on ▶ of a row does the same for that column or row
- [[Meclib Workbench]], Tests column, engine API: STACK's API stops the question tests at any warning of the question (Moodle's bulk test only reports them), and meclib questions always have one - the empty `[[lang]]` blocks in the question text (needed, or the feedback is in English) against feedback texts without them. The workbench then runs the tests again without the `[[lang]]` markers (contents kept; grading does not depend on feedback texts); a warning that remains is reported as error, in plain text
- [[Meclib Workbench]], Tests column: the test status stays across question changes and restarts - the results of the runs on the deployed variants (Maxima and STACK API) are kept in `.cache/test_status.json` with the fingerprint of the approval and loaded when the question opens; they lapse by the same rule as an approval ("approval lapses when the question changes"), and a stored pass counts for the approval
- [[Meclib Workbench]], review: new rule `inputs.allowwords` (required) - a name in a model answer (through the question variables) or among the forces and moments of a graphic's names input that students may not type: STACK accepts in answers only names of at most two characters, names ending in a digit, names it knows (Delta, omega, ...) and the input's allowed words, names with underscores part by part (so `Delta_p` is fine, `Fhat`, `phi_dot`, `Ahat_x` are not). The fix adds the names to the allowed words of the input. Found in Moodle with TM3 08 07 ("Forbidden variable or constant: Fhat")
- [[Meclib Workbench]], Tests column: order of the sections - matrix, test messages, inputs and PRTs, coverage, test details (at the end)
- [[Meclib Workbench]], Tests column: with "preview" on, a column (test number) and "Tests on deployed" also run through the preview, variant by variant and test by test (before, they ran fast without it and only one test came to the preview at the end); each variant's tests are taken as evaluated for that variant
- [[Meclib Workbench]], Tests column: a row run with the preview colours its cells one by one (waiting, running, done); errors of the STACK API show under Messages, the progress box names the phase (starting the containers, STACK compiling)

2026 11 16
- [[Meclib Workbench]], Tests column: switch **Maxima | API** in the editor bar - every test run of the matrix (cell, row, column) and "Tests on deployed" goes to the workbench's fast check or to STACK itself. With the API the workbench now uses STACK's own question tests (route `test`, one call per variant with only that variant deployed and only the chosen tests): STACK evaluates the test inputs with that variant's question variables, as in Moodle - before, "STACK ▶" sent the values of the variant in the preview and ran on that variant only. Results in STACK itself count for the approval like those in Maxima (a failure in either makes it invalid). "STACK ▶" is gone
- [[Meclib Workbench]], Tests column: switch **preview** (Maxima): on, a cell or row runs in the preview (route in the test details); off, it runs fast without touching the preview. Engine and preview are kept
- [[Meclib Workbench]], Tests column: **Stop** ends a test run before its next test (Maxima) or variant (API); the results so far stay (POST `/api/q/cancel`, `run_tests(stop=...)`); one run at a time
- [[Meclib Workbench]], Tests column: new last column of the matrix - ▶ per row runs all tests on that variant, "+" in its head adds a test (red, with the coverage callout, as before in the editor bar); "▶" (preview variant) left the editor bar
- [[Meclib Workbench]], Tests column: "Survey" moved next to the number of seeds, red for a randomised question without deployed variants; the section links of the editor bar are light-blue buttons like those of the editor and the preview, the section in sight darker
- labels of all objects (`toTEX()`): names of Greek letters as whole words are shown as Greek letters, as in STACK - `alpha` → α, `Delta_p` → Δ<sub>p</sub>, `x_alpha` → x<sub>α</sub>, capitals only where TeX has them (`Gamma`, `Delta`, `Theta`, `Lambda`, `Xi`, `Pi`, `Sigma`, `Upsilon`, `Phi`, `Psi`, `Omega`); `phi` and `epsilon` in the variant form (\varphi, \varepsilon) like STACK; digits after a Greek name become a subscript (`alpha1` → α<sub>1</sub>); `alphax`, `Alpha` stay as they are. No gap after `Delta` and `delta`: `Delta*p`, `Delta p` → Δp (other factors keep the small space, `x_ddot*m` → ẍ m). Accents as suffix of a single letter or a Greek name, with or without underscore: `Fhat`, `F_hat` → F̂, `xdot` → ẋ, `x_ddot` → ẍ, `vbar` → v̄, `phi_ddot` → φ̈, `Fhat_A` → F̂<sub>A</sub> (for impulses and for inertial forces and moments in free-body diagrams). So a name valid in STACK (`names` input) gives the Greek label; before, a TeX name such as `\Delta p` was needed for the label, which made `names` invalid in Moodle (backslash). Test: `node tests/js/test_toTEX.js`
- [["forceGen"]], [["momentGen"]]: names typed by the students keep Greek letter names and accents - `xddot m` stays `xddot m` (label ẍ m, in `names` `xddot*m`, e.g. an inertial force), `phi_ddot` → `phiddot`, `omegaS` → `omega_S`, `F_hat_A`, `FhatA` → `Fhat_A`, `Ahatx` → `Ahat_x`; before, every name was cut to one letter with a subscript (`phi` → `p_hi`). Other names as before (`F1` → `F_1`). The name field grows with the name (at least 3 characters). Test: `node tests/js/test_cleanupName.js`
- [[Meclib Workbench]], Questions page: the tooltip of the meclib.js selector shows version and source of the loaded meclib.js (branch and file time for the local working copy)

2026 11 15
- [[Meclib Workbench]], Tests column: question tests and the survey of variants load the `stack_include` files again - the check for functions STACK forbids looked at the `load()` that replaces `stack_include` (itself forbidden) and dropped the include, while the session counted it as loaded; a test run as the first job after the start of the workbench therefore ran without the meclib functions (`fb_floats` unevaluated, every test failed), later runs reused the session of a Check (TM3 08 06); test in `tools/workbench/tests/test_stack_question.py`
- [[Meclib Workbench]], Tests column: "Tests on deployed" and a test number in the head of the matrix colour each cell as soon as its test is done, not only at the end; the cells still to run have a dashed border, the one running pulses (the progress reply of the server carries the results so far)
- [[fb_floats()]], [[fb_dimension]]: the unit check knows derivatives - `diff(omega, t)` (with `depends(omega, t)`) has the unit of `omega` over that of `t`, e.g. 1/s² for `omega = "1/s"`, `t = "s"`; before, a derivative counted as a function with an argument with a unit, which switched the check off for a model answer with a derivative (TM3 08 04); tests in `Maxima/tests/test_fb_floats.mac`

2026 11 13
- [[Meclib Workbench]], Tests column: approval moved into the head of the matrix - a row "approve" has a ✓ under every test number; the Approve button in the test details is gone. The ✓ is active only when the test has passed in this session on all deployed variants (without deployed variants: on the variant in the preview), otherwise grey with the reason as tooltip. Approving only records the approval (date and fingerprint in the question description) and no longer changes the expected result. A failed run makes the approval invalid: red bar at the test number, badge "not valid: the test failed on variant …", and the test counts as not approved
- [[Meclib Workbench]], Tests column: "Approve" runs no Maxima any more (before: evaluation of the whole question, the last Check again and the test again) - the reply of the server has the tests and approvals, the page redraws test details, matrix and coverage from it
- [[Meclib Workbench]]: the TAns test of the fix `tests.none` waits (up to 10 s) until the graphic has filled its inputs (`names`, `objects`) - with a slow start of the graphic (Windows, meclib.js still loading) `names` was saved as `[]` and the spline PRTs failed with "invalid index" (TM1 09 T03); new review rule `tests.graphic-input-empty` for such tests
- [[Meclib Workbench]], Split file: a question that already has its file (split before, maybe edited since) is never written again - before, a second split wrote "name (2).xml" next to it; the split lists such files and writes only the new questions, if any; the `.orig` file stays as the sign that the category is split
- [[Meclib Workbench]], review: `prt.fb-floats` recognises existing `fb_floats` calls with other names (e.g. `[text, ok]` and `{@text@}`) and adds no second call for their pair, nor for a pair whose `fb_vars` it converts in another node of the PRT (its feedback would show twice); no stray `;` after feedback variables that hold only a comment (TM1 05 01)
- [[fb_floats()]]: tolerance 0 names every deviating number, with the blurred messages of [[fb_unit]] ("too small by at least 0.04%"), not the exact deviation of `fb_unit(..., 0)`; for nodes that grade exactly. Rule: the feedback names only the deviations that lower the grade, so the tolerance of `fb_floats` is that of the grading
- [[Meclib Workbench]], review: `prt.fb-floats` writes the tolerance of the grading (0 for AlgEquiv, the option of NumRelative); new finding `prt.fb-floats-tol` for existing calls whose tolerance differs from the grading (fix: the grading's tolerance; a hint if no node grades the same SAns/TAns)
- [[Meclib Workbench]], review: `prt.fb-floats` makes one `fb_floats()` call per SAns/TAns pair in a PRT and drops `fb_vars()` in true branches (their feedback is empty) - before, `fb_vars` in both branches gave two identical calls (TM1 09 05, 05a, 06, 06b, repaired)
- [[Meclib Workbench]], Questions page: the folder tree shows file names without `.xml` (it lists only XML files)
- [[Meclib Workbench]], Questions page: the files in the folder tree are coloured by their review state - red required findings, orange recommended findings or tests to do (PRT branches without a test, tests not approved; from the saved tests, without Maxima), green nothing to do (a dot: hints only); reviewed in the background and cached; "Check" at a folder checks its files again
- [[Meclib Workbench]], review: `prt.castext-in-maxima` leaves `{@..@}` inside strings alone (`castext("...{@x@}...")` in feedback variables)
- [[Meclib Workbench]], review: new rules from the rule collection of Cairn for Stack - `text.html-comment` (castext inside `<!-- -->` is still evaluated; the fix makes it `[[comment]]`), `prt.unreachable` (PRT node never reached), `graphic.input-in-jsxgraph`, `graphic.castext-in-jsxgraph` (`{@..@}` in a `[[jsxgraph]]` block; the fix writes `{#..#}`), `prt.castext-in-maxima` (`{@..@}` in SAns, TAns, scores ...; the fix removes the braces), `qv.unused` (question variable read nowhere; the fix deletes it, not for one that calls rand())
- [[Meclib Workbench]]: rename and the new rules also reach texts that have images attached (`<file>` after the text)
- new wiki page [[Acknowledgements]]: the software the workbench uses and the projects whose ideas it takes up

2026 11 12
- [[Meclib Workbench]], Questions page: another question opens in the editor, also when the Tests column was shown
- [[Meclib Workbench]]: an include is loaded again when its content changed (checksum), not when its file time changed - a file fetched again from GitHub every minute no longer causes a reload; the messages say whether the includes were reused or loaded and why (first time in the session, file changed, a name of the include assigned by the question)
- [[fb_floats]], [[fb_dimension]]: no unit check if the model answer is zero - it was taken as dimensionless, so e.g. `F*a` for the model answer `0` got "Your result has the unit kg·m²/s² instead of 1" (TM1 09 01c, `Qmax = 0`); tests in `Maxima/tests/test_fb_floats.mac`
- [[Meclib Workbench]]: after adding, replacing or deleting a question test the editor shows the new question variables - a long test input goes into a variable qt<n>_<input>, which the next save of the old editor content removed again (TM1 09 06: test 1 lost qt1_objects, its graphic stayed empty); new review rule `tests.missing-var` (a test input naming a qt<n>_ variable that is not there)
- [[Meclib Workbench]], Tests column: a test number in the head of the matrix makes that test the active one - after the run on all deployed variants it is run once more on the variant in the preview, with its details and the Approve button
- [[Meclib Workbench]], test mode: inputs bound to a graphic (input-ref-...) are answers, not CAS expressions - the graphic writes its state in the students' syntax (`[0;0;...]`, decimal comma), which as an expression broke the whole Check (no PRT results, "mark NaN", TM1 09 05); a test expression with `;` or `$` or unclosed brackets is now rejected instead of breaking the run; a new test records the full route as expected answer note
- [[Meclib Workbench]]: scores and penalties are shown with 2 decimals (more only where 2 would round the value, e.g. 0.3333), in the PRT results, test details, routes, tooltips and test messages; the file keeps Moodle's 7 decimals
- [[Meclib Workbench]], preview of Markdown texts: an underscore next to a backslash escape (`\\(\|Q\|_\max\\)`) no longer starts emphasis, as in Moodle's Markdown (Michelf MarkdownExtra); before, two such underscores in a paragraph made `<em>` and broke the formulas (TM1 09 05)
- [[Meclib Workbench]], Questions page: **Rename** in the editor bar renames a question or feedback variable, an input or a PRT everywhere in the question (Maxima code outside strings and comments, Maxima parts of the texts, placeholders, input-ref, question tests); the fix of `qv.unit-name` uses it (`g` → `g0`)
- [[Meclib Workbench]], Tests column: new box "Inputs and PRTs" - which PRT reads which input, in the order of the question text, an input without PRT or a PRT without input in red
- [[Meclib Workbench]], review: new rules `inputs.no-prt` (input read by no PRT, hint, the fix deletes it), `prt.no-input` (PRT that reads no input), `tests.none` (question without tests: the fix adds test "TAns" with the model answers; the page opens it in test mode with the model answers - an input bound to a graphic as the graphic writes it for the model answer, not its own model answer such as [] -, checks it on the variant in the preview and saves the actual result as the expected one - the model solution's behaviour, whichever branches it takes; the test is approved by hand). Ideas from the STACK editor of T. Bock (github.com/KerasBoth/moodle-stack-wysiwyg-edtior)

2026 11 11
- [[Meclib Workbench]], Tests column: the question notes of the deployed variants are loaded by themselves when the column shows a question (and after a change of the deployed seeds); "Survey" is for seeds 1..N
- [[Meclib Workbench]], Questions page: the "Tests" button switches between editor and Tests column; in the Tests column it reads "Editor" (never red), the separate "← Editor" button is gone
- [[Meclib Workbench]], Tests column: "Tests on deployed" and a test number in the head of the matrix run in one request: per variant the question variables once, then each test as a short run (inputs and PRTs), without rendering the preview, with a timing table in the test messages (per variant and test: wall time and time computing in Maxima, the slowest parts as tooltip); before, every cell evaluated the whole question twice (Update and Check, with all castext and plots)
- [[Meclib Workbench]]: `stack_include` files are loaded once per Maxima session, again only when the file changed or the question variables assign a name the file defines
- [[Meclib Workbench]], Tests column: test details and coverage list the PRTs (and the inputs) in the order of the question text, as the editor does, not in the order of the XML
- [[Meclib Workbench]], Tests column: the test details fold (as a whole and per PRT, the state is kept across runs); in the route the compared values SAns and TAns have a background, and true/false show as `true`/`false` instead of STACK's bold capitals
- [[Meclib Workbench]], Tests column: in test mode "TAns" fills in the model answer as written (e.g. `Qmax`), not its value, so the test holds for every variant; the coverage callout of "+" no longer stays open after a click on "+"
- [[Meclib Workbench]], review: `maxima.semicolon` no longer inserts a `;` before a line starting with `else (`, `then (` etc. or after a line ending with an operator or `then`/`else`/`do`/... (TM1 09 03: `if ... then a` / `else (if ...)` got a `;` before `else`, a syntax error)
- [[Meclib Workbench]]: `plot()` in castext works (TM1 09 01c, plot in the general feedback): the image was written to Maxima's user folder and linked as `file:///...`, which the browser does not load. Now the plots go to `.cache/plots/` of the workbench and are served under `/plots/`; gnuplot of the Maxima installation is used. On Windows `maxima_tempdir` has backslashes: STACK deletes the gnuplot script with `del`, which took the forward slashes for switches, and its German message stopped Maxima with a UTF-8 decoding error
- [[Meclib Workbench]], review: `state.locked` no longer reports `spline` objects: for a spline "locked" is one of its own states (active, inactive, locked, pure), it has no "SHOW" (TM1 09 05)
- [[Meclib Workbench]], Questions page: new **Tests column** ("Tests" in the editor bar, instead of the editor). Variants: a survey evaluates question variables and question note of the seeds 1..N (N set on the page, default 10), marks errors and repeated notes; a tick deploys a variant (`<deployedseed>`, written to the file at once, undo as other edits); a click shows the variant in the preview; "Tests on deployed" runs every question test on every deployed variant. A matrix of buttons, variants × tests, runs a test on a variant in the preview (green passed, red failed, grey not run); a test number in the head runs it on every deployed variant. The test buttons moved from the preview bar into the editor bar of this view (which hides the editor's own buttons). "Tests" is red when something is to do (no tests, failing tests, randomised without deployed variants, deployed variants with the same note or an error); "+" is red without tests. Following STACK's guidelines for question authoring (`agents/stack_essentials.md` in moodle-qtype_stack)
- [[Meclib Workbench]], Tests column: coverage of the PRT branches - every node true/false with its answer note against the tests (● expected route, ○ only from the route of a run, for tests that name only the last note), branches without a test in red; "+" and "Tests" are red then, and "+" shows the matrix as a callout. The seeds are no longer listed above the table
- [[Meclib Workbench]], Check: below each PRT graph the route node by node - answer test with SAns, TAns and options, the compared values typeset, result, score after the branch, answer note and the answer test's own note
- [[Meclib Workbench]], Tests column: test details (inputs, expected and actual results per PRT, the route) and approval: "Approve" makes the run the expected result with the full route and records the approval with a fingerprint in the question description; a change of question variables, options, inputs or PRTs (not of feedback texts) or of the test makes it out of date (can be switched off). "Tests" is red while a test is not approved
- [[Meclib Workbench]], review: new rules `variants.none` (randomised question without deployed variants, required), `variants.note` (randomised question with an empty question note, required), `variants.rand-name` (a question variable named rand..., which makes STACK treat the question as randomised)
- [[Meclib Workbench]], Questions page: while Maxima evaluates (Update, Check), a box shows after 2 s the elapsed time and what the server is doing (starting Maxima, loading an include from GitHub, evaluating), after 60 s with a note on the time limit. The first run in a new Maxima session may take 180 s instead of 60 s (on Windows the first Check of the `fb_unit()` test suite took over a minute and was stopped without a visible message)
- [[Meclib Workbench]], messages: errors first, then warnings, then the rest, also for a failed Check; the output printed by the question variables (e.g. `debug:true`) and the slow lines under the Maxima times are collapsed groups; a failed Update or Check is also named in the status line
- [[Meclib Workbench]]: tests of `maxima_session.py` without Maxima (`tools/workbench/tests/test_maxima_session.py`)

2026 11 06
- [[Meclib Workbench]], review: `include.unused` no longer reports a file that another proposed fix needs - `fb_value.mac` when `inputs.syntaxhint` puts in `{@meclib_h_alg@}` etc., the file of a local copy of a meclib function that `functions.legacy` deletes (TM1 08 11b, 11c; 13 questions of TM1). Applying the fixes does the include fixes last, so an include is no longer removed and added again at the end
- [[Meclib Workbench]], review: new rule `maxima.multsgn` (required) - `make_multsgn()` with an option STACK does not know; STACK refuses such a question ("make_multsgn received un-supported option"). `"blank"` was an option until STACK 2025033100, the fix replaces it by `"onum"` (TM1 03 05, TM3 10 T04); other options are reported without a fix
- [[Meclib Workbench]], editors: a closing bracket is also added before the end of a CAS part (`@}`, `#}`), e.g. `[` after `fb_floats(...)` in `{@fb_floats(S_A, A, 0.005)@}`
- [[Meclib Workbench]], inputs: model answer (Maxima) and syntax hint (castext) are one-line code editors with syntax help and autocomplete; in the syntax hint, `{` offers the multilingual hints `{@meclib_h_alg@}`, `{@meclib_h_number@}`, `{@meclib_h_unit@}` (the one of the input's type first); the syntax help knows these three variables of `fb_value.mac`
- [[Meclib Workbench]], review: new rule `prt.fb-floats` - meclib feedback on the answers to algebraic and numerical inputs: `{@fb_vars(sans, tans, ...)@}` in the feedback of a PRT node becomes `[txt, ok]: fb_floats(sans, tans, 0.005);` in the PRT's feedback variables and `{@txt@}` in the feedback; a node with AlgEquiv that compares an algebraic input with its model answer and has no meclib feedback gets the same at the start of its false branch; a node that compares a numerical input with its model answer gets `{@fb_unit(sans, tans, tol)@}` there. `txt1`, `ok1`, ... for several calls in a PRT; all nodes of the PRT get the format html; the nodes become quiet; the answer tests stay (grading unchanged); the question variables get `fb_dims: [];` if they lack it. Calls of `fb_vars` with a label (4th argument, vector components) are reported by `prt.fb-vars-label` and converted by hand. New hint `qv.fb-dims`: [[fb_floats()]] used, but `fb_dims` missing or empty (no unit check)
- [[Meclib Workbench]], review: `prt.feedbackformat` is one finding per PRT and sets every branch of the PRT to html (STACK wants one format per PRT), also if the branches in Markdown are empty (the default of question generators). In Markdown, Moodle shows the feedback without the yellow background (the workbench preview shows it anyway), and STACK escapes texts inserted with `{@...@}`: the `[[lang]]` blocks of meclib feedback appeared as text (TM1 08 02a)
- [[Meclib Workbench]], preview: PRT feedback in format Markdown is shown on a grey background with the note "Markdown format, so no yellow background in Moodle" (as Moodle shows it; before, the preview showed the yellow background anyway)
- [[Meclib Workbench]]: regression tests of its own (`tools/workbench/tests/`, Python `unittest`, no Maxima needed): `tests/run_tests.bat` or `python -m unittest discover -s tests -v` in `tools/workbench`; first cases for the review rule `include.unused`

2026 11 01
- [[fb_floats()]]: if the answer contains only one number, the hint on a deviating value no longer names it ("Marked number 6.25: The value is too large ..." becomes "The value is too large ..."); also inside a function argument or exponent with a single number
- [[Meclib Workbench]], Check: PRTs with simplification off whose feedback comes from a meclib function that builds its text with `castext()` (e.g. `fb_unit`) failed with "ssearch: unsuitable optional arguments": the nested castext ran with `simp: false`; the castext renderer of `Maxima/tests/harness.mac` now also computes with `simp: true` in nested calls
- [[Meclib Workbench]], preview: a syntax error in a text (Maxima: "Premature termination of input at $", which names no place - the `$` is the end the workbench adds) now names the incomplete `{@...@}`, `{#...#}` or `[[if]]`/`[[define]]` attribute and why: missing closing bracket, unclosed string, bracket closed by the wrong one, trailing operator
- [[Meclib Workbench]], syntax help: `build_help.py` also reads STACK's function library documentation (`doc/en/CAS/Library`), with descriptions of the arguments and the return value; this adds 28 STACK functions that are not defined with `:=` in STACK's Maxima files, among them `stackunits(number, unit)`, `backtosibase()`, `str_to_html()`, `str_to_js()`. The STACK documentation is taken from the STACK API's source if present (no separate download)
- [[Meclib Workbench]], input editor: the coded options (insert stars, hint attribute, forbid float, lowest terms, check type, strict syntax) are dropdowns "value – meaning" (texts of STACK 4.13.1); the tooltip of these and of verify/validation shows STACK's explanation and the current choice
- [[Meclib Workbench]]: edits of a question with a large text (over 64 KB, e.g. an image embedded in the question text) were not saved ("not saved: NetworkError when attempting to fetch resource"), and switching to another question failed as it saves first: browsers refuse a save sent with keepalive above 64 KB; keepalive (which lets a save finish when the page is closed) is now used only for smaller saves

2026 10 31
- [[Meclib Workbench]], preview: questions with simplification off (`questionsimplify` 0) were shown without text and feedback - the castext renderer of `Maxima/tests/harness.mac` ran with `simp: false`, so its own positions stayed unevaluated sums ("... is not of type NUMBER"); it now computes with `simp: true` and evaluates the expressions of the text with the question's setting, as STACK
- [[Meclib Workbench]], Check: in units mode (units input or units answer test) unit names are allowed in answers even where a question variable has the same name, as in STACK (`cassecurity`: units are checked before the teacher's variable names). Before, the workbench rejected e.g. the names input of a meclib graphic with the force "m g" (`m*g`) when `g` was a question variable
- [[Meclib Workbench]], review: new rule `qv.unit-name` (required) - a question variable named like a STACK unit (`g`, `m`, `mm`, `F`, `A`, also `yA` = yoctoampere ...) in a question in units mode. STACK accepts the unit in a student's answer as valid but replaces it by the variable's value when grading: with `g: 10*m/s^2`, the answer 300000 g·m/s² for 300 N is marked wrong (`ATUnits_incompatible_units`, checked with STACK 4.13.1). Without units mode the variable would make answers containing the name invalid. No automatic fix: rename the variable (e.g. `g0`)
- [[Meclib Workbench Review Rules]]: new wiki page with all review rules (key, level, automatic fix, what is checked and why), generated from `rules.py` by `tools/workbench/build_rules_doc.py`; the rule list in the workbench README is replaced by a link to it

2026 10 30
- [[Meclib Workbench]], question tests: test mode for creating and editing tests ("+" / "✎"): the preview turns red, the inputs take CAS expressions with question variables (e.g. prepared typical errors), Check evaluates them for the current variant, the expressions are stored in the test
- [[Meclib Workbench]], PRT editor: tooltips for the answer tests and their options, links to the STACK documentation and to STACK's test cases of the chosen test; list of answer tests corrected to STACK's names (`Units`, `UnitsStrict` instead of `UnitsSigFigs`, `UnitsStrictSigFigs`; `SigFigsStrict`, `Antidiff`, `AddConst` added)
- [[Meclib Workbench]], preview: `[[if]]` blocks of the question text show all branches with their tests and values (inactive ones greyed, `[[elif]]` supported); a button at the block switches to what Moodle shows; the castext renderer of `Maxima/tests/harness.mac` has the marked variant `[[wbif]]` for this
- [[Meclib Workbench]], editors: syntax help for `fb_dims` (box in the assignment `fb_dims: [...]`, autocomplete inserts the assignment); `[[ if ]]`, `[[ else ]]`, `[[ /if ]]` with blanks are rendered like STACK
- [[Meclib Workbench]]: the jump button "Review" of the editor is red while there are open review findings; folder dialog ("...") fixed for folder names with umlauts (Windows: the dialog process now writes UTF-8)
- [[Meclib Workbench]], review: new rule `text.raw-in-math` - `{#...#}` inside a formula is reported and replaced by `{@...@}` (Moodle cannot save it, MathJax fails on `#` where the text is shown unevaluated)
- [[Meclib Workbench]], review: new rules `include.unused` (meclib include of which no function or variable is used, fix removes it; saves compile time) and `include.missing` (meclib function or variable used without its include, fix adds it)

2026 10 27
- [[Meclib Workbench]], Graphic page: graphics can be saved as graphic files (`<name>.graphic.json` in a question folder: initdata, start state, decimal separator, [[jsxgraph]] block) and opened again; "New" starts an empty graphic with a grid only; a badge shows the open file and unsaved changes; "PNG" saves the graphic as shown as `<name>.png` (2x, without border and version text; needs Playwright)

2026 10 24
- [[Meclib Workbench]]: images referenced with a query (`@@PLUGINFILE@@/name.jpg?time=...`, as Moodle's editor writes them) are shown in the preview and no longer reported as unused files by the review (whose fix removed them)
- [[Meclib Workbench]]: a Maxima session is kept started in advance, so opening a question no longer waits for Maxima to start (several seconds)
- [[Meclib Workbench]], question tests: input values longer than 255 characters (the state of a graphic) are stored in a question variable `qt<test>_<input>`, since Moodle's import fails on them ("error writing to the database"); the review moves such values of existing tests
- [[Meclib Workbench]] without internet: `python fetch_vendor.py` (in `tools/workbench`) downloads local copies of JSXGraph, MathJax, CodeMirror and marked, which the workbench then uses instead of the CDN; meclib files from GitHub (dev, main): without a connection the copy of the last fetch is used, with a message

2026 10 23
- `fb_fbd.mac`, `fb_value.mac`, `fb_spline.mac` set a version variable (`fb_fbd_version` etc., date of the last change), visible e.g. in `[[debug/]]` blocks; new demo question `demo_questions/meclib_diagnostics.xml`: Maxima and STACK library version, versions of the included meclib files, JSXGraph and meclib.js versions, browser and timing of the graphic, and a PRT that checks `fb_force()` and `fb_unit()` (score 1 with the model answers)
- `Maxima/dist/` (compact copies of the feedback libraries without comments) and `tools/build_dist.py` removed: they did not make STACK faster (STACK drops comments when it reads the code; the time goes into the later compile steps). A question that includes `.../Maxima/dist/...` fails as soon as STACK compiles it again ("stack_include ... could not retrieve"); the [[Meclib Workbench]] review reports such includes and switches them to `.../Maxima/<file>`
- [[Meclib Workbench]]: set-up of the STACK API (Docker Desktop, versions of the Moodle server, build, check, troubleshooting) described in the README under Configuration
- `fb_fbd.mac`, `fb_value.mac`, `fb_spline.mac`: the German/English texts are written with the new helper `fb_lang(de, en)` instead of `castext("[[lang code='de']]...[[/lang]][[lang code='en,other']]...[[/lang]]")` (241 texts; the texts with `{@...@}` stay castext). Same output in STACK (checked in both languages), but STACK compiles the question code much faster: `fb_fbd.mac` 19 s → 8 s at import and first preview. The cause of the long times is a quadratic step in STACK's compiler (reported to the STACK developers)
- [[Meclib Workbench]]: the question tests can run in STACK itself ("STACK ▶"): STACK API in Docker, built once for the STACK and Maxima version of the Moodle server (`tools/workbench/stackapi.py`), with the Maxima files of the working copy for `stack_include`
- [[Meclib Workbench]], Questions page: STACK question tests - a button per test case below TAns/Check runs it (inputs filled, checked, compared as STACK does), "+" stores the current answers and their result as a test case with a description, edit, delete, run all; the tests are STACK's `<qtest>` in the file. PRT penalty 0 when the score is 1 (as STACK); TAns fills in the number for models answers with `dispdp`/`dispsf`
- [[fb_floats()]], [[fb_HAG]]: very small or large numbers in the feedback are shown in scientific notation (as the question option says, e.g. 1.500×10⁻¹⁴, with the question's decimal separator) instead of STACK's plain float display 1.5E-14
- [[Meclib Workbench]]: the header dropdowns show version numbers only (details as tooltip); Questions page: the folders as a tree with a filter field (as on the Tests page); syntax help: "tests (n)" opens the Tests page at the tests of the function; review: an unused embedded file names where it is stored and which text shows another file of its type instead
- [[fb_HAG]] is now part of `fb_value.mac` (before: a copy in each question): texts in German and English, values as formulas with 3 significant figures and the question's decimal separator ([issue #70](https://github.com/mkraska/meclib/issues/70)); the workbench review offers to replace the local copies
- `fb_value.mac`: no `funmake()` any more (forbidden in STACK questions): STACK refused every question that included the dev version of `fb_value.mac` ("Error(s) in question-variables"); the TeX output of the marks of [[fb_floats()]] is now done by named functions, which the security test checks
- `fb_force()`: the deviation of the direction and the distance of the line of action are written with the question's decimal separator (`90,0°` with the decimal comma)
- [[Meclib Workbench]], review on opening a question: reminder for meclib includes from a branch other than main (fix: switch to main after the merge); local copies of meclib functions in the question variables (fix: delete, include the file)
- [[Meclib Workbench]], Questions page: an answer that uses the name of a question variable is invalid, as in STACK ("Forbidden variable or constant"), unless the name is among the input's allowed words
- [[Meclib Workbench]]: STACK version in the header (from `config/stack/<version>/`, with `profile.json`: release, bundled JSXGraph, supported Maxima versions); a switch can set JSXGraph to the bundled version; JSXGraph or Maxima that do not match are marked; logos from `vendor/logos/`

2026 10 22
- [[Meclib Workbench]]: Maxima version selectable in the header of the Questions and Tests pages (all installations found, e.g. every `C:\maxima-*`)
- offline tests: line breaks inside TeX math are ignored when feedback texts are compared (Maxima versions break long TeX output differently)
- [[Meclib Workbench]], Tests page: Run button for the scope marked in the tree; decimal separator switch (0.5 / 0,5) for runs and display, numbers left with a decimal point marked; graphics of each case in its row; expected values that refer to the set-up shown evaluated after a run

2026 10 21
- [[Meclib Workbench]], Tests page: tree of the test cases in a left column (scenes, and the offline Maxima tests grouped by free-body-diagram feedback, answer feedback and other functions); a Maxima test file shows its cases with call, sans/tans, set-up statements and the expected result, feedback texts formatted (de/en); not run yet. Compact rows: flag as symbol, feedback in STACK's yellow box, sans/tans typeset as in the validation, set-up shared by several cases shown once. "Run" per file and "Run all Maxima tests": the cases run in Maxima (meclib files of the working copy), passed/failed per case, actual result with the difference marked; thumbnails of the objects of the diagram tests

2026 10 20
- [[fb_floats()]]: a wrong function with the right argument (e.g. `asin(x)` for `acos(x)`): only the function name is underlined, "Check the function."
- [[fb_floats()]]: a call without a partner is also marked when no summand has a partner (e.g. `asin(...)` for `acos(...)`), instead of the general hint
- [[fb_floats()]]: the general hint (no summand in common, nothing else to say) is now "Tut mir leid, leider habe ich keine konkreteren Hinweise." / "Sorry, I have no more specific hints."
- [[fb_floats()]]: feedback on the arguments of functions (sin, cos, ..., log, exp) and under roots: the calls are paired with those of the model answer and their arguments compared recursively ("Under the root: In the argument of cos(2·α): Number 2: ..."); a call without a partner marks its term
- [[Meclib Workbench]], Questions page, "Input ...": type "expression with rounded numbers (fb_floats)" (algebraic input, floats allowed; PRT `[txt, isOK]: fb_floats(S_X, X, tol)` with the relative tolerance of the dialog)

2026 10 19
- [[Meclib Workbench]], Questions page, "Input ...": types "choice: dropdown list" and "choice: radio buttons" (model answer `X_mcq`, a list of choices added as a template at the beginning of the question variables; PRT `S_X` = `mcq_correct(X_mcq)[1]`); the messages report a choice list that is not a list or has no correct choice
- [[Meclib Workbench]], Questions page: choice inputs (dropdown, radio, checkbox) in the preview, with the entries of the evaluated model answer `[[value, correct, display], ...]`; "TAns" picks the correct entries, "Check" passes the chosen value (checkbox: the list of the ticked values) to the PRTs
- [[Meclib Workbench]], Questions page: the note on a missing `;` in the question variables names the line where it is missing ("no ; at the end of this line"); a click puts the cursor right where the `;` belongs

2026 10 18
- [[fb_floats()]]: the deviating numbers and extra summands are underlined instead of red (`\color` needs a MathJax extension that Moodle's MathJax 3 may fail to load; the whole formula was replaced by an error message)
- [[fb_floats()]]: no feedback on the numbers when a summand has a wrong unit (with `fb_dims`)
- [[Meclib Workbench]], Questions page: "Graphic: interactive ⇄ static" switches the `[[jsxgraph]]` block at the cursor (inputs `objects`/`names` deleted or added, `input-ref-...` and `var stateRef;` adjusted; refused while a PRT uses the inputs); new review rules for graphics bound to missing inputs, interactive graphics in the feedback and left-over graphic inputs

2026 10 17
- New feedback function [[fb_floats()]] in `fb_value.mac`: symbolic answers with rounded coefficients of any structure (products, powers, roots); both answers are normalised with `expand(float(...))`, the expressions without their numbers must agree, and the numbers are compared one by one with a relative tolerance (feedback per deviating number, via [[fb_unit]])
  - the evaluated form of the answer is shown with the deviating numbers underlined, if the answer differs from it
  - the summands are compared one by one: an extra summand is underlined, with the [[fb_vars]] feedback for it ("Check the marked term." otherwise); a missing summand is reported ("right except for a missing term")
  - optional unit check: with `fb_dims: [a = "m", c = "N/m", ...]` (units as strings, no clash with variables such as `m`) a marked summand or the whole answer is checked for its unit (wrong unit, sum of different units, function of a quantity with a unit); `fb_dimension(sans, tans)` for the whole answer alone
- [[Meclib Workbench]], Questions page: a change of the open file on disk is noticed when the page gets the focus again; without unsaved edits the file is reloaded, otherwise the conflict box ("Reload from disk" / "Apply my edits") appears; a renamed or deleted file is reported
- `fb_floats()`: no `concat()` any more (forbidden in STACK questions; the decimal numbers are hidden behind `%_P[i]` instead)
- offline tests (`Maxima/tests`): new test `test_security.mac` - no function of the meclib files may call a function or use a variable that STACK forbids in every question (from STACK's security map)
- [[Meclib Workbench]], syntax help: about 90 more Maxima functions (lists such as `copylist`, `member`, `delete`, `assoc`, `sort`, `lsum`, `apply`; strings; `sqrt`, `atan2` and the other elementary functions; algebra such as `expand`, `coeff`, `rhs`, `linsolve`; vectors and matrices; predicates), with short examples for working with `initdata`

2026 10 16
- [[Meclib Workbench]], Graphic page:
  - "Edit points": a red handle on each point argument of the objects (taken from the object signatures of the syntax help); dragging one changes initdata and redraws the graphic, snapping to 1, 0.5 or 0.1 grid units or free
  - shelf of object types (supports, bodies, loads, kinematics, annotation): drag one onto the graphic, or click it and then into the graphic; it is added to initdata at that point with default arguments (signature and description as tooltip)
  - the initdata field is a code editor with the syntax help of the Questions page (signature box, autocomplete of object names after `["`)
  - the help box of a code field no longer disappears when another field had the focus before
- [[Meclib Workbench]], Graphic page: the shelf buttons show icons of the objects (`shelf_icons.json`, made by `tools/workbench/build_shelf_icons.py` with the workbench server and Playwright; run it again after a change of the shelf or of the drawing of an object)
- [[Meclib Workbench]], code editors: the help box can be dragged out of the way (it stays there, double click: it follows the cursor again); F2 switches it off and on (Questions page: also in the editor settings)
- [[Meclib Workbench]], Tests page: timing summary next to the pass count (sum and median of the initialisation times, slowest case, wall time) and a table of the runs of the session, to compare JSXGraph or meclib versions

2026 10 15
- [[Meclib Workbench]]: the variables table of the preview lists names assigned by a list assignment such as `[aa, bb]: rand([[1,4], [2,3]])` (they were missing)
- Wiki sync (`tools/wiki_sync.py`): a page last changed by the sync itself is no longer taken for an edit on GitHub (the run of 2026 10 15 failed on History for this reason)

2026 10 13
- [[fb_EE()]]: the feedback for an equation with wrong terms ("Prüfen Sie den Term mit ...") showed as raw castext (`["%root", ...]`) in Moodle; fixed
- [[Meclib Workbench]]:
  - Maxima times in the preview header (variables, texts, answers, PRTs) and per PRT below its feedback (feedback variables, nodes); the first run after a Maxima start is marked, since it includes Maxima's warm-up
  - PRT trees run left to right when they fit the column, with the description of each node
  - meclib scenes (`[[jsxgraph]]`) in PRT feedback are shown in the preview; the specific feedback is evaluated with the answers and shown below the question
  - review rule "Multilingual syntax hint" adds `stack_include` of `fb_value.mac` when the question lacks it
- Wiki pages are published from the drafts in `doc/wiki` by a GitHub Action on every push to `dev2026` (`tools/wiki_sync.py`); pages edited on GitHub since are not overwritten but reported
- Top level `.gitignore` (workbench history and backups, logs, Python caches)

2026 10 12
- [[Meclib Workbench]]: 
  - MathJax 3.2.2 (default of Moodle 5) can be chosen for the graphics
  - syntax help in the code editors (signatures, argument descriptions, wiki/STACK documentation links, autocomplete, castext snippets, closing brackets), built by `build_help.py` from code, wiki and STACK documentation
  - the preview keeps the answers after an edit and checks again, **Restart** clears them
  - each PRT sees only its own feedback variables (as in STACK)
  - profiling: The messages show where Maxima spends the time
  - side bars beside editor and preview with the buttons of the column and its sections (side set in the bar's `⋯` menu, which also holds the editor settings)
- [["contact"]]: default length of the gray cross is 3 grid units (was 1)
- [[Feedback for "contact"]]: forces at the contact with other names are commented as probable reactions (normal, tangential, or with their angle), unless listed in the new optional argument `ignoreNames`; wrong directions are reported with their angle
- [["forceGen"]], [["momentGen"]]: no load is created while the name field is empty; the field is outlined in red instead
- New function [[fb_objects()]]: reads the objects input like `stackjson_parse(objects)`, about 60 times faster (0.02 s instead of 1.2 s for 25 objects, in every PRT)
- New feedback function [[fb_EE()]]: one equation of equilibrium against the sums of the student's free-body diagram (sign of the sum, names, terms; empty if right)
- [[Sums of Forces and Moments]]: new `sumF()` (sum of forces in a direction, also of a [["dir"]] object) and `sumM()` (moments about a point) with the options `contacts` (forces at contacts with the exact direction of the contact and the contact point) and `at` (symbolic point of application, e.g. a centre of gravity); `sum_xyM()` uses them and is kept for existing questions
- New feedback function [[fb_fbd()]]: the checks of a free-body diagram that do not depend on a single support (system boundaries, names: missing, taken by given loads or reserved symbols, the same at several supports, form; number of drawn forces and moments)
- New function [[fb_contact_reactions()]]: names of the normal and the friction force the student drew at a contact, to build reference equations with the student's names
- New feedback function [[fb_unique_names()]]: reactions at several supports must have different names (replaces the unfinished draft `fb_duplicates()` on [[Feedback for Free Body Diagrams]])
- Offline Maxima tests use the newest STACK version in `config/stack/`, as the workbench does; new wiki page [[Testing a new STACK version]]


### Main Branch

2026 10 11
- [["line2p"]]: control points no longer stick to intersections that depend on the line itself (questions that add such intersections to `targets`, see [[Dynamic intersection of two "line2p" obbjects]]); while a control point is dragged, those elements are neither attractors nor snap points
- Regression test scenes can simulate drags (`drags` field in `tests/scenes`), new scene `line2p_intersections` 
- New matrix feedback functions [[fb_unit_matrix()]] and [[fb_vars_matrix()]] in `fb_value.mac`: element-wise check of vector and matrix answers, feedback only for wrong elements, with labels (x-component, Row 1 column 2, or own labels like `['x_A, 'y_A]`); see [[Matrix Feedback]] and [[Matrix input]] (question text as a table row with label, input, unit and validation)
- `fb_system()`: system elements must be shown and environment elements must not be shown; feedback text starts with `<br>` like the other feedback functions
- [["q"]]: missing angle (`phi`) in the state data defaults to 0
- [[Meclib Workbench]]:
  - input dialog for vector/matrix inputs (numbers or expressions) creating input, PRT and table row
  - PRT editor (nodes, feedback variables, add/delete nodes and PRTs) with the node tree in the preview column, taken branches highlighted after Check
  - Undo/Redo, kept in `.workbench-history` next to the question file
  - inputs and PRTs sorted by their position in the question text
  - new review rules: math delimiters in Markdown (`\\\(` recommended), old matrix feedback, unused embedded files (shown with the option to delete them)
  - embedded images in the preview, section navigation buttons, split of multi-question files into one file per question in category folders
  - review rule for missing `;` at line ends of Maxima code
  - split files contain no category entry, so they can be imported as a new version
- Offline tests for `fb_name()`, `fb_spline()`, `fb_system()` and the matrix functions ([[Offline Maxima Tests]]); object scenes for supports, loads, bodies and annotations

2026 10 07
- `fb_fix13_names()`: removed a dead check on an unassigned variable (no H/V/x/y naming check for fix13, which has exactly one reaction force); wording of the "single letter" message aligned with `fb_fix1_name()`
- `fb_unit()`: added the missing `&nbsp;` to four English messages (too large, too small, sign, mantissa)
- `fb_coeffs()`: removed a double gap between the variable name and the coefficient feedback; new wiki page [[fb_coeffs()]]
- `fb_q()`: relative magnitude check now uses the absolute relative error, so too large values are detected as well
- `fb_fix1()`, `fb_fix12()`, `fb_fix123()`, `fb_fix13()`: removed a double space in the "not deactivated" message
- Offline regression tests for the Maxima feedback functions (`Maxima/tests/`), see `Maxima/tests/README.md`



2026 10 06
- Internationalization (`[[lang]]`) completed for the remaining Group-2 feedback functions (`fb_fix13`, `fb_fix13_names`, `fb_force_hvxy`)
- Restructured all internationalized free-body-diagram feedback functions (`fb_name`, `fb_force`, `fb_force_hvxy`, `fb_fix1`, `fb_fix12`, `fb_fix12_name`, `fb_fix123`, `fb_fix123_name`, `fb_fix13`, `fb_fix13_names`, `fb_unidir`, `fb_contact`) to a "split-parts" architecture: every language-specific text fragment is a named local variable declared once at block entry; dynamic values are plain-concatenated at the point of use instead of being rebuilt per call
- Settled convention: developer-facing diagnostic messages (question-authoring errors, not student mistakes) stay English, inline, unhoisted
- Fixed inconsistency in `fb_contact()`'s unresolved-`targetRef` message (was German/unwrapped, now English, matching the above)

2026 10 05
- `fb_force()`: signature extended for a unit-tagged `toldist` (grid-scaled distance tolerance)
- `fb_name()`: made more robust — new optional `[opt]` parameter to silence the "no match" message; name comparison now normalizes CAS symbols vs. strings before comparing
- `fb_contact()`: add a compression/tension sign check (a contact can only push, never pull)

2026 10 04
- `fb_force()`: added a line-of-action distance tolerance (plain number or unit-tagged `[tol,"unit"]`); multi-name LaTeX rendering and `castext()` formatting fixes
- Add `fb_force()`: general-purpose check for a single active force not tied to a support/contact index (direction + line-of-action-through-a-point check)

2026 10 03
- `fb_contact()` / `fb_resolve_ref()`: `targetRef` may now be a list, so one contact can cut away several environment objects at once (e.g. two wall segments meeting at a corner)

2026 09 30
- Adjust the formatting of result strings in `fb_system()` and `fb_reactions()`
- Fix the error handling in `fb_unit()`
- Avoid unintended units activation in `fb_unit()`
- Fixed problem in `fb_coeffs()` and make it bilingual
- Extend `fb_dir()` and add `fb_reaction_name()`
- Adjust the signature of `fb_varsOK()` to match `fb_vars()`

2026 09 29
- Adjust a feedback string in `fb_contact()`

2026 09 29
- Add `active` option to [["dir"]] object for choosing a coordinate direction; new `sum_dir()`, `contributor()`,
  and [[Feedback for "dir"]] (`fb_dir()`)
- `fb_coeffs()`/`fb_vars()` gained a coefficient tolerance parameter, filtering out numerically
  negligible terms before checking for missing/spurious variables
- New `deg2rad()` in `fb_value.mac` for grading answers that use the `deg` unit symbolically
- [[Feedback for "contact"]]: dropped the quotes around the referenced object's name in the
  "not deactivated" message

2026 09 26
- Add [["contact"]] object for free body diagrams

2026 09 22
- Fix [#63](https://github.com/mkraska/meclib/issues/63), Infobox not displayed for points with children, due to a temporary regression in JSXGraph 1.12.1 and 1.12.2

2026 04 09
- Fix [#57](https://github.com/mkraska/meclib/issues/57), was due to buggy version comparison

2026 04 08
- Update jsfiddle link in wiki (still with limitations)
- Fix [#58](https://github.com/mkraska/meclib/issues/58) (text field size in [["momentGen"]] and [["forceGen"]])

2026 03 07
- Make multilingual string constants in feedback functions local (for `fb_value.mac`)
- Add constants for multilingual syntax hints [[Multilingual questions]]

2025 05 13
- Bilingual and separator-aware version of `fb_spline()` [[Values and Slope of Splines]]

2025 03 30
- Fix grid spacing for JSXGraph 1.10.1

2025 03 28
- Fix the decimal separator in the feedback provided by [[fb_unit]]

2025 03 04
- Bilingual version of [[fb_unit]] with updated unit test question

2025 03 02
- Bilingual version of [[fb_vars]] with updated interactive and unit test questions

2025 02 18
- Handle missing decsep attribute if fbd_names object is available (as in ONYX)

2025 02 17
- Implemented [#51](https://github.com/mkraska/meclib/issues/51) (decimal separator synchronized with STACK)
- Adjust placement of version info

2024 11 26
- `cleanupName()` in `meclib.js` modified to avoid spurious spaces 

2024 11 25
- `fb_reactions()` corrected
- `sums_xyM()` created 

2024 11 24 
- Add snap parameter to [["crosshair"]], adjust layer 

2024 11 21
- Fix problem with [[fb_bar]]

2024 11 16
- Re-implementation of [["rope"]] (only in meclib.js, not in imeclib.js)

2024 10 24
- Fix [["polygon"]] (only in meclib.js, not in imeclib.js)

2024 10 14
- Adjust color and layer of axes defined by [["grid"]]

2024 09 24
- Takeover of dynamic objects
- Fix default of drawZero option for grid 

2024 04 02
- Fix serialization of [["circle"]] (method `data()`)

2024 03 08
- Fix of #47, detection of resultants of [["q"]]
- Fix tick label digits in [["grid"]]

2024 03 04 
- Add [[MatchByParallel()]]
- Add [[fb_system()]]
- Fix `fb_fix1()`

2024 03 02
- Fix snap behaviour of [["force"]]
- Add [[fb_reactions()]]

2024 02 23
- Fix label offset for [["rope"]]

2024 02 21
- Enforce snaptogrid of [["force"]] objects when dragging the vector

2024 02 19
- Fix #46, update of input fields by [["force"]] object

2024 02 17
- Modify behaviour of [[fb_vars]] (nonzero numeric `tans` values now aren't ignored).
- Add unit test for [[fb_vars]].

2023 12 05 
- Implement #32 (avoid zero length of force vectors)

2023 12 02 
- Takeover of https://github.com/aaronamran/meclib_fork/blob/main/meclibchanges.js as imeclib.js. In this version most objects can be moved by JS scripts. See [[Moving objects by scripts]]

2023 10 06 
- Enforce grid distance of one axis unit (sometimes sub-gridlines were drawn)

2023 08 03
- Switch off automatic point names (relevant for script-generated points)

2023 07 08
- Auto-correction of input in [["momentGen"]] and [["forceGen"]] to avoid complaints by STACK about forbidden names (with more then one character before the first underscore).

2023 06 28
- Add object [["frame"]]

2023 06 09
- Fix issue #33 in [["grid"]] (formatting of axes tick labels in JSXGraph 1.5) 

2023 05 12
- Add option `"dotted"` to [["force"]]

2023 05 08 
- Fix issue #38 in [[fb_unit]] 

2023 05 04
- Adjust container sizing logics in [["grid"]] to upcoming new STACK version
- Add "Change" event in the update() function for notification of changed input in new STACK version

2023 04 30
- Change layer of [["grid"]] to 8. This puts axes and grid to the foreground. Grid should be in the background. See issue [#37](../issues/37)

2023 04 29
- Extend [["polygon"]], can have multiple holes now.
- Color of [["line"]] objects can be specified via "name" argument
- Color of [["node"]] objects can be specified via optional argument 

2023 04 16
- Add English version of [[fb_vars]] and [[fb_unit]]

2023 04 09
- Add unit test for [[fb_vars]]

2023 04 08 
- Change the test concept for [[fb_unit]]. Test is split into an interactive one (quiz mode adaptive) and a non-interactive one (quiz mode direct). This was enforced by the non-interactive test suite failing by timeout in adaptive quiz mode, which is better for interactive tests.
- Add interactive test question for [[fb_vars]].
- Add unit test question for [[Feedback for unidirectional supports]].

2023 04 07 
- Add [[fb_name]] to `fb_fbd.mac`

2023 02 07
- Add tests T03a and T03b to unit test QA 01 for [[fb_unit]]. They adress cases with zero tolerance.

2023 01 23
- Implementation and unit test (QA 05) for [[fb_bar]]
- Fix unit test (QA 04a) for [[Feedback for line loads]]
- Fix unit test (QA 03) for [[Feedback for unidirectional supports]]

2023 01 21
- Complete conversion of [[Feedback for line loads]] to use of `castext()`. Closes #27.

2023 01 17
- Fix [[Feedback for line loads]] formatting of feedback for resultant value

2023 01 16
- Fix [[fb_unit]] feedback for correct results

2023 01 13
- Deactivate `snaptopoint` for inactive forces to prevent unintended misplacement.

2022 12 16
- Create function [[fb_bar_name]] and corresponding unit test (QA 02 in the [[Demo Moodle Course]])
- Improve function `toTEX()` in meclib. Better display of multi-character indices.

2022 12 11
- Improvements of unitless value handling in [[fb_unit]]

2022 12 09 
- Add diagnostic message to init() function (for unknown object specifications)

2022 12 02
- Improvements of zero value input handling in [[fb_unit]]
- Streamlining of the test question for [[fb_unit]] (QA 01 in the [[Demo Moodle Course]])

2022 11 25
- [["crosshair"]] writes scaled coordinates to `names`.

2022 11 23
- [["grid"]] Support for inverted axes directions
- Avoid empty names in `names` input field by converting empty names to `NONAME`.

2022 11 05
- Version info string modified. Now JSXGraph version and Meclib version are displayed.

2022 10 30 
- [["spline"]] with option `pure` has no grid snap of the control points. This ensures that the control points are set as specified.

2022 10 16 
- Refactoring of [[fb_unit]] More reliable handling of zero values.
- Test question for [[fb_unit]].

2022 10 02
- Add check for units mismatch to [[fb_unit]]. The default feedback of the answer test can be switched off.

2022 10 01 
- Introduction of boolean versions of the feedback functions for values (`fb_numberOK()`, `fb_varsOK()`, `fb_unitOK()`), see e.g. [[fb_vars]]
- Implementation of [[fb_dim]], dimensional check of expressions with physical quantities.
- Handle student's answer = 0 in [[fb_number]] and [[fb_unit]].

2022 09 22
- Consistent naming and signature of feedback functions for free body diagrams to `fb_xxx_name(obj, names, index)`

2022 08 15
- Adjustment of [["circle2p"]] to newer JSXGraph (modified signature of intersection object)

2022 08 09
- [["line2p"]] got an optional perpendicular line (thus enabling of setting the normal to a line)

2022 08 02
- [[fb_vars]] upgraded to STACK 4.4

2022 08 02
- Move source of feedback functions for free body diagrams from the wiki to the [source file](https://raw.githubusercontent.com/mkraska/meclib/main/Maxima/fb_fbd.mac)
- Successful test of include mechanism in question variables and question text (new in STACK 4.4)

2022 07 31
- Adjustment to JSXGraph 1.4.5 (there were problems with text input fields)

2022 07 22
- Add state option `"silent"` to [["force"]], suppresses the infobox at the point
- Make `phi` argument of [["q"]] optional (resolves #16)

2022 07 19
- Improvement of the precision feedback in [[fb_unit]] and [[fb_number]]. The percent deviation is given with just one significant figure. "Deviation is at least xxx%".

2022 05 13
- Add options for scale and decimal precision of the coordinate display of [["spline"]] objects
- Improve the feedback function `fb_spline()`, see [[Values and Slope of Splines]]

2022 05 11
- Make update of [["spline"]] more robust

2022 05 09
- Introduction of the constant `loadColor`
- Enforce consistent appearance of [["force"]], [["moment"]] and [["q"]] objects
- Change was required due to modified default colors in JSXGraph 1.4.3

2022 04 25
 - Reorganization of [[Dynamic display of coordinates]].
 - Default scale and decimal precision can be set by [["grid"]].
 - [["force"]] control points have decimal precision increased by one over the default value.
 - Scaling parameter of [["circle2p"]] and [["line2p"]] is obsolete 

2021 06 15
- Initial commit, project started