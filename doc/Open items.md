# Open items and hand-over notes

Working notes for continuing meclib work with Claude in a new session. Not a wiki page:
this file lives in `doc/` and not in `doc/wiki/`, so the wiki sync does not publish it.
Last update: 2026-11-06.

## Getting back up to speed (for Claude)

Start a new session that is linked to Martin's computer. The meclib clone
(`C:\Users\kraska\Documents\GitHub\meclib`, branch `dev2026`) must be a connected folder,
plus the question folders (`Documents\STACK\TM1`, `TM3`, `Demo`) when questions are involved.
Then read the following, in this order. That is enough; do not scan the whole repo.

1. This file.
2. `doc/wiki/History.md`, the top section "Dev Branch". It lists what changed recently, in Martin's words.
3. `tools/workbench/README.md`, as far as the task needs it. The headings are an index:
   Questions, Evaluation, Tests, Configuration (offline, STACK API), Files, Planned.
4. For review rules and other workbench code: `tools/workbench/tests/` (Python `unittest`, no Maxima needed).
   Run `tools/workbench/tests/run_tests.bat` (or `python -m unittest discover -s tests -v` in `tools/workbench`)
   before handing over. A changed or new rule gets a test case first (it must fail with the old code).
5. For Maxima feedback functions: `Maxima/tests/README.md`. Run the offline tests with
   `Maxima/tests/run_tests.bat` (Windows). The result is written to `run_tests.log`.
6. `doc/wiki/Meclib Workbench.md` and `doc/wiki/Testing a new STACK version.md`, when the workbench or a STACK upgrade is the topic.

Further context:

- Martin's working rules, conventions and earlier decisions are in Claude's memory
  (`/areas/meclib-library-maintenance.md`). Claude reads it automatically when meclib comes up.
- The question-design rules are in the `meclib` skill.

Working rules, in short:

- Discuss the logic before coding. No code without explicit go-ahead.
- Write files directly into the clone. Martin reviews the diffs and commits himself with GitHub Desktop.
- Ask before bulk edits in ambiguous cases.
- New entries go at the top of `doc/wiki/History.md` (dated, wiki links in `[[...]]`).
- After changing review rules: `python build_rules_doc.py` (wiki page "Meclib Workbench Review Rules").
- Do not run `build_help.py` without a wiki clone: it then drops many entries from `syntax_help.json`.
- `doc/wiki/` is published to the wiki by the GitHub Action on push to `dev2026`.
- The git status shown inside the device shell is unreliable (CRLF artefacts). Never commit from there.

Environment facts:

- Moodle server: STACK 4.13.1 (library 2026080600), Maxima 5.45.1.
- Local Maxima: 5.48.1 (selectable in the workbench header).
- Optional STACK API in Docker Desktop: set `XDEBUG_MODE=off`, otherwise PHP is about three times slower.
- Workbench: `tools/workbench/start_workbench.bat`, then open http://localhost:8765/. Restart it after changes to the Python code.
- Offline: run `python fetch_vendor.py` once.

## Status (2026-11-06)

- Committed and pushed up to 2026-11-01. The changes of 2026-11-06 (review rules `include.unused` fix,
  `maxima.multsgn`, `prt.fb-floats`, `prt.fb-vars-label`, `qv.fb-dims`, `prt.feedbackformat` per PRT; editor: closing
  brackets before `@}`, one-line code editors for model answer and syntax hint; preview: Markdown feedback grey;
  `tools/workbench/tests/`) are in Martin's clone, not committed yet. Details in `doc/wiki/History.md`, 2026 11 06.
- To check by Martin: one question converted by `prt.fb-floats` in the workbench (Check with a wrong answer).
- STACK issue #1940: merged; after the next STACK release on the Moodle server, measure the compile time of
  `fb_fbd.mac` again (before: 19 s, after the `fb_lang()` change: 8 s). Branch `iss1940` in Martin's fork can go.

## Open items

### Short term

- Review rule for verbatim copies of `meclib.js` in question texts (found in TM1 06 01 Aufgabe 2c, fixed by hand). Add the rule only if more such questions turn up.

- `toTEX()` in `meclib.js` (Martin, 2026-11-16, TM3 08 07): names that stand for Greek letters (`alpha`, `Delta`,
  also with subscript or factor such as `Delta_p`, `Delta*p`) get a backslash in labels (`\\alpha`, `\\Delta\\;p`).
  Reason: object names go into the `names` input, which must hold valid Maxima (no backslash, and `NONAME` is not
  allowed either), so a TeX name such as `"\\Delta p"` on a force or angle makes the input invalid in Moodle.
  Questions load `meclib.js` from `main`, so this takes effect only after the merge.
  Done in `dev2026` (2026-11-16, test `tests/js/test_toTEX.js`; `phi`/`epsilon` as \\varphi/\\varepsilon like STACK,
  `alpha1` → `\\alpha_{1}`; no gap after Delta/delta; accents `hat`, `dot`, `ddot`, `bar` as suffix, e.g. `Fhat`,
  `x_ddot`, `phi_ddot`); open: Martin's test, merge to `main` (TM3 08 07 already uses `Fhat` and `alpha`).
  Documented on the new wiki page "Labels and names" (draft in `doc/wiki`, linked from all object pages with labels).
- Done in `dev2026` (2026-11-16): `cleanupName()` (forceGen, momentGen) keeps Greek names and accents (base, accent,
  subscript: `x_ddot m` → `xddot m`, `F_hat_A` → `Fhat_A`), name field grows with the name; test `tests/js/test_cleanupName.js`.
- Idea (Martin and Claude, 2026-11-16, to be tested): Maxima function that writes the `texput` entries for a list of names
  by the rules of `toTEX()`, e.g. `meclib_texput([Fhat, Ahat, xddot, phiddot])`, so sketch and STACK show the same.
  Maybe also an issue/pull request for STACK (accent suffixes in the display of names, like Greek names).

### Performance and refactoring ideas (no decision yet)

- `meclib.js`: check whether a minified version helps the load time. Check first that the minifier does not break castext markers (`{@...@}`, `[[...]]`) or the version string at the top.
- If meclib is ever refactored:
  - First analyse what recent JSXGraph versions now offer, and which meclib workarounds and inconsistencies become unnecessary.
  - Review the coding style throughout.
  - Use named sets of options consistently. That alone should reduce the code size without loss of readability.

- STACK 4.15.0 (2026-12-02): `config/stack/2026111800/` added; offline Maxima tests pass (395/395); no question under
  Documents\STACK hits the breaking items of the release notes. Still to do: graphic scenes with JSXGraph 1.14.3,
  STACK API build for 2026111800 and question tests with it, syntax help (`STACK_TAGS` in build_help.py), record the
  version in config/README.md, Maxima/tests/README.md and History (wiki page "Testing a new STACK version").

### Workbench

See "Planned" in `tools/workbench/README.md`: folder tree, review of a whole folder, templates, editor assistants, bulk edits, gitsync split files, and more.

- `fb_varsOK()` is always true in the workbench, but works in STACK (2026-11-26, checked with the STACK API on
  TM3 10 01i: `L` instead of `l` gives `Ta-4-F`, a missing `g` gives `Tb-4-F`). It returns `stringp(fb_vars(...))`:
  `fb_vars()` returns "" when the variables are right and a castext (built with `fb_lang()`/`castext_concat()`) when
  not; the workbench's castext emulation returns plain strings, so `stringp` is always true there. Consequences:
  workbench test runs disagree with Moodle for every node with `fb_varsOK` (6 questions: TM1 01 01a, TM1 01 T02a,
  TM1 05 02, TM1 08 11a, TM1 08 12, TM3 10 01i). To do: (1) robust `fb_varsOK()` in `fb_value.mac`, e.g.
  `is(%_res = "")` instead of `stringp(%_res)` (same result in STACK, independent of the castext type) - meclib
  change, test first, then merge to `main`; (2) check whether other code in the workbench or in meclib relies on
  `stringp()` of castext. Optional later: review rule suggesting `fb_dims` + `fb_floats` instead of `fb_varsOK`/`DimOK`
  (as done in TM3 10 01 and TM3 09 02).
- Preview shows subscripted names wrong in the German part of meclib feedback (2026-11-26, TM3 09 05, PRT `phiddot`,
  test 4 answer `(L*g*m*sin(phi)+c_T*phi)/(L^2*m)`): with language de the `fb_floats` text shows `c\_T` (`{\it c\_T}`),
  with en correctly `{c}_{T}`. The STACK API (Check with API) gives `{c}_{T}` in both languages, so it is the workbench's
  rendering of the `[[lang]]` blocks (the first block, or the block evaluated first, misses STACK's display of
  subscripted atoms). Also in the cloud copy (Maxima 5.46). To do: find the difference, test first.
- After switching the preview to API, "Check" alone still shows the Maxima result; only "Update" makes the next Check
  use the API (Martin, 2026-11-26). Expected: Check uses the engine selected at the moment it is pressed.
- Rule `prt.fb-floats` sets tolerance 0.005 for exactly graded algebraic answers (2026-11-18, TM3 09 02 a1, a2, Ep;
  fixed there by hand to 0): `_grading_tol()` matches SAns/TAns of the nodes literally, so `rat(S_a1)` vs `rat(a1)` or
  `trigexpand(S_a1)` vs `a1` is not found and `r_fb_floats` falls back to `"0.005"`; `prt.fb-floats-tol` has the same
  blind spot (only the weak hint "cannot be checked"). To do: recognise value-preserving wrappers (`rat`, `ratsimp`,
  `expand`, `trigexpand`, `trigsimp`, `fullratsimp`) on both sides, also in the fb_floats call itself; for algebraic
  inputs without a recognised grading node use 0, not 0.005 (0.005 is the standard for numbers); same matching in
  `prt.fb-floats-tol`; test cases in `test_rules.py` first. Then search all questions in `Documents\STACK` for
  `fb_floats(..., 0.005)` at exactly graded nodes (the rule has already been applied to them).
- Done (2026-11-18): a syntax error in a test input or model answer no longer kills the evaluation (`cas_expr()`:
  `eval_string()` inside `errcatch()`, test `SyntaxErrorsCaught`); a failed Maxima session is dropped from the pool and
  started again on the next run (`SessionPool.drop()`), on Windows killed with its process tree (tests
  `PoolDropsFailedSession`, `CloseKillsTree`). To check by Martin on Windows: TM3 09 02 test 4 shows NULL/invalid.
- Done (2026-11-18): Check hung with Maxima 5.48.1 on Windows (TM3 09 02): `kill(simp)` before the run (the question
  variables assign `simp`); now `meclib_kill()` in `meclib_kill.lisp` skips Maxima's option variables (test
  `KillKeepsOptionVariables`). Diagnosis script: `KI\meclib-STACK\diag\diag_hang.bat`. Confirmed by Martin on
  Windows with 5.48.1 (all tests of TM3 09 02 run).
- Done (2026-11-18): validation checks the names of answers as STACK does for students (forbidden and allowed words,
  question variables, the two-character rule, function calls; `student_word_errors()`, tests in `test_stack_question.py`);
  placeholders like `[[BASIC-ALGEBRA]]` are reported by the review hint `inputs.word-lists`, not resolved.
- Idea, not discussed (2026-11-18): review rule for assigned question variables whose name has an `s` entry in STACK's
  `security-map.json` (all Greek names, `e`, `i`): students can type the name and read the value (STACK agents guide, 2026-11-16).
- Speed of Maxima on Windows (2026-11-12): the timing of a batch test run shows the time is spent computing in
  Maxima (TM1 09 04: about 0.12 s per PRT on Windows, 0.03 s on Linux). Next: a lean mode for batch runs (no TeX of
  SAns/TAns, no feedback castext), then Maxima in WSL (Ubuntu 22.04 has Maxima 5.45.1 as the Moodle server) or
  goemaxima in Docker.
- Way back to Moodle (2026-11-06, update 2026-11-30): IT has set up `qbank_gitsync`; local setup done (see
  KI\\meclib-STACK\\UEBERGABE.md), first export on the test server extmoodle waits for web service rights.
  - Bulk changes only between two courses, on the whole course backup (.mbz: download, change, restore). To check:
    the questions are in Moodle's backup format there, not Moodle XML.
  - Single changes in between: browser automation of "Import as new version".
  - Export and import of a category only if "import as new version" works for a whole category (otherwise the
    quizzes keep pointing to the old questions).
- Review rule `prt.simp` (2026-11-16, TM3 08 07): no hint when no unit can be lost, i.e. when the first argument of
  `fb_unit()` is a feedback variable (e.g. an angle shifted by 360° in the feedback variables) or the input is of type
  `numerical`. Martin: unnecessary hints reduce the attention for hints in general. Discuss before implementing
  (test case in `test_rules.py` first).
- Done (2026-11-18): Check of the preview in STACK itself (switch Maxima | API, `/api/q/stackcheck`, test
  `test_stackcheck.py`). Still to check: a question with a meclib graphic in the PRT feedback (do STACK's
  frames draw in the workbench page?); TM3 09 02 has none.

- Workbench differs from STACK (2026-11-27), TM1 11 04 Schieber, PRT `alpha2` (answer test `GT`, SAns `alpha`, TAns
  `S_alpha0`, numerical input): test 2 with `S_alpha0 = dispsf(-alpha0,4)` gives `alpha2-1-F` in the Workbench (Maxima),
  but `ATGT_true`/`alpha2-1-T` in STACK (API, also with the typed answer -80). Probably the Workbench passes the
  `dispsf(...)` object of the test input to `GT` without evaluating it to a number. The test expects STACK's result.
  Also: STACK has only `GT`/`GTE`, no `LT` - a "less than" check needs SAns and TAns swapped (looks wrong in the
  editor but is right); a hint in the test help could explain that.
- Editor bug (2026-11-26): CodeMirror message "Mode castext failed to advance stream." in TM3 10 03i. Cause in
  `castextMode()` (editor.js), JavaScript part of a [[jsxgraph]] block: `end = indexOf("[[")` and `backUp` to `end`; when a
  JS token starts right at a `[[` that is no block (here `board.create('circle', [[0,0], XY(b.p2)], ...)`), the token is
  backed up to its own start and the stream does not advance. Fix: when `end === stream.pos`, consume one character
  (or treat only `[[/jsxgraph]]` and `[[include ...]]` as stops). Test case: a jsxgraph block with `[[0,0]` in the JS.
- DONE 2026-12-14 (stack_question.order_code(), tests/test_ordergreat.py). `ordergreat`/`orderless` in question variables (2026-12-14; TM3 13 T03 Matrixform, `ordergreat(M_11, M_12, M_21,
  M_22, C_1, C_2)`): the workbench reports "ordergreat: reordering is not allowed." (statement error, line given as 5
  for line 4) and then displays the equations in Maxima's default order (`-10 C_2 k - 2 C_1 k + C_1 = 0`). Maxima allows
  only one ordergreat per session without `unorder()`; the workbench reuses its session. STACK itself accepts it: the
  security map marks ordergreat/orderless as `blockexternal`, and keyval.class.php moves such statements out of the
  main block ("We must have ordergreat/orderless outside the main block"). Fix: emulate this - run `unorder()` before
  each evaluation and the blockexternal statements first, once per variant. Check the line number too.
- Validation does not enforce the input options (2026-12-14): `forbidfloat=1` is ignored - in TM1 13 04b the Check
  accepted `4.899` for `S_L` as valid, STACK rejects it. Forbidden/allowed words are checked since 2026-11-18 (above);
  still, on 2026-12-03 a test input with `log` (forbidden) passed in the workbench test run of TM3 11 T03 - check whether
  test inputs go through the same validation. Then the remaining input options (forbidfloat, requirelowestterms,
  checkanswertype, ...), so that the workbench marks an answer invalid exactly when STACK does.
- Survey hang (Martin, 2026-12-07): the survey of the open question did not finish after more than 3 min; the whole
  server stopped answering (even static pages and `/api/q/progress`), and the stop button in the survey stayed greyed
  out. After a restart the same survey finished in a few seconds, so the question was not the cause - probably a hung
  Maxima session (see the earlier items on dead Maxima sessions / Maxima 5.48.1). To do: make the survey cancellable,
  a timeout per variant that kills and restarts Maxima, and keep the server responsive while a survey runs.
- Markdown and backslashes (Martin, 2026-12-03; seen in TM1 12 01 Bandbremse, text was HTML `<p>` blocks with single
  backslashes but format markdown; `\(r={@r@}\,\mathrm{mm}\)` showed line breaks and stray commas in the preview).
  Martin prefers markdown (easier to edit). Three items:
  1. Preview: render markdown like Moodle. Moodle uses Michelf Markdown Extra, where only `\ ` * _ { } [ ] ( ) # + - . !`
     (and `:` `|`) are escapable; the workbench uses `marked` (CommonMark), where every ASCII punctuation is escapable,
     e.g. `\,` becomes `,` outside HTML blocks (tested 2026-12-03). So the preview can differ from Moodle. Verify the
     Moodle side once (which markdown library STACK/Moodle actually calls) before changing the renderer.
  2. Rule (extend `text.math-delimiters`): in markdown texts flag only backslashes that need protection by the list above:
     the delimiters `\(` `\)` (written `\\\(`), and inside math `\{` `\}` `\[` `\!` `\\` etc. Leave `\alpha`, `\mathrm`,
     `\,`, `\;` alone (Martin: triple backslashes are only needed at the delimiters). Also flag HTML `<p>` blocks in
     markdown texts. Fix: convert `<p>` blocks to markdown paragraphs and protect exactly those backslashes.
  3. Hint: `{@x@}\,\mathrm{...}` written by hand is a candidate for `disp_units()` (see Feedback functions); needs `x`
     defined with units, so no automatic fix.
- Monospace font in student input fields (Martin, 2026-11-26), to tell l, I and 1 apart. Decision: per question, not in the
  Moodle theme (a theme setting would have to be repeated after every Moodle update). Backticks around `[[input:...]]`
  in Markdown are not the way (format-dependent, was tried in TM3 10 03i and removed again). Plan: a Workbench rule with
  a fix that inserts one `<style>` block into the question text, usable in bulk edits. Points to settle first:
  - Scope the selector narrowly to the student answer fields of this question (e.g. `.que.stack .formulation
    input.algebraic`), never generic `input`: an earlier broad change made the PRT node grading fields in the question
    editor too narrow to read.
  - Monospace characters are wider: check whether `boxsize` must grow (or set `width` in `ch`), and leave other fields alone.
  - Test first whether Moodle's HTML filtering keeps a `<style>` block in the question text (Markdown and HTML format).
  - Rule key e.g. `layout.input-font`, wiki entry with the snippet.

### Feedback functions (from earlier sessions, still open)

- DONE 2026-12-14 (fb_value.mac, wiki fb_floats_matrix(), tests in test_fb_matrix.mac; fb_floats: no general hint any
  more, model answer 0 -> unexpected variables, answer 0 -> no unit message). 13 04a stays as it is (Martin, 2026-12-14: questions already uploaded).
  New function `fb_floats_matrix(S, T, tol, [labels])` -> `[txt, ok]` (Martin, 2026-12-14; trigger: TM1 13 04a Koordinaten
  ablesen). Component-wise `fb_floats()` with the "x-Komponente: ..." prefix like `fb_unit_matrix()`/`fb_vars_matrix()`
  (reuse `fb_matrix_shape()`, `fb_matrix_label()`), so that vector answers get term marking, missing-term hints, blurred
  deviations and the `fb_dims` unit check. Background: `fb_vars_matrix(S, T, [])` as used in 13 04a only reports missing
  variables: with `[]` as variable list the term check is off (`-a` for `a`, `2*c_1` for `c_1` give no message), and
  `fb_vars()` deliberately says nothing when the teacher component is 0 ("say nothing if tans is free of vars and zero"),
  so `b_1` where 0 belongs is not reported. Test cases from 13 04a (fb_dims: a, b_1, b_2, c_1, c_2 = "m"): -a vs a,
  b_1 vs b_1+b_2, 2*c_1 vs c_1, b_1 vs 0, c_2 vs c_1, 0 vs a. Check whether `fb_floats` reports the extra term in a
  zero component. Then switch 13 04a to `[txt, ok]: fb_floats_matrix(S_rC, rC, 0)` etc. Possibly an option for `fb_vars()`
  to report extra variables also when the teacher answer is 0. Note: the older cloud workbench copy rendered the fb_*
  message strings only in fragments, so test in the current workbench.
- `fb_floats()`: a wrong sign of the whole answer (Martin, 2026-12-14; seen in TM1 13 04a, `-b_2-b_1` for `b_1+b_2`)
  gives every coefficient underlined as "-1" with "Marked number -1: Check the sign." once per summand - right, but
  long-winded. Proposal: if the answer is exactly the negative of the model answer (all summands paired, every number
  with the opposite sign within tol), one message "Check the sign." without the evaluated form and the marking. Also
  `-a` for `a` shows "Evaluated, your answer is -<u>1</u>·a", which can then go as well.
- `fb_floats()`: reciprocal of the whole answer (Martin, 2026-12-14; seen in TM3 13 02 Beam with 2 masses, PRT q,
  test 2): `1/q` for `q = 1/(7*alpha^2*m^2)` gives no text at all, so the student only sees the generic "Falsche
  Antwort". Proposal, analogous to the whole-answer sign check above: if S*T simplifies to 1 (or S/T is free of
  variables and S*T = 1 within tol), one message "Pruefen Sie, ob Sie den Kehrwert gebildet haben." Possibly the same
  for a single factor on the wrong side of the fraction bar. Test cases: S=1/q vs q; S=-p vs p (sign); S=q*alpha.
- `fb_unit()` and exact / zero values (Martin, 2026-12-03; seen in TM1 12 01 Bandbremse, to be refined in the workbench chat):
  1. Exact values: `FB: (l1+l2)/l1*P/cos(a2_rad)` stays symbolic; a test input `FB*N` then gives "Unerwartete Basiseinheit
     m*(11200*kg*m/(23*sin(%pi/12)*s^2) - ...)", because `stack_units_nums()`/`stack_units_units()` split the expression
     before the numbers are floated, and factors like `cos(%pi/12)` or `%e^...` end up in the unit part. Proposal: apply
     `float()` to both arguments before splitting. `float(stackunits(0,N))` keeps the unit (`stackunits(0.0,N)`).
     Test case: `FB: 1100/cos(%pi/12)` against `FB*N`. (In the question itself: `FB: float(...)`, `FA: float(...)`.)
  2. Zero: Maxima simplifies `0*N` to `0` before `fb_unit()` sees it. A teacher answer `0*N` therefore has no unit, and a
     student answer with unit ("0 N", "3 N") gets "Unerwartete Basiseinheit kg*m/s^2". Write `stackunits(0, N)` instead
     (then: 0 N -> no message, other values -> "betragsmaessig zu gross"). Document in wiki and skill; check whether
     `fb_unit()` can catch a unitless 0 teacher answer more gracefully. Open: does STACK simplify a test input `0*N` to `0`?
  Note: the workbench (cloud copy, older) showed only fragments of the fb_unit strings (e.g. "50" instead of the full
  sentence) - check whether the current workbench renders fb_lang strings fully.
- New function `disp_units(ex, [unit])` (Martin, 2026-12-03): display of a quantity defined as a product
  (`A1: 3*cm`) as `stackunits(n, u)`, so that STACK sets `3\,\mathrm{cm}`; a plain product shows as `3 \mathrm{c}\mathrm{m}`
  without a gap (question option multiplication sign "none", checked in Moodle). Optional 2nd argument: display in
  that unit (`disp_units(A1, mm)`, via `stack_unit_si_to_si_base`). Numbers that are whole after conversion show without
  decimals. Prototype in the question variables of TM3 11 01 (works in Workbench and STACK API); to do: move into
  `fb_value.mac` (or its own file), wiki page, check a pure number (prototype shows `3,0`), then remove the local
  definition from TM3 11 01. Possibly a Workbench rule that finds `{@x@}` in question texts where `x` carries units.

- `fb_unit()`: the check uses `real_numberp()`, which exists only with the STACK library. Offline without it, the check falls through. This is harmless in STACK.
- `fb_coeffs()`: the convention "description without a trailing space" is to be documented on its own wiki page `fb_coeffs()`.
- `fb_name()`:
  - With several loads, only the first one is checked.
  - No `<br>` at the start.
  - A space before `\)`.
  - The optional 4th argument is undocumented.
- `fb_spline()`: will be reformatted anyway (GitHub issue).
- `contact`:
  - Done (code and wiki page `contact`): the grey cross is shown only while the referenced object is deactivated.
  - Not decided: the extent of the grid-snap suppression.
  - Update the wiki pages for `fb_contact()` and `"contact"` (list references for several reference objects).
- Crosshair setup: unify by bulk edit (course backup, see Workbench).

### Questions

- TM3 01 T04: decide whether the origin-margin fix of T03 should be applied as well.
- "Walze über Stufe" (minimum pulling force over a step): design phase, no code yet.
