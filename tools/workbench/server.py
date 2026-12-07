"""
meclib workbench server - local helper for the pages in tools/workbench/.

Python standard library only, no installation needed. Start with
    python server.py            (or double-click start_workbench.bat on Windows)
then open http://localhost:8765/ (the browser is opened automatically unless
--no-browser is given).

Why a server at all: GitHub serves raw files (raw.githubusercontent.com) as
text/plain with "X-Content-Type-Options: nosniff", so a browser refuses to run
meclib.js loaded from there with a <script> tag, and CDN mirrors cache branch
files for hours. This server fetches the requested meclib.js version itself
(local working copy, or a GitHub branch, always fresh) and hands it to the page
as text. It also proxies a few whitelisted GitHub files with the correct
content type (e.g. the JSXGraph copy bundled with STACK). Later steps will add
Maxima evaluation (question and feedback variables) to the same server.

Endpoints
  GET /                     index.html
  GET /<file>               static files from this folder
  GET /vendor/<path>        static files from ./vendor/ (local copies of the CDN libraries for
                            offline use, written by fetch_vendor.py; not in the repo)
  GET /api/config           merged configuration (see workbench_config.json)
  POST /api/stack           {id} the STACK version (config/stack/<id>/: Maxima library, security
                            map; kept in .cache/workbench_state.json); closes the sessions
  GET /logos/<file>         logos (svg, png) from vendor/logos/ of the repository
  POST /api/maxima          {path} the Maxima version of the sessions (one of maxima_list in
                            /api/config, kept in .cache/workbench_state.json); closes the sessions
  GET /api/meclib?src=X     meclib.js as text, X = local | dev | main
  GET /proxy?url=U          whitelisted URL, cached in ./.cache/, served with
                            a content type derived from the file extension
  GET /api/cases            list of test scenes in tests/scenes/ (repository root)
  GET /api/cases/<name>     one scene (tests/scenes/<name>.json)
  POST /api/cases/<name>    write a scene (whole file, formatted by dump_scene()) and
                            regenerate Maxima/tests/fixtures/scenes.mac
  GET /api/mtests           the offline Maxima tests (Maxima/tests/test_*.mac) as data: groups,
                            files with their cases (label, line, call, expected result, setup),
                            read from the files without running Maxima (mtests.py)
  GET /api/mtests/tex?file=&sep= sans and tans of the answer-feedback cases of a test file, typeset
                            as the validation shows them: {"<n>": [sans, tans]} (Maxima, no test run);
                            sep "," for the decimal comma
  POST /api/mtests/run      {file, sep} runs one test file in Maxima (meclib files fresh from the working
                            copy) -> {cases: {n: {pass, ok, de, en, value, expect, obj, names, err,
                            point}}, passed, failed, sep, points, seconds, maxima}; sep "," runs with the
                            decimal comma (texts compared after {,} -> ., point: a number with a
                            decimal point left in the text)
  GET /api/usage            which Maxima test files use which scene/case
                            (scene_obj/scene_names/scene_init calls in
                            Maxima/tests/test_*.mac)
  Question files (Moodle XML in the user's folders, see qfile.py):
  GET  /api/snippets        text snippets (templates/snippets/*.txt): [{name, text}]
  GET  /api/q/folders       question folders (configured, added in the page, inbox) with
                            their XML files, and the recently opened files
  POST /api/q/folders       {add: path} or {remove: path}
  POST /api/q/open          {path} -> {path, rev, questions}
  POST /api/q/question      {path, index} -> editable fields of a STACK question, rev
  POST /api/q/rev           {path} -> {rev} of the file on disk (null if it is gone)
  POST /api/q/save          {path, index, rev, changes, backup} -> {rev, changed}; 409 if
                            the file changed on disk since rev
  POST /api/q/eval          {path, index, seed, src} -> question variables, model answers and
                            rendered texts, evaluated with STACK's Maxima library
  POST /api/q/rename        {path, index, rev, old, new, kind?, backup} -> a variable, input or PRT
                            renamed everywhere (qfile.rename_op); {ambiguous: kinds} if old names a
                            PRT and also an input or variable
  POST /api/q/testrun       {path, index, src, seeds, testcases, progress} -> the question tests on
                            these variants, one run of the question variables per variant;
                            GET /api/q/progress?token=<progress>&after=n gives the tests done so far
  POST /api/q/check         like eval, plus {answers: {input: raw text}} -> "check": validation of the
                            answers and the PRT results (score, penalty, answer notes, feedback)
                            optional test_exprs {input: CAS expression}: test mode, these inputs get
                            the value of the expression (evaluated with the question variables)
  POST /api/q/new           {folder, filename, name} new file with a question from the template,
                            or {path, rev, name} appended to an existing file; optional
                            questionvariables, questiontext
  POST /api/q/duplicate     {path, index, rev} copy of a question, right after it
  POST /api/q/cancel        {token} stop the test run with this progress token before its next test
  POST /api/q/variants: also start (first seed of the survey, default 1)
  POST /api/q/teststatus    {path, index} stored results of the question tests ({tests: {testcase:
                            {m: {seed: passed}, a: {...}, current, date}}}); .../save with
                            results: {testcase: {m, a}} stores those of a run
  POST /api/q/stacktest     {path, index, seed, src, lang, testcases} question tests run by STACK
                            itself (STACK API, /test) on this variant
  POST /api/q/stackcheck    {path, index, seed, src, lang, answers, inputs} Check of the preview in
                            STACK itself (STACK API: grade, validate per input), STACK's HTML
  POST /api/q/stackgrade    {path, index, seed, src, lang, runs: [{testcase, answers}]} answers of
                            question tests graded by STACK itself (STACK API in Docker, stackapi.py)
  GET  /api/stackapi/status the STACK API: built, running, versions
  GET  /api/git/status?path=P  the gitsync repository of the question file P (gitsync_wb.py): Moodle
                            course and bank, state of its questions, uncommitted changes; current: P
  GET  /api/git/job         the running (or last) gitsync run: state, output, prompt
  POST /api/git/commit      {path, message} commits all changes of the repository of path
  POST /api/git/run         {path, action: import | export} starts gitsync's import into / export
                            from Moodle (refused with uncommitted changes or while a run is going)
  POST /api/git/answer      {go_on} answers the run's "Abort? y/n" question; /api/git/stop stops it
  POST /api/q/qtest         {path, index, rev, op: add | replace | delete | describe, testcase?,
                            description?, inputs?, expected?} STACK question tests (<qtest>); eval
                            returns the tests with the values of their inputs ("qtests")
  POST /api/q/input         {path, index, rev, op: "add", name, kind, tans?, tol?} new input S_<name>
                            with PRT <name> (qfile.INPUT_KINDS), or {op: "delete", input, prt?}
                            -> {rev, fields}
  POST /api/q/scene         {path, index, rev, block, to: "static" | "interactive", dry?} [[jsxgraph]] block
                            number block of the question text made static (bound inputs deleted) or
                            interactive (hidden inputs objects, names added) -> {plan} (dry) or {rev, plan, fields}
  POST /api/q/states        {paths} -> {states: {path: review state}}: per file the worst review state of
                            its STACK questions and the tests left to do (folder tree colours; cached)
  POST /api/q/review        {path, index} -> {rev, findings}: the review rules (rules.py) for a question
  POST /api/q/review-apply  {path, index, rev, apply: [keys], reject: [keys]} -> fixes applied, rejected
                            findings recorded in the question description -> {rev, applied, fields, findings}
  POST /api/q/saveas        {path, index, folder, filename} one question into a new file
  POST /api/q/upload        a dropped XML file (body; headers X-File-Name, X-Folder) -> copied
                            into that folder
  POST /api/q/split         {path, only_new} -> one file per STACK question, in <folder>/<file name>/;
                            existing files are never overwritten ({existing, new} without only_new)
  POST /api/pick-folder     {title, initial} -> {path} chosen in the system's folder dialog
                            ("" if cancelled), shown by a separate Python process (tkinter)
  POST /api/shutdown        stops this server (used by the next start to replace it)

Every POST must carry the header "X-Workbench: 1". Browsers only send such a header from
the workbench's own pages (other web sites would need a CORS preflight, which this server
does not answer), so no other site can write files through the workbench.
"""

import argparse
import os
import subprocess
import hashlib
import html
import json
import mimetypes
import re
import shutil
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import xml.etree.ElementTree as ET
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
CACHE = HERE / ".cache"
VENDOR = HERE / "vendor"        # local copies of the CDN libraries (fetch_vendor.py), not committed
CASES = REPO / "tests" / "scenes"
MAXIMA_TESTS = REPO / "Maxima" / "tests"
SCENE_NAME = re.compile(r"^[A-Za-z0-9_-]+$")
CASE_ID = re.compile(r"^[A-Za-z0-9_-]+$")
USAGE_CALL = re.compile(r'\bscene_(obj|names|init)\(\s*"([^"]+)"(?:\s*,\s*"([^"]+)")?')

sys.path.insert(0, str(HERE))
import scenes_to_maxima  # noqa: E402  (fixture generator, same folder)
import mtests  # noqa: E402
import stackapi  # noqa: E402
import gitsync_wb  # noqa: E402
import stack_question  # noqa: E402
import qfile  # noqa: E402
import rules  # noqa: E402
import history  # noqa: E402
from maxima_session import MaximaSession, MaximaError, list_maxima, stack_versions, maxima_version, PLOT_DIR  # noqa: E402

INBOX = CACHE / "questions"      # copies of files dropped onto the page
STATE = qfile.State(CACHE / "workbench_state.json")
LOGOS = REPO / "vendor" / "logos"


class SessionPool:
    """One Maxima session per (question, source); at most MAX sessions, least recently used
    ones are closed. A session keeps its state, so re-evaluating a question only needs the
    names it assigned before to be killed.

    One more session is kept started in the background (the spare, for the chosen Maxima and
    STACK version): a question evaluated for the first time takes it instead of waiting for
    Maxima to start and load STACK's library (several seconds), and the next spare starts."""
    MAX = 3

    def __init__(self):
        self.lock = threading.Lock()
        self.sessions = {}   # key -> [session, last_used, names, kinds of runs done ("eval", "check")]
        self.spare = None    # [session, (maxima, stack)], ready to use
        self.spare_starting = None   # (maxima, stack) of the spare being started

    def get(self, key, maxima, stack=None):
        sig = (maxima or None, stack)
        session = None
        with self.lock:
            entry = self.sessions.get(key)
            if entry and entry[0].alive():
                entry[1] = time.time()
                return entry
            if entry:
                del self.sessions[key]
            while len(self.sessions) >= self.MAX:
                oldest = min(self.sessions, key=lambda k: self.sessions[k][1])
                self.sessions.pop(oldest)[0].close()
            if self.spare and self.spare[1] == sig and self.spare[0].alive():
                session, self.spare = self.spare[0], None
                session.from_spare = True
        if session is None:
            session = MaximaSession(maxima or None, stack=stack)
        entry = [session, time.time(), [], set()]
        with self.lock:
            self.sessions[key] = entry
        self.prepare(maxima, stack)
        return entry

    def drop(self, key, entry):
        """Takes a session out of the pool and closes it (after a Maxima error of one of its runs), so
        that the next run of the question starts a new one; a newer session under the key is kept."""
        with self.lock:
            if self.sessions.get(key) is entry:
                del self.sessions[key]
        try:
            entry[0].close()
        except Exception:
            pass

    def prepare(self, maxima, stack=None):
        """Starts the spare in the background, unless there is one for these versions."""
        sig = (maxima or None, stack)
        with self.lock:
            if (self.spare and self.spare[1] == sig and self.spare[0].alive()) or self.spare_starting == sig:
                return
            old, self.spare = self.spare, None
            self.spare_starting = sig
        if old:
            old[0].close()

        def run():
            try:
                session = MaximaSession(maxima or None, stack=stack)
            except Exception:          # (Maxima missing etc.: reported when a question is evaluated)
                session = None
            with self.lock:
                if self.spare_starting == sig:
                    self.spare_starting = None
                    if session:
                        self.spare, session = [session, sig], None
            if session:                # versions changed meanwhile
                session.close()
        threading.Thread(target=run, daemon=True).start()

    def close_all(self):
        with self.lock:
            for entry in self.sessions.values():
                entry[0].close()
            self.sessions.clear()
            spare, self.spare, self.spare_starting = self.spare, None, None
        if spare:
            spare[0].close()


POOL = SessionPool()

# what the last evaluation or check is doing, for the page's sign of life while it waits
# (GET /api/q/progress): {"busy": bool, "phase": text, "since": time of the start}; a test run
# (POST /api/q/testrun with a progress token) adds the result of each test as it is done, so that
# the page colours the matrix while the run goes on
PROGRESS = {"busy": False, "phase": "", "since": 0.0, "token": None, "results": []}
# tokens of test runs the page has stopped (button "Stop", POST /api/q/cancel)
CANCELLED = set()


def progress_start_tests(token):
    """A test run begins: its results so far are none; token: the page's id of the run."""
    PROGRESS.update(token=token, results=[])
    CANCELLED.discard(token)


def cancel_run(token):
    """The page stops the test run with this token: it ends before its next test."""
    if token:
        CANCELLED.add(token)


def run_cancelled(token):
    return bool(token) and token in CANCELLED


def progress_add_test(seed, testcase, check, error):
    """One test of a test run is done."""
    PROGRESS["results"].append({"seed": seed, "testcase": testcase, "check": check, "error": error})


def progress_reply(query):
    """GET /api/q/progress[?token=..&after=n]: busy, phase, seconds; with the token of the running
    test run also the results of its tests from number n on (results) and their count (count)."""
    out = {"busy": PROGRESS["busy"], "phase": PROGRESS["phase"],
           "seconds": round(time.time() - PROGRESS["since"], 1) if PROGRESS["busy"] else 0}
    token = (query.get("token") or [None])[0]
    if token and token == PROGRESS["token"]:
        try:
            after = max(0, int((query.get("after") or ["0"])[0]))
        except ValueError:
            after = 0
        res = list(PROGRESS["results"])
        out.update(results=res[after:], count=len(res))
    return out


def api_includes(q, src, cfg):
    """The meclib includes of a question for the STACK API, following the source selector (local
    working copy: the includes container of the API)."""
    def include(m):
        path = m.group(2)
        if src == "local" and path.startswith("Maxima/"):
            return stackapi.INCLUDE_BASE + path[len("Maxima/"):]
        if src in cfg["branches"]:
            return "https://raw.githubusercontent.com/mkraska/meclib/%s/%s" % (cfg["branches"][src], path)
        return m.group(0)
    return re.sub(r"https://raw\.githubusercontent\.com/mkraska/meclib/([^/\s\"]+)/([^\s\"<]+)", include, q)


def plain_text(html):
    """A message of STACK as plain text (tags such as its warning icon left out)."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", "", html or "")).strip()


def stack_test_question(q, seed, testcases, src, cfg, strip_lang=False):
    """The question (XML of one <question>) for the STACK API's /test route: the seed as its only
    deployed variant, only the question tests with these testcases (None: all), includes as in
    api_includes(). strip_lang: without the [[lang]] markers (their contents stay), for a question
    whose language warning makes the API refuse the tests (Moodle's bulk test only reports it)."""
    if strip_lang:
        q = re.sub(r"\[\[\s*/?\s*lang\b[^\]]*\]\]", "", q)
        # Moodle's multilang spans (<span class="multilang" lang="de">) name a language too: STACK's
        # check (stack_multilang::languages_used) finds it there; without lang attribute it is a plain
        # span (in the XML its < is &lt; or inside CDATA, both are covered)
        q = re.sub(r"(?:<|&lt;)span\b.*?(?:>|&gt;)", lambda m: re.sub(r'\s+lang=(?:"|&quot;)[A-Za-z0-9_-]+(?:"|&quot;)', "",
                   m.group(0)) if "multilang" in m.group(0) else m.group(0), q, flags=re.S)
    q = re.sub(r"[ \t]*<deployedseed>\s*\d+\s*</deployedseed>\r?\n?", "", q)
    q = q.replace("</question>", "<deployedseed>%d</deployedseed>\n</question>" % seed)
    if testcases is not None:
        keep = {str(t) for t in testcases}

        def qtest(m):
            tc = re.search(r"<testcase>\s*(\d+)\s*</testcase>", m.group(0))
            return m.group(0) if tc and tc.group(1) in keep else ""
        q = re.sub(r"[ \t]*<qtest>.*?</qtest>\r?\n?", qtest, q, flags=re.S)
    return api_includes(q, src, cfg)


def stack_test_outcomes(r, seed):
    """The reply of the STACK API's /test route for one seed: {testcase: {pass, reason}}; raises
    RuntimeError with STACK's message if the question or the variant could not be tested."""
    if r.get("isupgradeerror") or ("results" not in r and (r.get("message") or r.get("error"))):
        raise RuntimeError(plain_text(r.get("messages") or r.get("message") or r.get("error")) or "STACK could not test the question")
    res = (r.get("results") or {})
    one = res.get(str(seed)) if isinstance(res, dict) else None
    if one is None and isinstance(res, dict):
        one = res.get("noseed")
    if not one or one.get("outcomes") is None:
        raise RuntimeError(plain_text((one or {}).get("messages") or r.get("messages")) or "no results from STACK for variant %d" % seed)
    return {str(tc): {"pass": bool(o.get("passed")), "reason": o.get("reason") or ""}
            for tc, o in one["outcomes"].items()}


def survey_seeds(start, end, deployed):
    """Seeds of a survey of variants: start (default 1) .. end, at most 500, and the deployed seeds
    outside that range."""
    start = max(1, int(start or 1))
    end = min(max(start, int(end or 10)), start + 499)
    return list(range(start, end + 1)) + [s for s in deployed if not start <= s <= end]


def set_phase(phase):
    PROGRESS["phase"] = phase


def current_maxima(cfg=None):
    """The Maxima executable the sessions use: the one chosen in the page header (kept in the
    workbench state) if it is still installed, else the configured one, else the first found."""
    cfg = cfg or load_config()
    found = maxima_list(cfg)
    chosen = STATE.data.get("maxima")
    if chosen and any(p == chosen for _l, p in found):
        return chosen
    return cfg.get("maxima") or (found[0][1] if found else None)


_MAXIMA_LIST = []


def current_stack():
    """The STACK version (config/stack/<id>) the sessions load: the one chosen in the page header
    (kept in the workbench state) if it is still there, else the newest."""
    versions = stack_versions()
    chosen = STATE.data.get("stack")
    if chosen and any(v["id"] == chosen for v in versions):
        return chosen
    return versions[-1]["id"] if versions else None


def stack_info(cfg):
    """For /api/config: the STACK versions, the current one, a JSXGraph entry per version with a
    known bundled JSXGraph (loaded through the proxy from that release), and the logos."""
    versions = stack_versions()
    cfg["stack_list"] = versions
    cfg["stack_current"] = current_stack()
    bundled = {}            # first in the JSXGraph list, newest STACK first
    for v in reversed(versions):
        if v.get("jsxgraph"):
            key = "STACK %s bundled (JSXGraph %s)" % (v["release"], v["jsxgraph"])
            base = "proxy:https://raw.githubusercontent.com/maths/moodle-qtype_stack/v%s/corsscripts/" % v["release"]
            bundled[key] = {"js": base + "jsxgraphcore.min.js", "css": base + "jsxgraph.min.css"}
            v["jsxgraph_key"] = key
    cfg["jsxgraph"] = {**bundled, **{k: x for k, x in cfg.get("jsxgraph", {}).items() if k not in bundled}}
    # logos in vendor/logos/ of the repository, by the word in the file name
    cfg["logos"] = {}
    for p in sorted(LOGOS.glob("*")) if LOGOS.is_dir() else []:
        for kind in ("stack", "jsxgraph", "mathjax", "maxima"):
            if kind in p.name.lower() and p.suffix.lower() in (".svg", ".png"):
                cfg["logos"].setdefault(kind, "/logos/" + p.name)
    cfg["maxima_versions"] = {path: maxima_version(path) for _l, path in cfg.get("maxima_list", [])}
    return cfg


def maxima_list(cfg=None, refresh=False):
    """[[label, path]] of the Maxima installations (searched once per server run)."""
    if refresh or not _MAXIMA_LIST:
        _MAXIMA_LIST[:] = list_maxima((cfg or load_config()).get("maxima") or None)
    return _MAXIMA_LIST


def question_folders(cfg):
    """[(path, source)]: configured folders, folders added in the page, the inbox."""
    out, seen = [], set()
    for d, source in ([(d, "config") for d in cfg.get("question_dirs", []) if d] +
                      [(d, "added") for d in STATE.data["folders"]] + [(str(INBOX), "inbox")]):
        p = Path(d).expanduser()
        key = str(p.resolve()) if p.exists() else str(p)
        if key not in seen:
            seen.add(key)
            out.append((p, source))
    return out


def allowed_path(cfg, path, must_exist=True):
    """The resolved path if it lies in one of the question folders, else ValueError."""
    target = Path(path).expanduser().resolve()
    for folder, _ in question_folders(cfg):
        if folder.exists() and folder.resolve() in target.parents:
            if must_exist and not target.is_file():
                raise ValueError("file not found: %s" % target)
            if target.suffix.lower() != ".xml":
                raise ValueError("only .xml files")
            return target
    raise ValueError("not in a question folder: %s" % target)


def target_folder(cfg, folder):
    """Folder for a new file: a question folder or a folder inside one; any other existing
    folder (chosen in the folder dialog) is added to the question folders."""
    try:
        return allowed_path(cfg, Path(folder) / "x.xml", must_exist=False).parent
    except ValueError:
        STATE.add_folder(str(folder))
        return allowed_path(cfg, Path(folder) / "x.xml", must_exist=False).parent


def unique_path(folder, filename):
    target = Path(folder) / filename
    n = 2
    while target.exists():
        target = Path(folder) / ("%s (%d)%s" % (Path(filename).stem, n, Path(filename).suffix))
        n += 1
    return target


GRAPHIC_EXT = ".graphic.json"


def graphic_path(cfg, path, must_exist=True, ext=GRAPHIC_EXT):
    """The resolved path of a graphic file (*.graphic.json, or with ext=".png" its image) in one
    of the question folders, else ValueError."""
    target = Path(path).expanduser().resolve()
    if not target.name.lower().endswith(ext):
        raise ValueError("only %s files" % ext)
    for folder, _ in question_folders(cfg):
        if folder.exists() and folder.resolve() in target.parents:
            if must_exist and not target.is_file():
                raise ValueError("file not found: %s" % target)
            return target
    raise ValueError("not in a question folder: %s" % target)


def graphic_listing(cfg):
    """[{folder, files: [{path, name}]}]: the graphic files in the question folders."""
    out = []
    for folder, _source in question_folders(cfg):
        if not folder.is_dir():
            continue
        files = []
        for p in sorted(folder.rglob("*" + GRAPHIC_EXT)):
            rel = p.relative_to(folder)
            if any(part.startswith(".") for part in rel.parts):
                continue
            files.append({"path": str(p.resolve()), "name": str(rel).replace("\\", "/")[:-len(GRAPHIC_EXT)]})
        if files:
            out.append({"folder": str(folder.resolve()), "files": files})
    return out


def check_graphic(g):
    """Error text if g is not a graphic (a scene without cases, plus an optional start state)."""
    if not isinstance(g, dict):
        return "a graphic is a JSON object"
    if not isinstance(g.get("initdata"), list):
        return "initdata must be a list"
    if "state" in g and not isinstance(g["state"], list):
        return "state must be a list"
    if g.get("decsep", ".") not in (".", ","):
        return "decsep must be '.' or ','"
    for key in ("title", "notes", "block"):
        if key in g and not isinstance(g[key], str):
            return key + " must be a string"
    return ""


# runs in the Graphic page of a headless browser: draws a graphic as the page shows it, without
# the version text of meclib and without the border of the board; returns the size of the frame
PNG_DRAW = """async ([init, state, block, decsep, src, jsx, mathjax]) => {
  const box = document.createElement("div");
  Object.assign(box.style, {position: "fixed", left: "0px", top: "0px", zIndex: 9999, background: "#fff"});
  document.body.appendChild(box);
  const blk = block.replace("[[/jsxgraph]]", `document.getElementById(divid).style.border = "none";
for (const o of [...board.objectsList]) if (o.elType === "text" && /Meclib|JXG/.test(String(o.plaintext || o.htmlStr || ""))) board.removeObject(o);
[[/jsxgraph]]`);
  const meclib = await F.loadMeclib(src, true);
  const jsxKey = config.jsxgraph[jsx] ? jsx : Object.keys(config.jsxgraph)[0];
  const mathjaxKey = config.mathjax[mathjax] ? mathjax : Object.keys(config.mathjax)[0];
  const handle = F.run({ container: box, config, jsxKey, mathjaxKey, meclibSource: meclib.text,
    initText: init, blockText: blk, decsep, startState: state });
  const res = await handle.done;
  const fr = box.querySelector("iframe");
  fr.style.border = "none";
  const r = fr.getBoundingClientRect();
  return { errors: res.errors, finished: res.finished, x: r.left, y: r.top,
           w: parseFloat(fr.style.width), h: parseFloat(fr.style.height) };
}"""
PNG_LOCK = threading.Lock()


def render_png(port, req):
    """PNG (bytes) of a graphic, drawn by the workbench page in headless Chromium (Playwright),
    at twice the resolution; the 3 px meclib adds to the frame are cut off."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise ValueError("PNG export needs Playwright: pip install playwright; python -m playwright install chromium")
    args = [req.get("init", ""), req.get("state", ""), req.get("block", ""), req.get("decsep", "."),
            req.get("src", "local"), req.get("jsx", ""), req.get("mathjax", "")]
    with PNG_LOCK, sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as err:
            raise ValueError("PNG export: Chromium for Playwright not available (python -m playwright install chromium): %s"
                             % str(err).splitlines()[0])
        try:
            page = browser.new_context(viewport={"width": 2400, "height": 1800}, device_scale_factor=2).new_page()
            page.goto("http://127.0.0.1:%d/index.html" % port)
            page.wait_for_function("typeof F !== 'undefined' && config !== null", timeout=30000)
            res = page.evaluate(PNG_DRAW, args)
            if res["errors"]:
                raise ValueError("rendering failed: " + "; ".join(res["errors"]))
            if not res["finished"]:
                raise ValueError("meclib did not finish its initialisation")
            page.wait_for_timeout(500)          # MathJax of the labels
            return page.screenshot(clip={"x": res["x"], "y": res["y"],
                                         "width": max(res["w"] - 3, 1), "height": max(res["h"] - 3, 1)})
        except ValueError:
            raise
        except Exception as err:   # Playwright's own errors (timeouts, browser not installed)
            raise ValueError("PNG export: %s" % str(err).splitlines()[0])
        finally:
            browser.close()


def load_config():
    """workbench_config.json, overridden key by key by workbench_config.local.json if present
    (the local file is meant for per-machine settings and is not committed)."""
    cfg = json.loads((HERE / "workbench_config.json").read_text(encoding="utf-8"))
    local = HERE / "workbench_config.local.json"
    if local.exists():
        for key, value in json.loads(local.read_text(encoding="utf-8")).items():
            if isinstance(value, dict) and isinstance(cfg.get(key), dict):
                cfg[key] = {**cfg[key], **value}
            else:
                cfg[key] = value
    return cfg


CDN_NPM = re.compile(r"^https://cdn\.jsdelivr\.net/npm/((?:@[\w.-]+/)?[\w.-]+@\d+\.\d+\.\d+)/([^?#]*)(.*)$")


def vendorize(url):
    """The local copy of a CDN URL (vendor/npm/<package>@<version>/..., see fetch_vendor.py) if it
    exists, otherwise the URL itself."""
    m = CDN_NPM.match(url) if isinstance(url, str) else None
    if not m:
        return url
    pkg, path, rest = m.groups()
    local = VENDOR / "npm" / pkg / path
    if (local.is_dir() if path.endswith("/") or not path else local.is_file()):
        return "/vendor/npm/%s/%s%s" % (pkg, path, rest)
    return url


def local_libraries(cfg):
    """For /api/config: CDN URLs replaced by their local copies where present (same entries)."""
    for key in ("jsxgraph", "mathjax"):
        for name, entry in list((cfg.get(key) or {}).items()):
            cfg[key][name] = ({k: vendorize(v) for k, v in entry.items()} if isinstance(entry, dict)
                              else vendorize(entry))
    for key in ("markdown", "codemirror"):
        if cfg.get(key):
            cfg[key] = vendorize(cfg[key])
    return cfg


def offline_copy(cache, fetch_it, what):
    """Fetches (fetch_it() -> bytes), keeps a copy in cache; without a connection the copy of the
    last successful fetch. Returns (data, None) or (data, note about the old copy); raises if
    there is neither."""
    try:
        data = fetch_it()
    except (OSError, urllib.error.URLError) as err:
        if not cache.exists():
            raise
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(cache.stat().st_mtime))
        return cache.read_bytes(), "%s: GitHub not reachable (%s) - using the copy from %s" % (what, err, when)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(data)
    return data, None


def git_branch():
    """Name of the branch checked out in the local working copy (read from .git/HEAD)."""
    try:
        head = (REPO / ".git" / "HEAD").read_text(encoding="utf-8").strip()
        return head.split("/")[-1] if head.startswith("ref:") else head[:8]
    except OSError:
        return None


def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "meclib-workbench",
                                               "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def dump_scene(scene):
    """Serializes a scene with a fixed key order and one meclib object per line, so that
    files stay readable and diffs in git show exactly which object of which case changed."""
    def objlist(lst, indent):
        if not isinstance(lst, list) or not lst:
            return json.dumps(lst, ensure_ascii=False)
        pad = " " * indent
        return "[\n" + ",\n".join(pad + "  " + json.dumps(o, ensure_ascii=False) for o in lst) + "\n" + pad + "]"

    def value(key, val, indent):
        if key in ("initdata", "state", "objects"):
            return objlist(val, indent)
        return json.dumps(val, ensure_ascii=False)

    def obj(d, order, indent):
        keys = [k for k in order if k in d] + sorted(k for k in d if k not in order)
        pad = " " * indent
        lines = []
        for k in keys:
            if k == "cases":
                items = ",\n".join(pad + "    " + obj(c, CASE_ORDER, indent + 4).lstrip() for c in d[k])
                lines.append(pad + '  "cases": [\n' + items + "\n" + pad + "  ]" if d[k] else pad + '  "cases": []')
            elif k == "expected" and isinstance(d[k], dict):
                lines.append(pad + '  "expected": ' + obj(d[k], ["names", "objects"], indent + 2).lstrip())
            else:
                lines.append(pad + "  " + json.dumps(k) + ": " + value(k, d[k], indent + 2))
        return pad + "{\n" + ",\n".join(lines) + "\n" + pad + "}"

    return obj(scene, SCENE_ORDER, 0) + "\n"


SCENE_ORDER = ["title", "notes", "decsep", "block", "initdata", "cases"]
CASE_ORDER = ["id", "label", "notes", "state", "expected", "recorded"]


def list_scenes():
    result = []
    for path in sorted(CASES.glob("*.json")):
        try:
            scene = json.loads(path.read_text(encoding="utf-8"))
            result.append({"file": path.stem, "title": scene.get("title", path.stem),
                           "notes": scene.get("notes", ""), "cases": len(scene.get("cases", []))})
        except (OSError, ValueError) as err:
            result.append({"file": path.stem, "title": path.stem, "error": str(err), "cases": 0})
    return result


def scene_usage():
    """{scene: {case_id or "": [test file names]}} from scene_* calls in the Maxima tests."""
    usage = {}
    for path in sorted(MAXIMA_TESTS.glob("test_*.mac")):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        for _kind, scene, case in USAGE_CALL.findall(text):
            files = usage.setdefault(scene, {}).setdefault(case or "", [])
            if path.name not in files:
                files.append(path.name)
    return usage


def check_scene(scene):
    """Validates a scene before writing; fills in missing case ids. Returns an error or None."""
    if not isinstance(scene, dict) or not isinstance(scene.get("initdata"), list) \
            or not isinstance(scene.get("cases"), list):
        return "a scene needs 'initdata' and 'cases' lists"
    seen = set()
    for number, case in enumerate(scene["cases"], start=1):
        if not isinstance(case, dict):
            return "case %d is not an object" % number
        cid = case.get("id") or str(number)
        if not CASE_ID.match(cid):
            return "case id %r: letters, digits, '_' and '-' only" % cid
        if cid in seen:
            return "case id %r is used twice" % cid
        seen.add(cid)
        case["id"] = cid
    return None


def regenerate_fixtures():
    problems = scenes_to_maxima.generate(CASES)
    for problem in problems:
        sys.stderr.write("fixtures: %s\n" % problem)
    return problems


# ---------------------------------------------------------------------- test status (Tests column)
# The results of the question tests per variant and engine (m: Maxima, a: STACK API), kept across
# question changes and restarts of the workbench in .cache/test_status.json: per file and question
# name, per test its results {seed: passed} and the fingerprint of the approval
# (rules.test_fingerprint). When the fingerprint changes, the results are not current: the page
# then ignores them as it ignores a stale approval (setting "approval lapses when the question
# changes"); a run of the new version starts the test's results over.
TESTSTATUS_FILE = CACHE / "test_status.json"
TESTSTATUS_LOCK = threading.Lock()
_teststatus = None


def _teststatus_data():
    global _teststatus
    if _teststatus is None:
        try:
            _teststatus = json.loads(TESTSTATUS_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _teststatus = {}
    return _teststatus


def _teststatus_key(target, block):
    m = re.search(r"<name>\s*<text>(.*?)</text>", block, re.S)
    return "%s::%s" % (target, (m.group(1).strip() if m else ""))


def test_status_load(target, block):
    """{testcase: {m: {seed: passed}, a: {...}, current, date}} of the tests that still exist."""
    with TESTSTATUS_LOCK:
        entry = _teststatus_data().get(_teststatus_key(target, block), {})
        out = {}
        for tc, st in entry.items():
            fp = rules.test_fingerprint(block, tc)
            if fp is not None:
                out[tc] = {"m": dict(st.get("m") or {}), "a": dict(st.get("a") or {}),
                           "current": fp == st.get("fp"), "date": st.get("date", "")}
        return out


def test_status_save(target, block, results):
    """Stores the results of a run, {testcase: {m: {seed: passed}, a: {...}}}: they replace the
    stored ones of the same cells; a test whose fingerprint changed starts over."""
    with TESTSTATUS_LOCK:
        data = _teststatus_data()
        key = _teststatus_key(target, block)
        entry = data.setdefault(key, {})
        for tc, res in (results or {}).items():
            tc = str(tc)
            fp = rules.test_fingerprint(block, tc)
            if fp is None:
                continue
            st = entry.get(tc)
            if not st or st.get("fp") != fp:
                st = entry[tc] = {"fp": fp, "m": {}, "a": {}}
            for eng in ("m", "a"):
                for seed, passed in (res.get(eng) or {}).items():
                    st[eng][str(seed)] = bool(passed)
            st["date"] = time.strftime("%Y-%m-%d %H:%M")
        for tc in [t for t in entry if rules.test_fingerprint(block, t) is None]:
            del entry[tc]                       # deleted tests
        if not entry:
            data.pop(key, None)
        TESTSTATUS_FILE.parent.mkdir(parents=True, exist_ok=True)
        TESTSTATUS_FILE.write_text(json.dumps(data, indent=1, sort_keys=True), encoding="utf-8")


# ---------------------------------------------------------------------- review states (folder tree)
# Per file the worst review state of its STACK questions (rules.review_state: findings per level
# without fix previews, and what the saved tests leave to do), for colouring the folder tree.
# Cached in .cache/review_states.json by file time and size and by the version of rules.py.
STATES_FILE = CACHE / "review_states.json"
STATES_LOCK = threading.Lock()
_states = None
LEVEL_RANK = {"ok": 0, "hint": 1, "recommended": 2, "required": 3}


def rules_version():
    return hashlib.sha1((HERE / "rules.py").read_bytes()).hexdigest()[:12]


def file_state(target):
    text, _rev = qfile.read_file(target)
    st = {"level": "ok", "counts": {"required": 0, "recommended": 0, "hint": 0}, "tests": [], "titles": [], "questions": 0}
    k = 0
    while True:
        try:
            a, b, qtype = qfile.question_span(text, k)
        except (ValueError, IndexError):
            break
        k += 1
        if qtype != "stack":
            continue
        q = rules.review_state(text[a:b])
        st["questions"] += 1
        if LEVEL_RANK[q["level"]] > LEVEL_RANK[st["level"]]:
            st["level"] = q["level"]
        for lv in st["counts"]:
            st["counts"][lv] += q["counts"][lv]
        st["tests"] += q["tests"]
        st["titles"] = list(dict.fromkeys(st["titles"] + q["titles"]))[:6]
    if not st["questions"]:
        st["level"] = None
    return st


def review_states(cfg, paths):
    global _states
    with STATES_LOCK:
        if _states is None:
            try:
                _states = json.loads(STATES_FILE.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                _states = {}
        ver, out, changed = rules_version(), {}, False
        for p in paths:
            try:
                target = allowed_path(cfg, p)
                stat = target.stat()
                sig = [stat.st_mtime_ns, stat.st_size, ver]
                c = _states.get(str(target))
                if not c or c.get("sig") != sig:
                    c = {"sig": sig, "state": file_state(target)}
                    _states[str(target)] = c
                    changed = True
                out[p] = c["state"]
            except Exception as err:          # unreadable file: no colour
                out[p] = {"level": None, "error": str(err)}
        if changed:
            try:
                STATES_FILE.parent.mkdir(parents=True, exist_ok=True)
                STATES_FILE.write_text(json.dumps(_states), encoding="utf-8")
            except OSError:
                pass
        return out


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(HERE), **kwargs)

    def log_message(self, fmt, *args):  # keep the console readable
        if not self.path.startswith(("/vendor/", "/proxy")):
            sys.stderr.write("%s %s\n" % (time.strftime("%H:%M:%S"), fmt % args))

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        # The graphic runs in a sandboxed frame (origin "null", as in STACK); fonts and other
        # resources it loads from this server need CORS permission.
        self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    def send_bytes(self, data, ctype, status=200, extra=None):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, obj, status=200):
        self.send_bytes(json.dumps(obj).encode("utf-8"), "application/json; charset=utf-8", status)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        if parsed.path == "/api/q/progress":
            return self.send_json(progress_reply(query))
        if parsed.path == "/api/git/status":
            return self.send_json(self.git_status(query.get("path", [""])[0]))
        if parsed.path == "/api/git/job":
            return self.send_json(gitsync_wb.job_view())
        if parsed.path == "/api/config":
            cfg = load_config()
            cfg["local_branch"] = git_branch()
            cfg["repo_path"] = str(REPO)
            cfg["maxima_list"] = maxima_list(cfg)
            cfg["maxima_current"] = current_maxima(cfg)
            return self.send_json(local_libraries(stack_info(cfg)))
        if parsed.path.startswith("/plots/"):      # plot() in castext (maxima_session.PLOT_DIR)
            name = urllib.parse.unquote(parsed.path[len("/plots/"):])
            p = PLOT_DIR / name
            if "/" in name or "\\" in name or not p.is_file() or p.suffix.lower() not in (".svg", ".png"):
                return self.send_error(404)
            return self.send_bytes(p.read_bytes(), "image/svg+xml" if p.suffix.lower() == ".svg" else "image/png")
        if parsed.path.startswith("/logos/"):
            name = urllib.parse.unquote(parsed.path[len("/logos/"):])
            p = LOGOS / name
            if "/" in name or "\\" in name or not p.is_file() or p.suffix.lower() not in (".svg", ".png"):
                return self.send_error(404)
            return self.send_bytes(p.read_bytes(), "image/svg+xml" if p.suffix.lower() == ".svg" else "image/png")
        if parsed.path == "/api/meclib":
            return self.serve_meclib(query.get("src", ["local"])[0])
        if parsed.path == "/proxy":
            return self.serve_proxy(query.get("url", [""])[0])
        if parsed.path == "/api/cases":
            return self.send_json(list_scenes())
        if parsed.path == "/api/usage":
            return self.send_json(scene_usage())
        if parsed.path == "/api/stackapi/status":
            return self.send_json(stackapi.status(current_stack()))
        if parsed.path == "/api/mtests":
            return self.send_json(mtests.listing(MAXIMA_TESTS))
        if parsed.path == "/api/mtests/tex":
            name = urllib.parse.parse_qs(parsed.query).get("file", [""])[0]
            path = MAXIMA_TESTS / name
            if not re.fullmatch(r"test_[A-Za-z0-9_]+\.mac", name) or not path.exists():
                return self.send_json({"error": "no test file " + name}, 404)
            sep = urllib.parse.parse_qs(parsed.query).get("sep", ["."])[0]
            code = mtests.tex_code(mtests.parse_file(path), stack_question.mstring, sep)
            out = {}
            if code:
                try:
                    session = POOL.get("mtests:tex", current_maxima(), current_stack())[0]
                    _stdout, results = session.run_with_results("\n".join(code))
                except (MaximaError, OSError) as err:
                    return self.send_json({"error": str(err)}, 500)
                for key, vals in results.items():
                    if not key.startswith("tex:"):
                        continue
                    _t, n, k = key.split(":")
                    out.setdefault(n, ["", ""])[int(k)] = vals[0]
            return self.send_json(out)
        if parsed.path == "/api/graphics":
            return self.send_json(graphic_listing(load_config()))
        if parsed.path == "/api/q/folders":
            return self.send_json(self.folder_listing())
        if parsed.path == "/api/snippets":
            out = []
            for p in sorted((HERE / "templates" / "snippets").glob("*.txt")):
                out.append({"name": re.sub(r"^\d+\s*", "", p.stem),
                            "text": p.read_text(encoding="utf-8").replace("\r\n", "\n")})
            return self.send_json(out)
        if parsed.path.startswith("/api/cases/"):
            name = urllib.parse.unquote(parsed.path[len("/api/cases/"):])
            if not SCENE_NAME.match(name):
                return self.send_json({"error": "invalid scene name"}, 400)
            path = CASES / (name + ".json")
            if not path.exists():
                return self.send_json({"error": "no scene " + name}, 404)
            return self.send_bytes(path.read_bytes(), "application/json; charset=utf-8")
        if parsed.path.startswith("/.") or "_config.local" in parsed.path or parsed.path.startswith("/templates"):
            return self.send_error(404)
        return super().do_GET()

    def read_body(self):
        length = int(self.headers.get("Content-Length", "0"))
        return self.rfile.read(length).decode("utf-8")

    def folder_listing(self):
        folders = []
        for path, source in question_folders(load_config()):
            files = []
            if path.is_dir():
                files = sorted(str(p.relative_to(path)).replace("\\", "/") for p in path.rglob("*.xml")
                               if not any(part.startswith(".") for part in p.relative_to(path).parts))
            gitstate = {}
            if path.is_dir():
                try:
                    gitstate = gitsync_wb.file_states(path)
                except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                    gitstate = {}
            folders.append({"path": str(path.resolve() if path.exists() else path), "source": source,
                            "exists": path.is_dir(), "files": files, "gitstate": gitstate})
        return {"folders": folders, "recent": STATE.data["recent"]}

    # ---------------------------------------------------------------- gitsync (gitsync_wb.py)
    def git_repo(self, path):
        """The gitsync repository of a question file in one of the question folders, or None."""
        target = allowed_path(load_config(), path)
        return gitsync_wb.find_repo(target)

    def git_status(self, path):
        """GET /api/git/status?path=<question file>: {repo: null} or the repository with the state of
        its questions (gitsync_wb.repo_info) and the file's own entry (current)."""
        try:
            repo = self.git_repo(path)
            if not repo:
                return {"repo": None}
            info = gitsync_wb.repo_info(repo)
            rel = Path(path).resolve().relative_to(repo.resolve()).as_posix()
            info["current"] = next((q for q in info["questions"] if q["path"] == rel), None)
            return info
        except (ValueError, OSError, RuntimeError, subprocess.SubprocessError, IndexError) as err:
            return {"repo": None, "error": str(err)}

    def git_post(self, path):
        """POST /api/git/commit {path, message}, /api/git/run {path, action: import|export},
        /api/git/answer {go_on: true|false}, /api/git/stop."""
        req = json.loads(self.read_body() or "{}")
        try:
            if path == "/api/git/answer":
                ok = gitsync_wb.JOB.answer(bool(req.get("go_on"))) if gitsync_wb.JOB else False
                return self.send_json(dict(gitsync_wb.job_view(), answered=ok))
            if path == "/api/git/stop":
                if gitsync_wb.JOB and gitsync_wb.JOB.state in ("running", "prompt"):
                    gitsync_wb.JOB.stop()
                return self.send_json(gitsync_wb.job_view())
            repo = self.git_repo(req.get("path", ""))
            if not repo:
                return self.send_json({"error": "not in a gitsync repository"}, 400)
            if path == "/api/git/commit":
                out = gitsync_wb.commit(repo, req.get("message", ""))
                return self.send_json({"output": out, "status": gitsync_wb.repo_info(repo)})
            if path == "/api/git/run":
                return self.send_json(gitsync_wb.start(load_config(), repo, req.get("action", "")))
            return self.send_json({"error": "unknown"}, 404)
        except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as err:
            return self.send_json({"error": str(err)}, 400)

    def mtests_run(self):
        """POST /api/mtests/run: one Maxima test file, run case by case (mtests.run_code)."""
        try:
            req = json.loads(self.read_body() or "{}")
            name = req.get("file", "")
            sep = "," if req.get("sep") == "," else "."
            target = MAXIMA_TESTS / name
            if not re.fullmatch(r"test_[A-Za-z0-9_]+\.mac", name) or not target.exists():
                return self.send_json({"error": "no test file " + name}, 404)
            info = mtests.parse_file(target)
            t0 = time.time()
            maxima = current_maxima()
            stack = current_stack()
            session = POOL.get("mtests:run", maxima, stack)[0]
            stdout, results = session.run_with_results(
                mtests.run_code(target, info, stack_question.mstring, REPO, sep), timeout=600)
            res = mtests.run_results(info, stdout, results, sep)
            res["seconds"] = round(time.time() - t0, 2)
            res["maxima"] = next((label for label, p in maxima_list() if p == maxima), maxima)
            res["stack"] = next(("STACK " + v["release"] for v in stack_versions() if v["id"] == stack), stack)
            return self.send_json(res)
        except (ValueError, OSError, MaximaError) as err:
            return self.send_json({"error": str(err)}, 500)

    def variants(self, cfg, req):
        """POST /api/q/variants {path, index, src, count[, start][, seeds]}: the question note (and errors) of
        the variants with seeds start (default 1) .. count and of the deployed seeds (or only those in seeds), one Maxima run per seed in the
        question's session (the page shows the progress)."""
        target = allowed_path(cfg, req["path"])
        text, _ = qfile.read_file(target)
        index, src = int(req["index"]), req.get("src", "local")
        qel = stack_question.question_element(text, index)
        data = stack_question.question_data(qel)
        deployed = [int(s) for s in data["seeds"] if re.match(r"^-?\d+$", s.strip())]
        seeds = survey_seeds(req.get("start"), req.get("count"), deployed)
        if req.get("seeds") is not None:      # only these (e.g. the deployed ones)
            seeds = [int(x) for x in req["seeds"]]
        PROGRESS.update(busy=True, since=time.time(), phase="Maxima session: starting Maxima and loading STACK's library")
        out, key, entry = [], "%s:%d:%s" % (target, index, src), None
        try:
            entry = POOL.get(key, current_maxima(cfg), current_stack())
            resolver = stack_question.IncludeResolver(src, cfg["branches"], fetch)
            for k, seed in enumerate(seeds):
                set_phase("variant %d of %d (seed %d)" % (k + 1, len(seeds), seed))
                v, names = stack_question.variant(entry[0], data, seed, resolver, entry[2], load_includes=None)
                entry[2] = names
                out.append(v)
        except MaximaError:
            if entry is not None:
                POOL.drop(key, entry)
            raise
        finally:
            PROGRESS["busy"] = False
        return {"variants": out, "deployed": deployed, "random": stack_question.is_random(data),
                "has_note": bool((data.get("questionnote") or "").strip())}

    def test_run(self, cfg, req):
        """POST /api/q/testrun {path, index, src, seeds, testcases, progress}: the question tests (default
        all) on the variants with these seeds, in the question's session: per variant one run of
        the question variables, then one short run per test (stack_question.run_tests). The
        includes are loaded once per session (stack_question.include_plan). progress: a token of
        the page; GET /api/q/progress with it gives the results of the tests done so far.
        A stopped run (POST /api/q/cancel with the token) ends before its next test.
        -> {runs: [{seed, error, tests: {testcase: check}}], seconds, cancelled}"""
        target = allowed_path(cfg, req["path"])
        text, _ = qfile.read_file(target)
        index, src = int(req["index"]), req.get("src", "local")
        data = stack_question.question_data(stack_question.question_element(text, index))
        seeds = [int(x) for x in req.get("seeds") or [1]]
        testcases = req.get("testcases")
        t0 = time.time()
        PROGRESS.update(busy=True, since=t0, phase="Maxima session: starting Maxima and loading STACK's library")
        token = req.get("progress")
        progress_start_tests(token)
        out, cancelled = [], False
        key, entry = "%s:%d:%s" % (target, index, src), None
        try:
            entry = POOL.get(key, current_maxima(cfg), current_stack())
            resolver = stack_question.IncludeResolver(src, cfg["branches"], fetch)
            for k, seed in enumerate(seeds):
                if run_cancelled(token):
                    cancelled = True
                    break
                set_phase("tests on variant %d (%d of %d)" % (seed, k + 1, len(seeds)))
                r, names = stack_question.run_tests(entry[0], data, seed, resolver, entry[2], testcases,
                                                    lambda tc, chk, err, s=seed: progress_add_test(s, tc, chk, err),
                                                    lambda: run_cancelled(token))
                entry[2] = names
                out.append(r)
                if r.get("cancelled"):
                    cancelled = True
                    break
        except MaximaError:
            if entry is not None:
                POOL.drop(key, entry)
            raise
        finally:
            PROGRESS["busy"] = False
            CANCELLED.discard(token)
        return {"runs": out, "seconds": round(time.time() - t0, 2), "cancelled": cancelled}

    def stack_test(self, cfg, req):
        """POST /api/q/stacktest {path, index, seed, src, lang, testcases}: the question tests (default
        all) run by STACK itself on the variant with this seed (STACK API's /test route, as the
        question tests in Moodle: test inputs evaluated with that variant's question variables).
        -> {seed, tests: {testcase: {pass, reason}}, seconds, api} or {error}"""
        target = allowed_path(cfg, req["path"])
        text, _ = qfile.read_file(target)
        a, b, _ = qfile.question_span(text, int(req["index"]))
        seed = int(req.get("seed", 1))
        PROGRESS.update(busy=True, since=time.time(), phase="STACK API: starting the containers (Docker; switching to the STACK version of the header if needed)")
        try:
            info = stackapi.up(version=current_stack())
            for strip in (False, True):
                q = stack_test_question(text[a:b], seed, req.get("testcases"), req.get("src", "local"), cfg, strip_lang=strip)
                xml = '<?xml version="1.0" encoding="UTF-8"?>\n<quiz>\n' + q + '\n</quiz>\n'
                set_phase("STACK API: STACK compiles the question and runs the tests on variant %d" % seed)
                secs, r = stackapi.call("test", {"questionDefinition": xml, "seed": seed, "lang": req.get("lang") or "de"})
                # warnings of the question (validate_for_bulk) stop the API's tests, not Moodle's bulk test.
                # meclib questions always have one: the empty [[lang]] blocks in the question text (needed,
                # or the feedback is in English) and feedback texts without them. The tests run again
                # without the [[lang]] markers; a warning that remains is another one and is reported.
                if r.get("isupgradeerror") and not strip and "[[lang" in text[a:b]:
                    continue
                break
            if r.get("isupgradeerror"):
                raise RuntimeError("STACK's warnings stop the tests of the API (Moodle's bulk test only reports them): " +
                                   (plain_text(r.get("messages")) or "?"))
            return {"seed": seed, "tests": stack_test_outcomes(r, seed), "seconds": secs, "api": info.get("settings")}
        except (RuntimeError, OSError, subprocess.SubprocessError) as err:
            return {"error": str(err)}
        finally:
            PROGRESS["busy"] = False

    def stack_check(self, cfg, req):
        """POST /api/q/stackcheck {path, index, seed, src, lang, answers, inputs}: Check of the preview
        in STACK itself (STACK API in Docker): the answers as typed (keys as STACK's form fields, see
        stackAnswers() of the page) graded by the route grade on the variant with this seed, and the
        validation of each input in inputs by the route validate (one call per input; inputs that
        are bound to a graphic left out by the page). The question goes as in stack_grade().
        -> {seconds, isgradable, score, weights, prts: {name: {score, penalty, notes, errors, feedback,
        answered}}, specificfeedback, validation: {input: html}, iframes, viframes: {input: iframes},
        base, api} or {error}
        feedback, specificfeedback and validation are STACK's HTML (plots as URLs of the API);
        iframes (grade) and viframes (validate, per input): STACK's [[jsxgraph]] frames [id, html,
        holder id, title, scrolling, evil]; the page puts them into their holders with base as base
        URL (each API call numbers its holders from 0 again)."""
        target = allowed_path(cfg, req["path"])
        text, _ = qfile.read_file(target)
        a, b, _ = qfile.question_span(text, int(req["index"]))
        q = text[a:b]
        seed = int(req.get("seed", 1))
        if not re.search(r"<deployedseed>\s*%d\s*</deployedseed>" % seed, q):
            q = q.replace("</question>", "<deployedseed>%d</deployedseed></question>" % seed)
        q = api_includes(q, req.get("src", "local"), cfg)
        xml = '<?xml version="1.0" encoding="UTF-8"?>\n<quiz>\n' + q + '\n</quiz>\n'
        lang = req.get("lang") or "de"
        answers = req.get("answers") or {}
        base = stackapi.URL.rstrip("/") + "/"
        t0 = time.time()
        PROGRESS.update(busy=True, since=t0, phase="STACK API: starting the containers (Docker; switching to the STACK version of the header if needed)")
        try:
            info = stackapi.up(version=current_stack())
            set_phase("STACK API: STACK compiles the question and grades the answers (variant %d)" % seed)
            _secs, r = stackapi.call("grade", {"questionDefinition": xml, "seed": seed, "answers": answers, "lang": lang})
            if "isgradable" not in r:
                return {"error": "STACK: " + plain_text(r.get("message") or r.get("error") or json.dumps(r)[:500])}

            def plots(html, assets):
                for name, file in (assets or {}).items():
                    html = (html or "").replace('"%s"' % name, '"%splot.php/%s"' % (base, file))
                return html or ""
            assets = r.get("gradingassets") or {}
            out = {"isgradable": r.get("isgradable"), "score": r.get("score"), "prts": {},
                   "weights": r.get("scoreweights") or {}, "iframes": r.get("iframes") or [], "viframes": {},
                   "specificfeedback": plots(r.get("specificfeedback"), assets), "validation": {},
                   "summary": r.get("responsesummary", ""), "base": base, "api": info.get("settings")}
            feedback = r.get("prts") or {}
            for name, p in (r.get("prtresults") or {}).items():
                out["prts"][name] = {"score": p.get("score"), "penalty": p.get("penalty"),
                                     "notes": p.get("answernotes") or [], "errors": p.get("errors") or [],
                                     "feedback": plots(feedback.get(name), assets),
                                     "answered": name in feedback}
            for k, name in enumerate(req.get("inputs") or []):
                set_phase("STACK API: validation of input %s (%d of %d)" % (name, k + 1, len(req.get("inputs") or [])))
                _s, v = stackapi.call("validate", {"questionDefinition": xml, "seed": seed, "answers": answers,
                                                   "inputName": name, "lang": lang})
                if "validation" in v:
                    out["validation"][name] = v.get("validation") or ""
                    out["viframes"][name] = v.get("iframes") or []
                else:
                    out["validation"][name] = '<span class="val-bad">%s</span>' % html.escape(
                        "STACK: " + plain_text(v.get("message") or v.get("error") or "?"))
            out["seconds"] = round(time.time() - t0, 2)
            return out
        except (RuntimeError, OSError, subprocess.SubprocessError) as err:
            return {"error": str(err)}
        finally:
            PROGRESS["busy"] = False

    def stack_grade(self, cfg, req):
        """POST /api/q/stackgrade {path, index, seed, src, lang, runs: [{testcase, answers}]}: the
        answers of question tests graded by STACK itself (STACK API in Docker, stackapi.py), one
        API call per test. The question goes to the API as it is in the file, with the seed as a
        deployed variant and its meclib includes following the source selector (local working
        copy: the includes container). -> {runs: [{testcase, seconds, prts: {name: {score,
        penalty, notes}}, inputs: {name: status}, error}], api}"""
        target = allowed_path(cfg, req["path"])
        text, _ = qfile.read_file(target)
        a, b, _ = qfile.question_span(text, int(req["index"]))
        q = text[a:b]
        seed = int(req.get("seed", 1))
        if not re.search(r"<deployedseed>\s*%d\s*</deployedseed>" % seed, q):
            q = q.replace("</question>", "<deployedseed>%d</deployedseed></question>" % seed)
        q = api_includes(q, req.get("src", "local"), cfg)
        xml = '<?xml version="1.0" encoding="UTF-8"?>\n<quiz>\n' + q + '\n</quiz>\n'
        try:
            info = stackapi.up(version=current_stack())
        except (RuntimeError, OSError, subprocess.SubprocessError) as err:
            return {"error": str(err)}
        out = []
        for run in req.get("runs", []):
            secs, r = stackapi.call("grade", {"questionDefinition": xml, "seed": seed, "answers": run.get("answers") or {},
                                             "lang": req.get("lang") or "de"})
            res = {"testcase": run.get("testcase"), "seconds": secs}
            if "prtresults" in r:
                # no PRT evaluated (all its inputs invalid): PHP's empty array comes as [] - the request
                # used to end without an answer there
                prs = r["prtresults"] if isinstance(r["prtresults"], dict) else {}
                res["prts"] = {name: {"score": p.get("score"), "penalty": p.get("penalty"),
                                      "notes": p.get("answernotes") or [], "errors": p.get("errors") or []}
                               for name, p in prs.items()}
                res["summary"] = r.get("responsesummary", "")
            else:
                res["error"] = r.get("message") or r.get("error") or json.dumps(r)[:500]
            out.append(res)
        return {"runs": out, "api": info.get("settings")}

    def question_post(self, path):
        cfg = load_config()
        try:
            if path == "/api/q/upload":
                name = urllib.parse.unquote(self.headers.get("X-File-Name", "") or "") or "upload.xml"
                folder = urllib.parse.unquote(self.headers.get("X-Folder", "") or "") or str(INBOX)
                INBOX.mkdir(parents=True, exist_ok=True)
                body = self.read_body()
                qfile.list_questions(body)                      # must be a readable export
                folder = allowed_path(cfg, Path(folder) / "x.xml", must_exist=False).parent
                target = unique_path(folder, qfile.safe_filename(Path(name).stem))
                target.write_text(body, encoding="utf-8", newline="")
                return self.send_json({"path": str(target)})
            req = json.loads(self.read_body() or "{}")
            if path == "/api/q/folders":
                if req.get("add"):
                    STATE.add_folder(req["add"])
                if req.get("remove"):
                    STATE.remove_folder(req["remove"])
                return self.send_json(self.folder_listing())
            if path == "/api/q/open":
                target = allowed_path(cfg, req["path"])
                text, rev = qfile.read_file(target)
                questions = qfile.list_questions(text)
                STATE.touch(str(target))
                return self.send_json({"path": str(target), "rev": rev, "questions": questions})
            if path == "/api/q/rev":
                target = allowed_path(cfg, req["path"], must_exist=False)
                return self.send_json({"rev": qfile.read_file(target)[1] if target.is_file() else None})
            if path == "/api/q/question":
                target = allowed_path(cfg, req["path"])
                text, rev = qfile.read_file(target)
                fields = qfile.question_fields(text, int(req["index"]))
                STATE.touch(str(target), int(req["index"]), fields["name"])
                return self.send_json({"path": str(target), "rev": rev, "fields": fields,
                                       "history": history.status(target, int(req["index"]))})
            if path == "/api/q/save":
                target = allowed_path(cfg, req["path"])
                index = int(req["index"])
                old, _ = qfile.read_file(target)
                result = qfile.save_changes(target, index, req.get("changes", {}), req.get("rev"),
                                            bool(req.get("backup")))
                if result["saved"]:
                    history.record(target, old, qfile.read_file(target)[0], index, "edit: " + ", ".join(
                        sorted(set(re.sub(r":.*", "", c) for c in result["changed"]))))
                result["history"] = history.status(target, index)
                return self.send_json(result)
            if path in ("/api/q/undo", "/api/q/redo"):
                target = allowed_path(cfg, req["path"])
                index = int(req["index"])
                new, label = history.step(target, index, req.get("rev"), path.rsplit("/", 1)[1])
                return self.send_json({"rev": qfile.revision(new), "label": label,
                                       "fields": qfile.question_fields(new, index),
                                       "history": history.status(target, index)})
            if path in ("/api/q/eval", "/api/q/check"):
                target = allowed_path(cfg, req["path"])
                text, _ = qfile.read_file(target)
                index, src = int(req["index"]), req.get("src", "local")
                qel = stack_question.question_element(text, index)
                data = stack_question.question_data(qel)
                PROGRESS.update(busy=True, since=time.time(), phase="Maxima session: starting Maxima and loading STACK's library")
                key, entry = "%s:%d:%s" % (target, index, src), None
                try:
                    entry = POOL.get(key, current_maxima(cfg), current_stack())
                    first = not entry[0].used
                    evaluating = "evaluating with Maxima" + (" (first run in this session, may take longer)" if first else "")

                    def fetch_shown(url, *a, **k):
                        set_phase("loading %s from GitHub" % url.rsplit("/", 1)[-1])
                        try:
                            return fetch(url, *a, **k)
                        finally:
                            set_phase(evaluating)
                    resolver = stack_question.IncludeResolver(src, cfg["branches"], fetch_shown)
                    answers = req.get("answers") if path == "/api/q/check" else None
                    set_phase(evaluating)
                    result = stack_question.evaluate(entry[0], data, int(req.get("seed", 1)), resolver, entry[2], answers,
                                                     req.get("test_exprs") if answers is not None else None)
                except MaximaError as err:
                    if entry is not None:       # a session that failed is not used again
                        POOL.drop(key, entry)
                    raise MaximaError("%s (the question gets a new Maxima session on the next run)" % err)
                finally:
                    PROGRESS["busy"] = False
                result["offline"] = resolver.offline
                entry[2] = result["kill"]
                # the first run of its kind in a session includes Maxima's warm-up (about 0.2 s,
                # mostly in the first PRT), so its times are not comparable with later runs
                kind = "check" if answers is not None else "eval"
                result["first_run"] = kind not in entry[3]
                entry[3].add(kind)
                result.update({"name": data["name"], "format": data["formats"]["questiontext"],
                               "formats": data["formats"], "prts": data["prts"],
                               "seeds": data["seeds"], "decimals": data["decimals"], "penalty": data["penalty"],
                               "random": stack_question.is_random(data),
                               "approvals": rules.approvals(text[slice(*qfile.question_span(text, index)[:2])]),
                               "simplify": data["questionsimplify"], "maxima_start": round(entry[0].started, 1),
                               "maxima_spare": getattr(entry[0], "from_spare", False),
                               "files": stack_question.embedded_files(qel)})
                return self.send_json(result)
            if path == "/api/q/new":
                block = qfile.question_from_template(req.get("name") or "New meclib question",
                                                     req.get("questionvariables"), req.get("questiontext"))
                if req.get("path"):
                    target = allowed_path(cfg, req["path"])
                    text, rev = qfile.read_file(target)
                    new = qfile.append_question(text, block)
                    rev = qfile.write_file(target, new, req.get("rev", rev))
                else:
                    folder = target_folder(cfg, req["folder"])
                    target = unique_path(folder, qfile.safe_filename(req.get("filename") or req.get("name") or "question"))
                    new = qfile.new_file_text([block])
                    rev = qfile.write_file(target, new, None)
                questions = qfile.list_questions(new)
                return self.send_json({"path": str(target), "rev": rev, "questions": questions,
                                       "index": questions[-1]["index"]})
            if path == "/api/q/states":       # {paths} -> {path: review state of the file} (folder tree)
                return self.send_json({"states": review_states(cfg, req.get("paths") or [])})
            if path == "/api/q/review":
                target = allowed_path(cfg, req["path"])
                text, rev = qfile.read_file(target)
                a, b, _ = qfile.question_span(text, int(req["index"]))
                return self.send_json({"rev": rev, "findings": rules.public(rules.findings(text[a:b]))})
            if path == "/api/q/review-apply":
                target = allowed_path(cfg, req["path"])
                text, rev = qfile.read_file(target)
                if req.get("rev") and req["rev"] != rev:
                    raise qfile.ConflictError("the file was changed outside the workbench")
                index = int(req["index"])
                new, applied = rules.apply(text, index, req.get("apply") or [], req.get("reject") or [])
                rev = qfile.write_file(target, new, rev, bool(req.get("backup")))
                history.record(target, text, new, index, "review: " + ", ".join(applied or ["rejected proposals"]))
                a, b, _ = qfile.question_span(new, index)
                return self.send_json({"rev": rev, "applied": applied, "fields": qfile.question_fields(new, index),
                                       "findings": rules.public(rules.findings(new[a:b])),
                                       "history": history.status(target, index)})
            if path == "/api/q/scene":
                target = allowed_path(cfg, req["path"])
                text, rev = qfile.read_file(target)
                if req.get("rev") and req["rev"] != rev:
                    raise qfile.ConflictError("the file was changed outside the workbench")
                index, k, to = int(req["index"]), int(req["block"]), req.get("to")
                if to not in ("static", "interactive"):
                    raise ValueError("to: static or interactive")
                a, b, _ = qfile.question_span(text, index)
                plan = qfile.scene_plan(text[a:b], k, to)
                if req.get("dry") or plan.get("error"):
                    return self.send_json({"plan": plan})
                new = qfile.scene_switch(text, index, k, to)
                rev = qfile.write_file(target, new, rev, bool(req.get("backup")))
                history.record(target, text, new, index, "graphic %d %s" % (k + 1, to))
                return self.send_json({"rev": rev, "plan": plan, "fields": qfile.question_fields(new, index),
                                       "history": history.status(target, index)})
            if path == "/api/q/input":
                target = allowed_path(cfg, req["path"])
                text, rev = qfile.read_file(target)
                if req.get("rev") and req["rev"] != rev:
                    raise qfile.ConflictError("the file was changed outside the workbench")
                index = int(req["index"])
                if req.get("op") == "add":
                    new, iname, pname = qfile.add_input(text, index, req.get("name", ""), req.get("kind", ""),
                                                        req.get("tans") or None, req.get("tol") or "0.005",
                                                        req.get("labels") or "")
                    label = "input %s and PRT %s added" % (iname, pname)
                elif req.get("op") == "delete":
                    new = qfile.delete_input(text, index, req["input"], req.get("prt") or None)
                    label = "input %s deleted" % req["input"] + (" with PRT %s" % req["prt"] if req.get("prt") else "")
                else:
                    raise ValueError("unknown op")
                rev = qfile.write_file(target, new, rev, bool(req.get("backup")))
                history.record(target, text, new, index, label)
                return self.send_json({"rev": rev, "fields": qfile.question_fields(new, index),
                                       "history": history.status(target, index)})
            if path == "/api/q/prt":
                target = allowed_path(cfg, req["path"])
                text, rev = qfile.read_file(target)
                if req.get("rev") and req["rev"] != rev:
                    raise qfile.ConflictError("the file was changed outside the workbench")
                index = int(req["index"])
                new, label = qfile.prt_op(text, index, req)
                rev = qfile.write_file(target, new, rev, bool(req.get("backup")))
                history.record(target, text, new, index, label)
                return self.send_json({"rev": rev, "label": label, "fields": qfile.question_fields(new, index),
                                       "history": history.status(target, index)})
            if path == "/api/q/rename":      # {path, index, rev, old, new, kind?, backup}
                target = allowed_path(cfg, req["path"])
                text, rev = qfile.read_file(target)
                if req.get("rev") and req["rev"] != rev:
                    raise qfile.ConflictError("the file was changed outside the workbench")
                index = int(req["index"])
                try:
                    new, label = qfile.rename_op(text, index, req.get("old"), req.get("new"), req.get("kind") or None)
                except qfile.AmbiguousName as e:
                    return self.send_json({"ambiguous": e.kinds, "question": str(e)})
                rev = qfile.write_file(target, new, rev, bool(req.get("backup")))
                history.record(target, text, new, index, label)
                return self.send_json({"rev": rev, "label": label, "fields": qfile.question_fields(new, index),
                                       "history": history.status(target, index)})
            if path == "/api/q/qtest":
                target = allowed_path(cfg, req["path"])
                text, rev = qfile.read_file(target)
                if req.get("rev") and req["rev"] != rev:
                    raise qfile.ConflictError("the file was changed outside the workbench")
                index = int(req["index"])
                new, label = qfile.qtest_op(text, index, req)
                rev = qfile.write_file(target, new, rev, bool(req.get("backup")))
                history.record(target, text, new, index, label)
                a, b, _ = qfile.question_span(new, index)
                # fields: a long test input goes into a question variable qt<n>_<input> (and out
                # again): the editor must show the new question variables, or its next save drops it
                return self.send_json({"rev": rev, "label": label, "qtests": qfile.qtests(new[a:b]),
                                       "fields": qfile.question_fields(new, index), "history": history.status(target, index)})
            if path == "/api/q/seeds":
                target = allowed_path(cfg, req["path"])
                text, rev = qfile.read_file(target)
                if req.get("rev") and req["rev"] != rev:
                    raise qfile.ConflictError("the file was changed outside the workbench")
                index = int(req["index"])
                new, label = qfile.seeds_op(text, index, req.get("seeds") or [])
                rev = qfile.write_file(target, new, rev, bool(req.get("backup")))
                history.record(target, text, new, index, label)
                a, b, _ = qfile.question_span(new, index)
                return self.send_json({"rev": rev, "label": label, "seeds": qfile.deployed_seeds(new[a:b]),
                                       "history": history.status(target, index)})
            if path == "/api/q/approve":
                target = allowed_path(cfg, req["path"])
                text, rev = qfile.read_file(target)
                if req.get("rev") and req["rev"] != rev:
                    raise qfile.ConflictError("the file was changed outside the workbench")
                index = int(req["index"])
                new, label = rules.approve(text, index, req["testcase"], req.get("expected"))
                rev = qfile.write_file(target, new, rev, bool(req.get("backup")))
                history.record(target, text, new, index, label)
                a, b, _ = qfile.question_span(new, index)
                return self.send_json({"rev": rev, "label": label, "qtests": qfile.qtests(new[a:b]),
                                       "approvals": rules.approvals(new[a:b]), "history": history.status(target, index)})
            if path == "/api/q/variants":
                return self.send_json(self.variants(cfg, req))
            if path == "/api/q/testrun":
                return self.send_json(self.test_run(cfg, req))
            if path == "/api/q/stackcheck":
                return self.send_json(self.stack_check(cfg, req))
            if path == "/api/q/stackgrade":
                return self.send_json(self.stack_grade(cfg, req))
            if path == "/api/q/stacktest":
                return self.send_json(self.stack_test(cfg, req))
            if path in ("/api/q/teststatus", "/api/q/teststatus/save"):
                target = allowed_path(cfg, req["path"])
                text, _ = qfile.read_file(target)
                a, b, _ = qfile.question_span(text, int(req["index"]))
                if path.endswith("/save"):
                    test_status_save(target, text[a:b], req.get("results") or {})
                return self.send_json({"tests": test_status_load(target, text[a:b])})
            if path == "/api/q/duplicate":
                target = allowed_path(cfg, req["path"])
                text, rev = qfile.read_file(target)
                index = int(req["index"])
                new = qfile.append_question(text, qfile.duplicate_block(text, index), after_index=index)
                rev = qfile.write_file(target, new, req.get("rev", rev))
                return self.send_json({"path": str(target), "rev": rev, "questions": qfile.list_questions(new),
                                       "index": index + 1})
            if path == "/api/q/saveas":
                source = allowed_path(cfg, req["path"])
                text, _ = qfile.read_file(source)
                a, b, _ = qfile.question_span(text, int(req["index"]))
                folder = target_folder(cfg, req.get("folder") or source.parent)
                target = unique_path(folder, qfile.safe_filename(Path(req.get("filename") or "question").stem))
                new = qfile.new_file_text([text[a:b]])
                rev = qfile.write_file(target, new, None)
                return self.send_json({"path": str(target), "rev": rev, "questions": qfile.list_questions(new)})
            if path == "/api/q/split":
                return self.send_json(self.split_file(allowed_path(cfg, req["path"]), bool(req.get("only_new"))))
        except qfile.ConflictError as err:
            return self.send_json({"error": str(err), "conflict": True}, 409)
        except (MaximaError, ValueError, KeyError, IndexError, OSError, ET.ParseError) as err:
            return self.send_json({"error": "%s: %s" % (type(err).__name__, err)}, 400)
        return self.send_error(404)

    def graphic_post(self, path):
        """Graphic files of the Graphic page: open {path} -> {path, graphic};
        save {folder, name, graphic, overwrite} -> {path}, or 409 {exists, path} if the file
        exists and overwrite is not set."""
        cfg = load_config()
        try:
            req = json.loads(self.read_body() or "{}")
            if path == "/api/graphics/open":
                target = graphic_path(cfg, req.get("path", ""))
                graphic = json.loads(target.read_text(encoding="utf-8"))
                error = check_graphic(graphic)
                if error:
                    raise ValueError("%s: %s" % (target.name, error))
                return self.send_json({"path": str(target), "graphic": graphic})
            if path == "/api/graphics/png":
                name = re.sub(r"(?i)(\.graphic\.json|\.png)$", "", (req.get("name") or "").strip())
                if not name or not req.get("folder"):
                    raise ValueError("no file name or folder")
                folder = target_folder(cfg, req["folder"])
                target = graphic_path(cfg, folder / qfile.safe_filename(name, ".png"), must_exist=False, ext=".png")
                target.write_bytes(render_png(self.server.server_address[1], req))
                return self.send_json({"path": str(target)})
            graphic = req.get("graphic")
            error = check_graphic(graphic)
            if error:
                raise ValueError(error)
            name = re.sub(r"(?i)(\.graphic)?\.json$", "", (req.get("name") or "").strip())
            filename = qfile.safe_filename(name, GRAPHIC_EXT) if name else ""
            if not filename:
                raise ValueError("no file name")
            if not req.get("folder"):
                raise ValueError("no folder")
            folder = target_folder(cfg, req["folder"])
            target = graphic_path(cfg, folder / filename, must_exist=False)
            if target.exists() and not req.get("overwrite"):
                return self.send_json({"exists": True, "path": str(target)}, 409)
            target.write_text(dump_scene(graphic), encoding="utf-8", newline="\n")
            return self.send_json({"path": str(target)})
        except (OSError, ValueError) as err:
            return self.send_json({"error": str(err)}, 400)

    def split_file(self, source, only_new=False):
        """Writes each STACK question of a file as its own file (one question per file, as
        qbank_gitsync keeps them), named after the question, into a folder per category next to
        the file: the category path below "top" ("$module$/top/06 Kinematik/Teil A" ->
        06 Kinematik/Teil A/). The files contain no category entry: Moodle's "import as new
        version" refuses a file with more than one <question> element, and a category entry is
        one. The questions are cut out of the original text, so CDATA sections and formatting stay as exported. The
        original is renamed to <name>.xml.orig (no longer listed, kept as a backup, and a sign that the category
        is split). A question whose file already exists (split before, maybe edited since) is never written
        again: without only_new nothing is written and {"existing": [...], "new": [...]} returned; with only_new
        only the questions without a file are written."""
        text, _ = qfile.read_file(source)
        plan, category = [], ""
        for a, b, qtype in qfile.spans(text):
            if qtype == "category":
                category = stack_question.text_of(ET.fromstring(text[a:b]), "category/text") or ""
                continue
            if qtype != "stack":
                continue
            parts = [p for p in category.split("/") if p and not re.fullmatch(r"\$\w+\$", p)]
            if parts and parts[0] == "top":
                parts = parts[1:]
            folder = source.parent.joinpath(*[qfile.safe_filename(p, "") for p in parts]) if parts \
                else source.parent / source.stem
            qname = stack_question.text_of(ET.fromstring(text[a:b]), "name/text") or "question"
            plan.append((folder, folder / qfile.safe_filename(qname), text[a:b]))
        if not plan:
            raise ValueError("the file has no STACK questions")
        existing = [str(t) for _f, t, _q in plan if t.exists()]
        if existing and not only_new:
            return {"existing": existing, "new": [str(t) for _f, t, _q in plan if not t.exists()],
                    "orig": sorted(str(p) for p in source.parent.glob("*.orig"))}
        written, before = [], set(existing)
        for folder, target, q in plan:
            if str(target) in before:
                continue                    # split before: the file (maybe edited since) stays
            folder.mkdir(parents=True, exist_ok=True)
            target = unique_path(folder, target.name)   # two questions of the same name in this file
            target.write_text(qfile.new_file_text([q]), encoding="utf-8", newline="")
            written.append(str(target))
        if not written:
            raise ValueError("all %d questions of the file already have their files (split before); nothing written"
                             % len(plan))
        orig = unique_path(source.parent, source.name + ".orig")
        os.replace(source, orig)
        folders = sorted({str(Path(w).parent) for w in written})
        return {"folders": folders, "folder": folders[0], "files": written, "original": str(orig)}

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if self.headers.get("X-Workbench") != "1":
            return self.send_json({"error": "missing X-Workbench header"}, 403)
        if parsed.path == "/api/shutdown":
            self.send_json({"ok": True, "pid": os.getpid()})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return None
        if parsed.path == "/api/pick-folder":
            req = json.loads(self.read_body() or "{}")
            try:
                return self.send_json({"path": pick_folder(req.get("title") or "Choose a folder", req.get("initial") or "")})
            except (OSError, subprocess.SubprocessError, RuntimeError, ValueError) as err:
                return self.send_json({"error": "no folder dialog available (%s) - type or paste the path instead" % err}, 400)
        if parsed.path == "/api/mtests/run":
            return self.mtests_run()
        if parsed.path.startswith("/api/git/"):
            return self.git_post(parsed.path)
        if parsed.path == "/api/q/cancel":
            # not in question_post: answered at once, while the test run goes on in another thread
            cancel_run(json.loads(self.read_body() or "{}").get("token"))
            return self.send_json({"ok": True})
        if parsed.path == "/api/maxima":
            req = json.loads(self.read_body() or "{}")
            path = req.get("path", "")
            if not any(p == path for _l, p in maxima_list()):
                return self.send_json({"error": "not a Maxima found by the workbench: " + path}, 400)
            STATE.data["maxima"] = path
            STATE.save()
            POOL.close_all()          # the next run starts a session with the chosen version
            POOL.prepare(path, current_stack())
            return self.send_json({"maxima_current": path})
        if parsed.path == "/api/stack":
            req = json.loads(self.read_body() or "{}")
            version = req.get("id", "")
            if not any(v["id"] == version for v in stack_versions()):
                return self.send_json({"error": "no STACK version %s in config/stack/" % version}, 400)
            STATE.data["stack"] = version
            STATE.save()
            stack_question.STACK_VERSION = version
            POOL.close_all()          # the next run loads the chosen STACK library
            POOL.prepare(current_maxima(), version)
            return self.send_json({"stack_current": version})
        if parsed.path in ("/api/graphics/open", "/api/graphics/save", "/api/graphics/png"):
            return self.graphic_post(parsed.path)
        if parsed.path.startswith("/api/q/"):
            return self.question_post(parsed.path)
        if not parsed.path.startswith("/api/cases/"):
            return self.send_error(404)
        name = urllib.parse.unquote(parsed.path[len("/api/cases/"):])
        if not SCENE_NAME.match(name):
            return self.send_json({"error": "invalid scene name"}, 400)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            scene = json.loads(self.rfile.read(length).decode("utf-8"))
        except ValueError as err:
            return self.send_json({"error": str(err)}, 400)
        error = check_scene(scene)
        if error:
            return self.send_json({"error": error}, 400)
        CASES.mkdir(parents=True, exist_ok=True)
        (CASES / (name + ".json")).write_text(dump_scene(scene), encoding="utf-8", newline="\n")
        problems = regenerate_fixtures()
        self.send_json({"ok": True, "file": name, "cases": len(scene["cases"]), "fixture_problems": problems})

    def serve_meclib(self, src):
        cfg = load_config()
        try:
            if src == "local":
                path = REPO / "meclib.js"
                data = path.read_bytes()
                info = "local working copy (%s), %s" % (
                    git_branch() or "?", time.strftime("%Y-%m-%d %H:%M", time.localtime(path.stat().st_mtime)))
            elif src in cfg["branches"]:
                branch = cfg["branches"][src]
                url = "https://raw.githubusercontent.com/%s/%s/meclib.js?t=%d" % (
                    cfg["github_repo"], branch, int(time.time()))
                data, note = offline_copy(CACHE / "meclib" / branch / "meclib.js", lambda: fetch(url),
                                          "meclib.js %s" % branch)
                info = note or "GitHub %s (%s), fetched %s" % (src, branch, time.strftime("%H:%M:%S"))
            else:
                return self.send_json({"error": "unknown source " + src}, 400)
        except (OSError, urllib.error.URLError) as err:
            return self.send_json({"error": "could not load meclib.js from %s: %s" % (src, err)}, 502)
        self.send_bytes(data, "text/plain; charset=utf-8", extra={"X-Meclib-Source": info})

    def serve_proxy(self, url):
        cfg = load_config()
        if not any(url.startswith(p) for p in cfg["proxy_allowed_prefixes"]):
            return self.send_error(403, "URL not in proxy_allowed_prefixes")
        CACHE.mkdir(exist_ok=True)
        cached = CACHE / hashlib.sha1(url.encode("utf-8")).hexdigest()
        # Branch files can change at any time; only tagged/versioned files are cached.
        cacheable = "/v" in url or "@" in url
        # (branch files are refetched each time, the last copy is used without a connection)
        if cacheable and cached.exists():
            data = cached.read_bytes()
        else:
            try:
                data, _note = offline_copy(cached, lambda: fetch(url), url)
            except (OSError, urllib.error.URLError) as err:
                return self.send_error(502, "proxy fetch failed: %s" % err)
        ctype = mimetypes.guess_type(urllib.parse.urlparse(url).path)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith("javascript"):
            ctype += "; charset=utf-8"
        self.send_bytes(data, ctype)


PICK_FOLDER_SCRIPT = r"""
import sys, tkinter
from tkinter import filedialog
root = tkinter.Tk()
root.withdraw()
root.attributes("-topmost", True)
root.update()
path = filedialog.askdirectory(parent=root, title=sys.argv[1], initialdir=sys.argv[2] or None, mustexist=True)
root.destroy()
sys.stdout.write(path or "")
"""
PICK_LOCK = threading.Lock()


def pick_folder(title, initial):
    """The system's folder dialog, in a separate Python process (tkinter wants its own main
    thread). Returns the chosen folder or "" if cancelled."""
    # the dialog process writes UTF-8 (on Windows its stdout would otherwise use the ANSI code
    # page, and a folder name with an umlaut could not be read here)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    with PICK_LOCK:
        proc = subprocess.run([sys.executable, "-c", PICK_FOLDER_SCRIPT, title, initial if Path(initial).is_dir() else ""],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600, env=env)
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr.strip().splitlines() or ["tkinter failed"])[-1])
    return str(Path(proc.stdout.strip())) if proc.stdout.strip() else ""


class WorkbenchServer(ThreadingHTTPServer):
    # On Windows, SO_REUSEADDR lets a second server bind a port that is in use; then two
    # servers would answer at random. Without it, a busy port is reported as an error.
    allow_reuse_address = os.name != "nt"
    daemon_threads = True


def stop_previous_server(port):
    """Asks a workbench server still running on this port to stop (so that starting the
    workbench again replaces the old server), and waits until the port is free."""
    req = urllib.request.Request("http://127.0.0.1:%d/api/shutdown" % port, data=b"{}", method="POST",
                                 headers={"X-Workbench": "1", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            json.loads(resp.read().decode("utf-8"))
    except (OSError, ValueError, urllib.error.URLError):
        return False        # nothing running there, or not a workbench server of this version
    print("Stopped the workbench server that was still running on port %d." % port)
    time.sleep(1.0)
    return True


def main():
    parser = argparse.ArgumentParser(description="meclib workbench server")
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    mimetypes.add_type("text/javascript", ".js")
    mimetypes.add_type("text/css", ".css")
    stack_question.STACK_VERSION = current_stack()     # the security map of the chosen STACK version
    port = args.port or load_config().get("port", 8765)
    stop_previous_server(port)
    shutil.rmtree(PLOT_DIR, ignore_errors=True)        # plots of the previous run
    server = None
    for _ in range(10):
        try:
            server = WorkbenchServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            time.sleep(0.5)
    if server is None:
        print("Port %d is in use by another program - probably an older workbench (or tryout) server" % port)
        print("whose window is still open. Close that window and start again.")
        sys.exit(2)
    url = "http://localhost:%d/" % port
    INBOX.mkdir(parents=True, exist_ok=True)      # the inbox is always available as a question folder
    print("meclib workbench running at %s  (repository: %s)" % (url, REPO))
    regenerate_fixtures()
    print("Stop with Ctrl+C or by closing this window.")
    POOL.prepare(current_maxima(), current_stack())     # a Maxima session ready for the first question
    if not args.no_browser:     # ?start: the page continues on the page used last (Graphic, Questions, Tests)
        threading.Timer(0.5, lambda: webbrowser.open(url + "?start")).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        POOL.close_all()


if __name__ == "__main__":
    main()
