"""
STACK questions for the workbench: reading Moodle XML exports and evaluating a question locally
with STACK's Maxima library (question variables, model answers, castext).

What is reproduced from STACK 4.13 (moodle-qtype_stack):
- question variables are evaluated in order, after stack_randseed(seed) (as in
  stack/cas/cassession2.class.php), with the question's simplification setting;
- stack_include("...") is resolved before evaluation, as STACK does it at compile time; for
  meclib files it follows the workbench's source selector (local working copy / dev / main);
- castext ({@...@}, {#...#}, [[if]], [[foreach]], [[define]], [[comment]], [[lang]]) is
  rendered with the renderer from Maxima/tests/harness.mac, {@...@} through STACK's own
  ct2_latex(); [[lang]] blocks are resolved per language like STACK's pick_lang();
- {#stackfltsep#} gives the question's decimal separator.
- ordergreat/orderless/stack_reset_vars in the question variables run first, after unorder()
  (STACK's "blockexternal" statements, see order_code()).

Not reproduced: STACK's input validation (insert stars, syntax hints) - except the units input's
check of number * units (UNITS_CHECK), and except the names STACK rejects in answers (student_word_errors: allowed and forbidden words, question variables, STACK's security list, the two-character rule) and castext blocks other than the ones listed above (they are left as text).
"""

import hashlib
import os
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

from maxima_session import mstring, mpath

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
CACHE = HERE / ".cache"
MECLIB_RAW = re.compile(r"^https://raw\.githubusercontent\.com/mkraska/meclib/([^/]+)/(.+)$")
INCLUDE = re.compile(r'stack_include\(\s*"([^"]+)"\s*\)')
ASSIGN = re.compile(r"^\s*([A-Za-z_%][A-Za-z0-9_%]*)\s*:(?!=)")
LISTASSIGN = re.compile(r"^\s*\[([A-Za-z0-9_%,\s]*)\]\s*:(?!=)")


ANYASSIGN = re.compile(r"(?<![A-Za-z0-9_%])([A-Za-z_%][A-Za-z0-9_%]*)\s*:(?!=)")


def assigned_names(stmt):
    """Names a statement assigns (feedback variables): "a: ...", "[a, b]: ..." and assignments
    inside it, e.g. in if (...) then (ok: false, txt: "...") - strings left out."""
    out = []
    m = LISTASSIGN.match(stmt)
    if m:
        out += [x.strip() for x in m.group(1).split(",") if re.match(r"^[A-Za-z_%][A-Za-z0-9_%]*$", x.strip())]
    bare = re.sub(r'"(?:\\.|[^"\\])*"', '""', stmt)
    for n in ANYASSIGN.findall(bare):
        if n not in out and not n.startswith("%_"):
            out.append(n)
    return out
FUNDEF = re.compile(r"^\s*([A-Za-z_%][A-Za-z0-9_%]*)\s*\(.*?\)\s*:=", re.S)


# ---------------------------------------------------------------------- XML
def text_of(el, path, default=""):
    found = el.find(path)
    return found.text if found is not None and found.text is not None else default


def parse_export(xml_text):
    """Questions of a Moodle XML export: [{index, name, type, category}] (all types listed,
    only "stack" ones can be opened)."""
    root = ET.fromstring(xml_text)
    out, category = [], ""
    for i, q in enumerate(root.findall("question")):
        qtype = q.get("type")
        if qtype == "category":
            category = text_of(q, "category/text")
            continue
        out.append({"index": i, "name": text_of(q, "name/text"), "type": qtype, "category": category})
    return out


def question_element(xml_text, index):
    root = ET.fromstring(xml_text)
    q = root.findall("question")[index]
    if q.get("type") != "stack":
        raise ValueError("question %d is not a STACK question" % index)
    return q


# question options and their defaults (stack/options.class.php)
STACK_OPTION_DEFAULTS = {"scientificnotation": "*10", "multiplicationsign": "dot", "complexno": "i",
                         "inversetrig": "cos-1", "logicsymbol": "lang", "sqrtsign": "1",
                         "assumepositive": "0", "assumereal": "0", "matrixparens": "["}


def option_commands(data):
    """The Maxima commands STACK runs before a question's variables (stack_options::get_cas_commands)."""
    o = data["options"]
    flag = lambda v: "false" if v.strip() in ("0", "false", "") else "true"
    return ['texput_decimal(%s)$' % mstring(data["decimals"]),
            'texput_scientificnotation(%s)$' % mstring(o["scientificnotation"]),
            'make_multsgn(%s)$' % mstring(o["multiplicationsign"]),
            'make_complexJ(%s)$' % mstring(o["complexno"]),
            'make_arccos(%s)$' % mstring(o["inversetrig"]),
            'make_logic(%s)$' % mstring(o["logicsymbol"]),
            'sqrtdispflag: %s$' % flag(o["sqrtsign"]),
            'assume_pos: %s$' % flag(o["assumepositive"]),
            'assume_real: %s$' % flag(o["assumereal"]),
            'lmxchar: %s$' % mstring(o["matrixparens"])]


def prt_data(p):
    nodes = []
    for n in p.findall("node"):
        node = {k: text_of(n, k) for k in ("name", "answertest", "sans", "tans", "testoptions", "quiet",
                                           "truescoremode", "truescore", "truepenalty", "truenextnode", "trueanswernote",
                                           "falsescoremode", "falsescore", "falsepenalty", "falsenextnode",
                                           "falseanswernote")}
        for br in ("true", "false"):
            fb = n.find(br + "feedback")
            node[br + "feedback"] = text_of(n, br + "feedback/text")
            node[br + "format"] = (fb.get("format") if fb is not None else None) or "html"
        nodes.append(node)
    return {"name": text_of(p, "name"), "value": text_of(p, "value", "1") or "1",
            "autosimplify": text_of(p, "autosimplify", "1") != "0", "feedbackstyle": text_of(p, "feedbackstyle", "1"),
            "feedbackvariables": text_of(p, "feedbackvariables/text"), "nodes": nodes}


def embedded_files(q):
    """Files embedded in the question's texts (Moodle XML <file> elements, referenced as
    @@PLUGINFILE@@/name) as {name: data URL}; only files that a text actually references."""
    import urllib.parse
    used = set()
    for t in q.iter("text"):
        for m in re.finditer(r"@@PLUGINFILE@@/([^\"'()\s<>?#]+)", t.text or ""):   # (without ?time=...)
            used.add(urllib.parse.unquote(m.group(1)))
    mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif",
            "svg": "image/svg+xml", "webp": "image/webp"}
    out = {}
    for f in q.iter("file"):
        name = f.get("name") or ""
        if name in used and f.get("encoding") == "base64":
            ext = name.rsplit(".", 1)[-1].lower()
            out[name] = "data:%s;base64,%s" % (mime.get(ext, "application/octet-stream"), "".join((f.text or "").split()))
    return out


def question_data(q):
    inputs = []
    for inp in q.findall("input"):
        inputs.append({k: text_of(inp, k) for k in
                       ("name", "type", "tans", "boxsize", "syntaxhint", "syntaxattribute", "mustverify", "showvalidation",
                        "forbidwords", "allowwords", "insertstars", "options")})
    prts = [prt_data(p) for p in q.findall("prt")]
    seeds = [s.text for s in q.findall("deployedseed") if s.text]
    return {
        "name": text_of(q, "name/text"),
        "questionvariables": text_of(q, "questionvariables/text"),
        "questiontext": text_of(q, "questiontext/text"),
        "formats": {k: (q.find(k).get("format") or "html") if q.find(k) is not None else "html"
                    for k in ("questiontext", "generalfeedback", "specificfeedback", "questionnote",
                              "prtcorrect", "prtpartiallycorrect", "prtincorrect")},
        "generalfeedback": text_of(q, "generalfeedback/text"),
        "specificfeedback": text_of(q, "specificfeedback/text"),
        "questionnote": text_of(q, "questionnote/text"),
        # standard feedback of the PRTs with feedback style "standard" (shown above the PRT's feedback)
        "prtcorrect": text_of(q, "prtcorrect/text"),
        "prtpartiallycorrect": text_of(q, "prtpartiallycorrect/text"),
        "prtincorrect": text_of(q, "prtincorrect/text"),
        "questionsimplify": text_of(q, "questionsimplify", "1") != "0",
        "decimals": text_of(q, "decimals", ".") or ".",
        "options": {k: text_of(q, k, d) or d for k, d in STACK_OPTION_DEFAULTS.items()},
        "penalty": text_of(q, "penalty", "0.1") or "0.1",
        "inputs": inputs,
        "prts": prts,
        "seeds": seeds,
        "qtests": question_tests(q),
    }


def question_tests(q):
    """STACK's question tests of a question element: [{testcase, description, inputs: {name:
    CAS expression}, expected: {prt: {score, penalty, note}}}] (see qfile.qtests)."""
    def t(el, tag):
        x = el.find(tag)
        return (x.text or "").strip() if x is not None else ""
    out = []
    for qt in q.findall("qtest"):
        tc = t(qt, "testcase")
        out.append({"testcase": int(tc) if tc.isdigit() else tc, "description": t(qt, "description"),
                    "inputs": {t(i, "name"): t(i, "value") for i in qt.findall("testinput")},
                    "expected": {t(e, "name"): {"score": t(e, "expectedscore"), "penalty": t(e, "expectedpenalty"),
                                                "note": t(e, "expectedanswernote")} for e in qt.findall("expected")}})
    return out


# ---------------------------------------------------------------------- Maxima source handling
NEW_STATEMENT = re.compile(r"\s*(?!(?:else|elseif|then|do|and|or|not|thru|step|while|unless|in|for|if)\b)"
                           r"[A-Za-z_%][A-Za-z0-9_%]*\s*(:|\()")
# a statement is not complete after an operator or a keyword that needs a continuation
OPEN_END = re.compile(r"(?:[-+*/^=<>#,:]|\b(?:then|else|do|and|or|not|thru|step|while|unless|in|if))\s*$")


def missing_semicolons(src):
    """Where split_statements() assumes a missing statement separator, in order: [(index, line,
    column)] of the place for the ; - right after the last code character of the statement,
    before a trailing comment (line 1-based, column 0-based as in the editor)."""
    out, i, n = [], 0, len(src)
    in_str, depth, last_code, has_code, begin = False, 0, None, False, 0
    while i < n:
        c = src[i]
        if in_str:
            if c == "\\" and i + 1 < n:
                last_code = i + 1; i += 2; continue
            if c == '"':
                in_str = False
            last_code = i; i += 1; continue
        if src.startswith("/*", i):
            end = src.find("*/", i + 2)
            i = n if end < 0 else end + 2; continue
        if c in ";$":
            depth, has_code, last_code, begin = 0, False, None, i + 1; i += 1; continue
        if c == "\n" and depth == 0 and has_code and NEW_STATEMENT.match(src, i + 1) \
                and not OPEN_END.search(strip_comments(src[begin:last_code + 1])):
            out.append((last_code + 1, src.count("\n", 0, last_code) + 1,
                        last_code + 1 - (src.rfind("\n", 0, last_code) + 1)))
            has_code, last_code, begin = False, None, i + 1; i += 1; continue
        if not c.isspace():
            has_code, last_code = True, i
        if c == '"':
            in_str = True
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth = max(0, depth - 1)
        i += 1
    return out


def insert_missing_semicolons(src):
    """src with a ; inserted wherever split_statements() assumes a missing statement separator
    (see missing_semicolons). Returns (new src, [line numbers of the statements that got a ;])."""
    places = missing_semicolons(src)
    for k, _l, _c in reversed(places):
        src = src[:k] + ";" + src[k:]
    return src, [l for _k, l, _c in places]


def split_statements(src):
    """Splits Maxima source at ; and $ outside strings and /* comments */. Returns
    [(statement, line, inserted)] - line of the statement's first code character; inserted
    is True where a missing semicolon was assumed: like STACK's parser (which inserts missing
    statement separators), a line break after a complete expression (brackets balanced)
    followed by a new assignment or call ends the statement."""
    out, cur, i, n = [], [], 0, len(src)
    in_str, depth, start, inserted = False, 0, None, False

    def flush(end_inserted=False):
        nonlocal cur, start, inserted
        text = "".join(cur)
        if strip_comments(text):
            line = src.count("\n", 0, start if start is not None else 0) + 1
            out.append((text, line, inserted))
        cur, start, inserted = [], None, end_inserted

    while i < n:
        c = src[i]
        if in_str:
            cur.append(c)
            if c == "\\" and i + 1 < n:
                cur.append(src[i + 1]); i += 2; continue
            if c == '"':
                in_str = False
            i += 1; continue
        if src.startswith("/*", i):
            end = src.find("*/", i + 2)
            end = n if end < 0 else end + 2
            cur.append(src[i:end]); i = end; continue
        if c in ";$":
            flush(); depth = 0; i += 1; continue
        if c == "\n" and depth == 0 and strip_comments("".join(cur)) and NEW_STATEMENT.match(src, i + 1) \
                and not OPEN_END.search(strip_comments("".join(cur))):
            flush(True); i += 1; continue
        if start is None and not c.isspace():
            start = i
        if c == '"':
            in_str = True
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth = max(0, depth - 1)
        cur.append(c)
        i += 1
    flush()
    return out


def strip_comments(stmt):
    return re.sub(r"/\*.*?\*/", "", stmt, flags=re.S).strip()


class IncludeResolver:
    """Maps stack_include URLs to local files: meclib files follow the source selector."""

    def __init__(self, src, branches, fetch):
        self.src, self.branches, self.fetch = src, branches, fetch
        self.offline = []       # notes: an older copy used because GitHub was not reachable

    def local_file(self, url):
        m = MECLIB_RAW.match(url)
        if not m:
            raise ValueError("stack_include of %s is not supported (only meclib files)" % url)
        path = urllib.parse.unquote(m.group(2))
        if self.src == "local":
            target = (REPO / path).resolve()
            if REPO.resolve() not in target.parents or not target.exists():
                raise ValueError("%s not found in the local working copy" % path)
            return target
        branch = self.branches[self.src]
        cache = CACHE / "includes" / branch / path
        if not cache.exists() or time.time() - cache.stat().st_mtime > 60:
            try:
                data = self.fetch("https://raw.githubusercontent.com/mkraska/meclib/%s/%s?t=%d" % (branch, path, int(time.time())))
            except OSError as err:          # (URLError is an OSError) offline: the last copy
                if not cache.exists():
                    raise
                note = "stack_include %s (%s): GitHub not reachable (%s) - using the copy from %s" % (
                    path, branch, err, time.strftime("%Y-%m-%d %H:%M", time.localtime(cache.stat().st_mtime)))
                if note not in self.offline:
                    self.offline.append(note)
                return cache
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_bytes(data)
        return cache


# ---------------------------------------------------------------------- evaluation
HTML_BLOCK_TAGS = {
    "address", "article", "aside", "base", "basefont", "blockquote", "body", "caption", "center", "col",
    "colgroup", "dd", "details", "dialog", "dir", "div", "dl", "dt", "fieldset", "figcaption", "figure",
    "footer", "form", "frame", "frameset", "h1", "h2", "h3", "h4", "h5", "h6", "head", "header", "hr",
    "html", "iframe", "legend", "li", "link", "main", "menu", "menuitem", "nav", "noframes", "ol",
    "optgroup", "option", "p", "param", "section", "source", "summary", "table", "tbody", "td", "tfoot",
    "th", "thead", "title", "tr", "track", "ul"}
RAW_BLOCK = re.compile(r"\[\[\s*(jsxgraph|javascript|geogebra|style|script|iframe)\b.*?\[\[/\1\]\]", re.S)


def html_block_start(line):
    """STACK's castext2_parser_utils::is_html_block_markdown(): False if the line does not
    start an HTML block, None if a blank line ends it, else the list of end strings."""
    low = line.lower()
    if low.startswith(("<pre", "<script", "<style", "<textarea")):
        return ["</pre>", "</script>", "</style>", "</textarea>"]
    if low.startswith("<!--"):
        return ["-->"]
    if low.startswith("<?"):
        return ["?>"]
    if low.startswith("<!") and len(line) > 2 and line[2].isalpha():
        return [">"]
    if low.startswith("<"):
        name = low[1:]
        if name.startswith("/"):
            name = name[1:]
        name = re.split(r"[> \t\n]|/>", name, 1)[0]
        if name in HTML_BLOCK_TAGS:
            return None
    return False


def mark_html_blocks(text):
    """In Markdown text, STACK treats the lines of HTML blocks as HTML: math delimiters with a
    single backslash, {@...@} not escaped for Markdown (castext2 math_paint(), whose line loop
    is followed here, including its end test: a block with end strings ends at an empty line
    or a line that is part of an end string). Such line ranges are wrapped in
    [[htmlformat]]...[[/htmlformat]], which the castext renderer of the harness handles; a
    range that would cut a [[jsxgraph]] (or similar raw) block is widened to include it."""
    lines = text.split("\n")
    starts, pos = [], 0
    for line in lines:
        starts.append(pos)
        pos += len(line) + 1
    raw, endcond = [], False
    for line in lines:
        if endcond is False:
            endcond = html_block_start(line)
        endafter = False
        if endcond is None and line.strip() == "":
            endafter = True
        elif endcond not in (False, None) and any(line.lower() in e for e in endcond):
            endafter = True
        raw.append(endcond is not False)
        if endafter:
            endcond = False
    ranges, i = [], 0
    while i < len(lines):
        if raw[i]:
            j = i
            while j + 1 < len(lines) and raw[j + 1]:
                j += 1
            ranges.append([starts[i], starts[j] + len(lines[j])])
            i = j + 1
        else:
            i += 1
    if not ranges:
        return text
    for m in RAW_BLOCK.finditer(text):
        for r in ranges:
            if r[0] < m.end() and m.start() < r[1]:
                r[0], r[1] = min(r[0], m.start()), max(r[1], m.end())
    merged = []
    for r in sorted(ranges):
        if merged and r[0] <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], r[1])
        else:
            merged.append(r)
    out, last = [], 0
    for a, b in merged:
        out += [text[last:a], "[[htmlformat]]", text[a:b], "[[/htmlformat]]"]
        last = b
    out.append(text[last:])
    return "".join(out)


# ---------------------------------------------------------------------- STACK's security rules
_SECURITY = {}
STACK_VERSION = None    # the STACK version chosen in the workbench (set by the server); None: newest


def security_map():
    """STACK's stack/cas/security-map.json (copied to config/stack/<version>/) of the chosen
    STACK version (else the newest), loaded once per version."""
    import glob, json
    hits = sorted(glob.glob(str(REPO / "config" / "stack" / "*" / "security-map.json")))
    chosen = REPO / "config" / "stack" / str(STACK_VERSION) / "security-map.json"
    path = str(chosen) if STACK_VERSION and chosen.exists() else (hits[-1] if hits else None)
    if path not in _SECURITY:
        try:
            _SECURITY[path] = json.loads(Path(path).read_text(encoding="utf-8")) if path else {}
        except (OSError, ValueError):
            _SECURITY[path] = {}
    return _SECURITY[path]


def forbidden_identifiers(stmt):
    """Identifiers in Maxima code that STACK refuses in any question (security map: globally
    forbidden variables such as values, functions, linel, and functions such as eval_string,
    concat, define): [(name, "variable" | "function")]. Moodle does not save such a question."""
    sec = security_map()
    found, i, n = [], 0, len(stmt)
    while i < n:
        c = stmt[i]
        if c == '"':
            j = i + 1
            while j < n and stmt[j] != '"':
                j += 2 if stmt[j] == "\\" else 1
            i = j + 1
            continue
        if stmt.startswith("/*", i):
            j = stmt.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        m = IDENT.match(stmt, i)
        if m:
            name = m.group(0)
            is_call = stmt[m.end():].lstrip().startswith("(")
            props = sec.get(name, {})
            if is_call and props.get("globalyforbiddenfunction"):
                found.append((name, "function"))
            elif not is_call and props.get("globalyforbiddenvariable"):
                found.append((name, "variable"))
            i = m.end()
            continue
        i += 1
    return found


def forbidden_message(found, consequence="the statement was not evaluated"):
    return "STACK does not allow %s here (Moodle refuses to save the question); %s" % (
        ", ".join("%s %s" % (kind, name) for name, kind in dict.fromkeys(found)), consequence)


BLOCK_TAG_OPEN = re.compile(r"\[\[\s*(if|elif|foreach|define)(?=\s)")
BLOCK_TAG_BARE = re.compile(r"\[\[\s*(/\s*(?:if|foreach)|else|comment|/\s*comment)\s*\]\]")


def normalize_block_tags(text):
    """Castext block tags in STACK's lenient spelling ("[[ if test=...]]", "[[ /if ]]",
    "[[ else ]]") in the strict one the renderer of the harness looks for ("[[if ...]]",
    "[[/if]]", "[[else]]")."""
    text = BLOCK_TAG_OPEN.sub(lambda m: "[[" + m.group(1), text)
    return BLOCK_TAG_BARE.sub(lambda m: "[[" + re.sub(r"\s+", "", m.group(1)) + "]]", text)


IF_EXCLUDED = re.compile(r"\[\[\s*jsxgraph\b.*?\[\[/jsxgraph\]\]|<[^<>]*>|\\\\?\(.*?\\\\?\)|\\\\?\[.*?\\\\?\]|\$\$.*?\$\$", re.S)


def mark_if_blocks(text):
    """The question text with its [[if ...]] blocks as [[wbif ...]] for the preview, which
    shows them with all their branches (the renderer of the harness, fb_tmpl_render_ifmarks);
    not inside [[jsxgraph]] blocks, HTML tags or math, where the markers would break the
    content. Returns (text, number of blocks marked)."""
    excluded = [m.span() for m in IF_EXCLUDED.finditer(text)]
    out, n, pos = [], 0, 0
    for m in re.finditer(r"\[\[if(?=\s)", text):
        if any(a <= m.start() < b for a, b in excluded):
            continue
        out.append(text[pos:m.start()] + "[[wbif")
        pos, n = m.end(), n + 1
    out.append(text[pos:])
    return "".join(out), n


CAS_BLOCKS = ("if", "elif", "define", "foreach")   # castext blocks whose attribute values are Maxima
CT_CAS = re.compile(r"\{([@#])(.*?)\1\}", re.S)
CT_BLOCK = re.compile(r"\[\[\s*([A-Za-z_]+)((?:[^\]]|\](?!\]))*)\]\]")
CT_ATTR = re.compile(r"""[A-Za-z_][\w-]*\s*=\s*(?:"([^"]*)"|'([^']*)')""")


def castext_cas_parts(text):
    """The Maxima code in a castext: {@...@}, {#...#} and the attribute values of
    [[if]], [[elif]], [[define]], [[foreach]] (the JavaScript of [[jsxgraph]] is not Maxima)."""
    parts = [m.group(2) for m in CT_CAS.finditer(text or "")]
    for m in CT_BLOCK.finditer(text or ""):
        if m.group(1).lower() in CAS_BLOCKS:
            parts += [a.group(1) if a.group(1) is not None else a.group(2) for a in CT_ATTR.finditer(m.group(2))]
    return parts


_CLOSE = {"(": ")", "[": "]", "{": "}"}


def incomplete_code(code):
    """Why a piece of Maxima code is incomplete or unbalanced, or None: an unclosed string or
    bracket, a closing bracket without its opening one, a trailing operator. Maxima itself only
    says "Premature termination of input at $" (the $ is the end the workbench adds)."""
    stack, i, n = [], 0, len(code)
    while i < n:
        c = code[i]
        if c == '"':
            j = i + 1
            while j < n and code[j] != '"':
                j += 2 if code[j] == "\\" else 1
            if j >= n:
                return "unclosed string"
            i = j + 1
            continue
        if code.startswith("/*", i):
            j = code.find("*/", i + 2)
            if j < 0:
                return "unclosed comment /*"
            i = j + 2
            continue
        if c in _CLOSE:
            stack.append(c)
        elif c in ")]}":
            if not stack:
                return "'%s' without an opening bracket" % c
            o = stack.pop()
            if _CLOSE[o] != c:
                return "'%s' closed by '%s'" % (o, c)
        i += 1
    if stack:
        return "missing " + " ".join("'%s'" % _CLOSE[o] for o in reversed(stack))
    t = code.rstrip()
    if t and t[-1] in "+-*/^=:,<>#" and not t.endswith(("'", ":=")):
        return "ends with an operator"
    if not t:
        return "empty"
    return None


def castext_syntax_details(text):
    """The CAS parts of a castext that are incomplete: ["{@...@}: missing ')'", ...]."""
    out = []
    for m in CT_CAS.finditer(text or ""):
        why = incomplete_code(m.group(2))
        if why:
            out.append("%s: incomplete expression - %s" % (m.group(0), why))
    for m in CT_BLOCK.finditer(text or ""):
        if m.group(1).lower() in CAS_BLOCKS:
            for a in CT_ATTR.finditer(m.group(2)):
                code = a.group(1) if a.group(1) is not None else a.group(2)
                why = incomplete_code(code)
                if why:
                    out.append("[[%s ...]] %s: incomplete expression - %s" % (m.group(1), code, why))
    return out


def castext_forbidden(text):
    """forbidden_identifiers() of all Maxima code in a castext."""
    return [f for part in castext_cas_parts(text) for f in forbidden_identifiers(part)]


def security_findings(data):
    """Globally forbidden identifiers outside the question variables and feedback variables
    (those are checked per statement): {place: message}. STACK refuses such a question too."""
    out = {}
    texts = [(k, data.get(k, "")) for k in ("questiontext", "generalfeedback", "specificfeedback", "questionnote")]
    texts += [("syntax hint of %s" % i["name"], i.get("syntaxhint") or "") for i in data["inputs"]]
    for prt in data["prts"]:
        for k, node in enumerate(prt["nodes"]):
            where = "PRT %s, node %d" % (prt["name"], k + 1)
            for br in ("true", "false"):
                texts.append(("%s, %s feedback" % (where, br), node.get(br + "feedback") or ""))
            for f in ("sans", "tans", "testoptions"):
                bad = forbidden_identifiers(node.get(f) or "")
                if bad:
                    out["%s, %s" % (where, {"sans": "SAns", "tans": "TAns", "testoptions": "test options"}[f])] = \
                        forbidden_message(bad, "the Check here evaluates it anyway")
    for key, text in texts:
        bad = castext_forbidden(text)
        if bad:
            out[key] = forbidden_message(bad, "the Check here evaluates it anyway" if key.startswith("PRT ")
                                         else "this text is not evaluated")
    for inp in data["inputs"]:
        bad = forbidden_identifiers(inp.get("tans") or "")
        if bad:
            out["model answer of %s" % inp["name"]] = forbidden_message(bad, "the model answer is not evaluated")
    return out


# ---------------------------------------------------------------------- answers and PRTs
# Answer test properties from stack/answertest/controller.class.php ($pops): options required
# (True/False/"optional"), simp during the test, raw student string required.
AT_PROPS = {
    "AlgEquiv": (False, True, False), "AlgEquivNouns": (False, False, False), "EqualComAss": (False, False, False),
    "EqualComAssRules": (True, False, False), "CasEqual": (False, False, False), "SameType": (False, True, False),
    "SubstEquiv": ("optional", True, False), "SysEquiv": (False, True, False), "Sets": (False, False, False),
    "Expanded": (False, True, False), "FacForm": (True, False, False), "SingleFrac": (False, False, False),
    "PartFrac": (True, True, False), "CompSquare": (True, True, False), "PropLogic": (False, True, False),
    "Equiv": ("optional", False, False), "EquivFirst": ("optional", False, False), "GT": (False, True, False),
    "GTE": (False, True, False), "SigFigsStrict": (True, True, True), "NumAbsolute": (True, True, False),
    "NumRelative": (True, True, False), "NumSigFigs": (True, False, True), "NumDecPlaces": (True, False, True),
    "NumDecPlacesWrong": (True, False, False), "Units": (True, False, True), "UnitsStrict": (True, False, True),
    "UnitsAbsolute": (True, False, False), "UnitsStrictAbsolute": (True, False, False),
    "UnitsRelative": (True, False, False), "UnitsStrictRelative": (True, False, False),
    "LowestTerms": (False, False, False), "Diff": (True, False, False), "Int": (True, False, False),
    "Antidiff": (True, False, False), "AddConst": (True, False, False), "String": (False, False, False),
    "StringSloppy": (False, False, False), "Levenshtein": (True, True, False), "SRegExp": (False, True, False),
    "Validator": (True, False, False),
}
IDENT = re.compile(r"[A-Za-z_%][A-Za-z0-9_%]*")


def uses_units(data):
    return any(i.get("type") == "units" for i in data["inputs"]) or any(
        n["answertest"].startswith("Units") for p in data["prts"] for n in p["nodes"])


def mcq_choices(text):
    """The entries of a choice input's model answer: [{value, correct, display, tex}], or None."""
    if not text:
        return None
    import json
    try:
        rows = json.loads(text)
    except ValueError:
        return None
    return [{"value": r[0], "correct": r[1] == "true", "display": r[2], "tex": r[3]} for r in rows]


def matrix_cells(text):
    """The cells of a matrix model answer as rows of strings (from stackjson_stringify), or None."""
    if not text:
        return None
    import json
    try:
        rows = json.loads(text)
    except ValueError:
        return None
    return rows if isinstance(rows, list) and rows and all(isinstance(r, list) for r in rows) else None


def matrix_answer(inp, raw, decimals):
    """A matrix input's answer: the page sends the cells as JSON rows. Returns ("blank", None),
    ("invalid", None) if only some cells are filled (STACK: incomplete), or ("ok", "matrix(...)")
    with each cell processed like a single input."""
    import json
    try:
        rows = json.loads(raw) if raw.strip() else []
    except ValueError:
        return "invalid", None
    cells = [str(c).strip() for r in rows for c in r]
    if not cells or all(c == "" for c in cells):
        return "blank", None
    if any(c == "" for c in cells):
        return "invalid", None
    cell = dict(inp, type="algebraic")
    return "ok", "matrix(%s)" % ",".join("[%s]" % ",".join(student_value(cell, str(c), decimals) for c in r) for r in rows)


def student_value(inp, raw, decimals):
    """The Maxima expression for a student's raw input, approximating STACK's input
    processing: strings are quoted; otherwise a decimal comma becomes a point (and ; the
    list separator), and depending on insertstars spaces and implied products get a *.
    STACK's full validation (forbidden words, syntax rules) is not reproduced."""
    if inp.get("type") in ("string", "notes"):
        return mstring(raw)
    v = raw.strip()
    if decimals == ",":
        v = v.replace(",", ".").replace(";", ",")
    stars = inp.get("insertstars") or "0"
    if stars in ("1", "2", "4", "5"):        # implied multiplication: 2x, 2(…), )(
        v = re.sub(r"(\d)\s*([A-Za-z(])", r"\1*\2", v)
        v = re.sub(r"\)\s*([A-Za-z0-9(])", r")*\1", v)
    if stars in ("3", "4", "5", "6", "7"):   # spaces between operands
        v = re.sub(r"([A-Za-z0-9_.)\]])\s+(?=[A-Za-z0-9_(\[%])", r"\1*", v)
    return v


# STACK's unit names (stack/cas/casstring.units.class.php, STACK 4.13.1): units without
# prefixes, units with prefixes, the prefixes. In units mode they are allowed in answers even
# where a question variable has the same name (cassecurity is_allowed_to_read checks the units
# before the teacher's variable names) - e.g. g (gram) for a question variable g.
_NONPREFIX_UNITS = ("min amu u mmHg bar ha cc gal mbar atm torr rev deg rpm au Da Np B dB day year hp in ft "
                    "yd mi lb dpt").split()
_PREFIX_UNITS = ("m l L g t s h Hz Bq cd N Pa cal Cal Btu eV J W Wh A ohm Omega C V F S Wb T H Gy rem Sv lx "
                 "lm mol M kat rad sr K VA eV Ci").split()
_PREFIXES = "y z a f p n u m c d da h k M G T P E Z Y".split()
STACK_UNITS = set(_NONPREFIX_UNITS) | set(_PREFIX_UNITS) | {p + u for u in _PREFIX_UNITS for p in _PREFIXES}


def word_list(text):
    """The words of an input's allowed or forbidden words (comma separated), without STACK's
    placeholders such as [[BASIC-ALGEBRA]] (their lists are in STACK's PHP code, see
    rules.r_input_word_lists)."""
    return {w.strip() for w in (text or "").split(",") if w.strip() and not re.match(r"^\[\[.*\]\]$", w.strip())}


def _student_reads(n, allowed, forbidden, qv_names, units):
    """stack_cas_security::is_allowed_to_read for a student (security 's')."""
    e = security_map().get(n) or {}
    sec = e.get("constant", e.get("variable", "-"))
    if sec == "f":
        return False
    if ("keyword" in e or "operator" in e) and "specialallowvariable" not in e:
        return False
    if n in allowed:                  # allowed words before forbidden words
        return True
    if n in forbidden:
        return False
    if units and n in STACK_UNITS:
        return True
    if sec == "s":
        return True
    if n in qv_names:                 # names the question variables assign
        return False
    if len(n) <= 2 and "function" not in e:
        return True
    return n[-1:].isdigit()


def _student_calls(n, allowed, forbidden, qv_names):
    """stack_cas_security::is_allowed_to_call for a student."""
    e = security_map().get(n) or {}
    sec = e.get("function", "-")
    if sec == "f" or n in forbidden:
        return False
    if sec == "s":
        return True
    if n in qv_names:
        return False
    if n in allowed:
        return True
    if n == "In":
        return False
    return len(n) <= 2


def student_name_allowed(name, allowed=(), forbidden=(), qv_names=(), units=False):
    """Whether STACK accepts this name as a variable in a student's answer: as a whole, or - if not -
    each part between underscores (998_security.filter.php; a part may also be a function name a
    student may call)."""
    return not _student_name_errors(name, set(allowed), set(forbidden), set(qv_names), units)


def _student_name_errors(name, allowed, forbidden, qv_names, units):
    if _student_reads(name, allowed, forbidden, qv_names, units):
        return []
    parts = name.split("_")
    if len(parts) == 1:
        return [name]
    return [x for x in dict.fromkeys(parts) if x and not (_student_reads(x, allowed, forbidden, qv_names, units) or
                                                          (x != name and _student_calls(x, allowed, forbidden, qv_names)))]


def student_word_errors(inp, value, qv_names, units=False):
    """STACK's messages for the names of a student's answer that STACK rejects ("Forbidden function: f.",
    "Forbidden variable or constant: x."): functions first, then variables, as STACK reports them.
    Checks the input's allowed and forbidden words, the names the question variables assign, STACK's
    security list, units (units mode) and the rule that other names need at most two characters or a
    digit at the end; names with underscores part by part."""
    allowed, forbidden = word_list(inp.get("allowwords")), word_list(inp.get("forbidwords"))
    code = re.sub(r'"(?:[^"\\]|\\.)*"', '""', value or "")
    out = []
    for m in re.finditer(r"(?<![A-Za-z0-9_%])([A-Za-z%_][A-Za-z0-9_%]*)\s*\(", code):
        n = m.group(1)
        if not _student_calls(n, allowed, forbidden, qv_names):
            out.append("Forbidden function: %s." % n)
    for m in re.finditer(r"(?<![A-Za-z0-9_%])([A-Za-z%_][A-Za-z0-9_%]*)(?![A-Za-z0-9_%]|\s*\()", code):
        for n in _student_name_errors(m.group(1), allowed, forbidden, qv_names, units):
            out.append("Forbidden variable or constant: %s." % n)
    return list(dict.fromkeys(out))


_NUM = r"(-?\s*[0-9.]+(?:[eE][-+]?[0-9]+)?)"


def plain_tans(raw):
    """The model answer as a student would type it: STACK's display functions of a number
    (dispdp/dispsf evaluate to displaydp(x, n), scientific_notation to displaysci(m, n, e)) become
    the number they show - "TAns" fills the input with it."""
    if raw is None:
        return raw

    def dp(m):
        try:
            return "%.*f" % (int(m.group(2)), float(m.group(1).replace(" ", "")))
        except ValueError:
            return m.group(0)

    def sci(m):
        try:
            return "%.*fE%d" % (int(m.group(2)), float(m.group(1).replace(" ", "")), int(m.group(3)))
        except ValueError:
            return m.group(0)
    out = re.sub(r"displaydp\(\s*%s\s*,\s*(\d+)\s*\)" % _NUM, dp, raw)
    return re.sub(r"displaysci\(\s*%s\s*,\s*(\d+)\s*,\s*(-?\d+)\s*\)" % _NUM, sci, out)


MCQ_TYPES = ("dropdown", "radio", "checkbox")


def mcq_value(inp, raw):
    """The Maxima expression of a choice input's answer: the value of the chosen entry (dropdown,
    radio) or the list of the ticked ones (checkbox, raw: JSON list of the values)."""
    if inp.get("type") == "checkbox":
        import json
        try:
            vals = json.loads(raw)
        except ValueError:
            vals = []
        return "[%s]" % ",".join(vals)
    return raw.strip()


def allows_empty(inp):
    """Extra option allowempty: a blank answer is valid (STACK's input options)."""
    return "allowempty" in [o.strip().lower() for o in (inp.get("options") or "").split(",")]


def empty_value(inp):
    """The value of a blank input with allowempty (STACK doc, Input options): EMPTYANSWER,
    "" for string inputs, [EMPTYANSWER] for textarea/equiv, [] for checkboxes."""
    t = inp.get("type")
    if t in ("string", "notes"):
        return '""'
    if t in ("textarea", "equiv"):
        return "[EMPTYANSWER]"
    if t == "checkbox":
        return "[]"
    return "EMPTYANSWER"


def prt_required_inputs(prt, input_names):
    used = set(IDENT.findall(prt["feedbackvariables"]))
    for n in prt["nodes"]:
        used |= set(IDENT.findall(" ".join([n["sans"], n["tans"], n["testoptions"]])))
    return [i for i in input_names if i in used]


def kill_code(names):
    """Maxima code removing the names of an earlier run: meclib_kill() (meclib_kill.lisp, loaded by
    the session) is kill() without Maxima's option variables - kill(simp) breaks Maxima 5.48.1."""
    return "meclib_kill('[%s])$" % ",".join(names)


def tick(label):
    """Maxima code that records the time at this point (the segment before it is "label")."""
    return 'meclib_out("tick", sconcat(%s, "|", string(elapsed_real_time())))$' % mstring(label)


def timing(results):
    """[[label, seconds], ...] of the segments between the ticks, in order."""
    out, last = [], None
    for t in results.get("tick", []):
        label, _, val = t.rpartition("|")
        try:
            v = float(val)
        except ValueError:
            continue
        if last is not None and label != "start":
            out.append([label, round(v - last, 3)])
        last = v
    return out


def prt_code(prt, raw_by_input, default_penalty, lang_de, lang_en, includes_resolver, others=()):
    """Maxima code evaluating one PRT like STACK's compiled PRT function (stack/prt.class.php):
    feedback variables, then the nodes from the first one along the true/false branches,
    answer test, score and penalty per branch, feedback castext of the branches taken."""
    P = prt["name"]
    tag = re.sub(r"[^A-Za-z0-9]", "_", P)
    v = lambda name: "%%_P_%s_%s" % (tag, name)
    code = ['print("@@PRT %s@@")$' % P]
    if others:
        code.append(kill_code(others))
    code.append("simp: %s$" % ("true" if prt["autosimplify"] else "false"))
    code.append("%stack_prt_stop_p: false$")   # STACK: set false before the feedback variables
    fvnames = []
    for k, (stmt, line, _ins) in enumerate(split_statements(prt["feedbackvariables"])):
        clean = strip_comments(stmt)
        if not clean.strip():
            continue
        bad = forbidden_identifiers(clean)
        if bad:
            code.append('print(%s)$' % mstring("@@PRTERR feedback variables, line %d: %s@@" % (line, forbidden_message(bad))))
            continue
        for nm in assigned_names(clean):
            if nm not in fvnames:
                fvnames.append(nm)
        clean = includes_resolver(clean)
        code.append('print("@@PRTST@@")$')
        code.append('if errcatch(eval_string(%s)) = [] then print("@@PRTERR feedback variables, line %d@@")$'
                    % (mstring(clean + "$"), line))
    # values of the feedback variables (as for the question variables), before the nodes run
    for nm in fvnames:
        code.append('block([%%_v: errcatch(string(%s)), %%_t: errcatch(fb_tmpl_tostring(%s))],'
                    ' if %%_v # [] then meclib_out(%s, %%_v[1]), if %%_t # [] then meclib_out(%s, %%_t[1]))$'
                    % (nm, nm, mstring("prtvar:%s:%s" % (P, nm)), mstring("prttex:%s:%s" % (P, nm))))
    code.append('print("@@PRTST@@")$')
    code.append(tick("PRT %s: feedback variables" % P))
    nodes = {n["name"]: n for n in prt["nodes"]}
    targets = {n[b + "nextnode"] for n in prt["nodes"] for b in ("true", "false")}
    roots = [n["name"] for n in prt["nodes"] if n["name"] not in targets]
    root = roots[0] if roots else (prt["nodes"][0]["name"] if prt["nodes"] else "-1")
    code.append("simp: true$")
    # %stack_prt_stop_p true after the feedback variables: the PRT bails out (no score, no
    # penalty, no feedback, answer note "<name>-bail"), as STACK's compiled PRT
    code.append('if %%stack_prt_stop_p = true then meclib_out(%s, "1")$' % mstring("prt:%s:bail" % P))
    code += ["%s: if %%stack_prt_stop_p = true then \"-1\" else %s$" % (v("node"), mstring(root)), "%s: 0$" % v("score"), "%s: 0$" % v("pen"),
             "%s: []$" % v("path"), "%s: []$" % v("fb"), "%s: []$" % v("atfb"), "%s: 0$" % v("guard")]
    branches = []
    for n in prt["nodes"]:
        opt_req, at_simp, raw_req = AT_PROPS.get(n["answertest"], (bool(n["testoptions"].strip()), True, False))
        args = [n["sans"] or '""', n["tans"] if n["tans"].strip() else '""']
        if opt_req is True or (opt_req == "optional" and n["testoptions"].strip()):
            args.append("ev(%s, simp)" % (n["testoptions"].strip() or "0"))
        if raw_req:
            args.append(mstring(raw_by_input.get(n["sans"].strip(), "")) if n["sans"].strip() in raw_by_input else "false")
        at = "AT%s(%s)" % (n["answertest"], ", ".join(args))
        # the route for the page (node values in the PRT graph and the test details): per node
        # visited its name, SAns and TAns (LaTeX and Maxima form), the result, the answer test's
        # own note and the score after the branch
        key = lambda k: mstring("prt:%s:trace:%s" % (P, k))
        show = lambda ex, k: ("block([%%_x: errcatch(%s)], if %%_x = [] then (meclib_out(%s, \"?\"), meclib_out(%s, \"?\"))"
                              " else (meclib_out(%s, fb_tmpl_tostring(%%_x[1])), meclib_out(%s, string(%%_x[1]))))"
                              % (ex, key(k), key(k + "raw"), key(k), key(k + "raw")))
        body = ['print("@@PRTST@@")', "meclib_out(%s, %s)" % (key("node"), mstring(n["name"])),
                show(args[0], "sans"), show(args[1], "tans"),
                "simp: %s" % ("true" if at_simp else "false"),
                "%%_t: errcatch(%s)" % at, "simp: true",
                "meclib_out(%s, if %%_t = [] then \"error\" else string(%%_t[1][2]))" % key("result"),
                "meclib_out(%s, if %%_t = [] or length(%%_t[1]) < 3 then \"\" else if stringp(%%_t[1][3]) then %%_t[1][3] else string(%%_t[1][3]))" % key("atnote")]

        def branch(b):
            score = (n[b + "score"] or "0").strip()
            mode = n[b + "scoremode"] or "="
            pen = (n[b + "penalty"] or "").strip() or default_penalty
            upd = {"=": "%s: %s" % (v("score"), score), "+": "%s: %s + (%s)" % (v("score"), v("score"), score),
                   "-": "%s: %s - (%s)" % (v("score"), v("score"), score)}.get(mode, "%s: %s" % (v("score"), score))
            parts = [upd, "%s: %s" % (v("pen"), pen),
                     "%s: append(%s, [%s])" % (v("path"), v("path"), mstring(n[b + "answernote"]))]
            fb = n[b + "feedback"] or ""
            if fb.strip():
                md = n[b + "format"] == "markdown"
                fb = normalize_block_tags(fb)
                src = mark_html_blocks(fb) if md else fb
                parts.append("fb_tmpl_md: %s" % ("true" if md else "false"))
                parts.append("%%_c: errcatch(castext(%s))" % mstring(src))
                parts.append("fb_tmpl_md: false")
                parts.append("if %%_c # [] then %s: append(%s, [[%s, %%_c[1]]]) else print(%s)"
                             % (v("fb"), v("fb"), mstring(n[b + "format"]),
                                mstring("@@PRTERR feedback castext of node %s (%s)@@" % (int(n["name"]) + 1 if n["name"].isdigit() else n["name"], b))))
            parts.append("%s: %s" % (v("node"), mstring(n[b + "nextnode"] or "-1")))
            return "(" + ", ".join(parts) + ")"
        quiet = n["quiet"] == "1"
        body.append("if %%_t = [] then (print(%s), %s: \"-1\") else (%%_t: %%_t[1]%s, if %%_t[2] = true then %s else %s)"
                    % (mstring("@@PRTERR answer test of node %s: %s@@" % (int(n["name"]) + 1 if n["name"].isdigit() else n["name"], at)),
                       v("node"),
                       "" if quiet else ", if length(%%_t) > 3 and stringp(%%_t[4]) and slength(%%_t[4]) > 0 then %s: append(%s, [%%_t[4]])" % (v("atfb"), v("atfb")),
                       branch("true"), branch("false")))
        body.append("meclib_out(%s, string(%s))" % (key("score"), v("score")))
        branches.append("if %s = %s then (%s)" % (v("node"), mstring(n["name"]), ", ".join(body)))
    loop = " elseif ".join(b[3:] for b in branches) if branches else "true then 0"
    code.append("while %s # \"-1\" and %s < 100 do (%s: %s + 1, if %s else %s: \"-1\")$"
                % (v("node"), v("guard"), v("guard"), v("guard"), loop, v("node")))
    code.append("%s: ev(float(round(max(min(%s, 1.0), 0.0)*1000)/1000), simp)$" % (v("score"), v("score")))
    code.append('meclib_out(%s, string(%s))$' % (mstring("prt:%s:score" % P), v("score")))
    # as STACK (prt.class.php, prt.evaluatable.class.php): the penalty rounded like the score,
    # and 0 if the score is 1
    code.append('meclib_out(%s, string(if %s = 1.0 then 0.0 else ev(float(round(max(min(%s, 1.0), 0.0)*1000)/1000), simp)))$'
                % (mstring("prt:%s:penalty" % P), v("score"), v("pen")))
    code.append('meclib_out(%s, simplode(%s, " | "))$' % (mstring("prt:%s:notes" % P), v("path")))
    code.append('for %%_f in %s do (meclib_out(%s, %%_f[1]), meclib_out(%s, stack_resolve_lang(%%_f[2], %s)),'
                ' meclib_out(%s, stack_resolve_lang(%%_f[2], %s)))$'
                % (v("fb"), mstring("prt:%s:fbformat" % P), mstring("prt:%s:fb:de" % P), mstring(lang_de),
                   mstring("prt:%s:fb:en" % P), mstring(lang_en)))
    code.append('for %%_f in %s do meclib_out(%s, %%_f)$' % (v("atfb"), mstring("prt:%s:atfb" % P)))
    code.append(tick("PRT %s: nodes" % P))
    return code


def unsafe_expr(expr):
    """Why a test expression cannot go into the generated Maxima code, or None: a ; or $ outside
    strings would end the statement and break the rest of the run (e.g. a graphic's answer
    [0;0;...] in decimal-comma syntax), as would an unclosed string, bracket or comment."""
    code = re.sub(r'"(?:\\.|[^"\\])*"', '""', expr)
    if re.search(r"[;$]", code):
        return "; or $ in the expression"
    return incomplete_code(expr)


def test_inputs(data, test_exprs):
    """{input: expression} of the test mode of the page: the inputs whose answer is a CAS
    expression with question variables (not choice, string and notes inputs; not blank). A matrix
    input comes as one expression, e.g. matrix([FC3[1,1]],[FC3[2,1]],[FC3[3,1]]) or FC3."""
    itype = {i["name"]: i.get("type") for i in data["inputs"]}
    return {n: e for n, e in (test_exprs or {}).items()
            if n in itype and itype[n] not in MCQ_TYPES + ("string", "notes") and str(e).strip()}


def cas_expr(expr):
    """Maxima code that evaluates an expression of the question (model answer, question test input)
    from a string: errcatch(eval_string(...)) also catches its syntax errors, which would stop the
    whole Maxima run if the expression were pasted as code (errcatch does not catch parse errors;
    TM3 09 02, 2026-11-18). A failing expression gives errcatch's [] (not evaluable)."""
    return "eval_string(%s)" % mstring(expr)


def blockexternal(clean):
    """True for a statement that STACK moves out of the main block, before all other question
    variables: a call of ordergreat, orderless or stack_reset_vars ("blockexternal" in STACK's
    security map; stack/cas/keyval.class.php, compile()). The order of variables holds for the
    whole question then, and Maxima allows only one ordergreat per session without unorder()."""
    m = re.match(r"^\s*([A-Za-z_%][A-Za-z0-9_%]*)\s*\(", clean)
    return bool(m) and bool((security_map().get(m.group(1)) or {}).get("blockexternal"))


def order_code(statements, markers=True):
    """Maxima code at the start of a question's evaluation: unorder() (an ordergreat of an earlier
    evaluation in the same session - this question's or another's - would make the next one fail
    with "reordering is not allowed") and the blockexternal statements, as STACK runs them before
    the question variables. markers: errors as in evaluate() (@@QV k@@), else as in variant()
    (meclib_out "err"). Returns (code lines, indices of those statements)."""
    code, done = ["unorder()$"], set()
    for k, (stmt, line, _ins) in enumerate(statements):
        clean = strip_comments(stmt)
        if blockexternal(clean) and not forbidden_identifiers(clean):
            done.add(k)
            run = "%%_r: errcatch(eval_string(%s))$" % mstring(clean + "$")
            code += (['print("@@QV %d@@")$' % k, run, 'if %%_r = [] then print("@@QVERR %d@@")$' % k] if markers else
                     [run, 'if %%_r = [] then meclib_out("err", %s)$' % mstring("question variables, line %d" % line)])
    return code, done


def evaluate(session, data, seed, resolver, previous_names=(), answers=None, test_exprs=None):
    """Evaluates question variables, model answers and castext of a question in a Maxima
    session. Returns a dict for the preview page. test_exprs ({input: expression}, with answers):
    the test mode of the page - these inputs get the value of the expression, evaluated with the
    question variables like the inputs of a question test, as answer."""
    t0 = time.time()
    statements = split_statements(data["questionvariables"])
    names, includes, code = [], [], []
    if previous_names:
        code.append(kill_code(previous_names))
    first, done = order_code(statements)
    code += first
    code.append("simp: %s$" % ("true" if data["questionsimplify"] else "false"))
    code.append("stackfltsep: %s$" % mstring(data["decimals"]))
    code.extend(option_commands(data))
    if uses_units(data):    # as STACK: automatic unit declaration when inputs or tests use units
        code.append("stack_unit_si_declare(true)$")
    code.append("stack_randseed(%d)$" % seed)
    stmt_info = []
    skip_includes, include_sig = include_plan(session, data, resolver, previous_names)
    places = iter(missing_semicolons(data["questionvariables"]))    # one per inserted statement
    code.append(tick("start"))
    for k, (stmt, line, inserted) in enumerate(statements):
        clean = strip_comments(stmt)
        if inserted:
            _i, sline, scol = next(places, (None, line, None))
            stmt_info.append({"index": "s%d" % k, "line": sline, "ch": scol, "source": clean[:200],
                              "note": "no ; at the end of this line, STACK assumes one"})
        try:
            clean = INCLUDE.sub(lambda m: "true" if skip_includes else "load(%s)" % mpath(resolver.local_file(m.group(1))), clean)
            for m in INCLUDE.finditer(strip_comments(stmt)):
                includes.append(m.group(1))
        except ValueError as err:
            stmt_info.append({"index": k, "line": line, "source": clean[:200], "error": str(err)})
            continue
        bad = forbidden_identifiers(strip_comments(stmt))
        if bad:
            stmt_info.append({"index": k, "line": line, "source": clean[:200], "error": forbidden_message(bad)})
            continue
        m = ASSIGN.match(clean) or FUNDEF.match(clean)
        ml = LISTASSIGN.match(clean)          # [a, b]: rand([...]) assigns a and b
        for nm in [m.group(1)] if m else [x.strip() for x in ml.group(1).split(",")] if ml else []:
            if re.match(r"^[A-Za-z_%][A-Za-z0-9_%]*$", nm) and nm not in names:
                names.append(nm)
        stmt_info.append({"index": k, "line": line, "source": clean[:200]})
        if k in done:              # ordergreat etc.: run first (order_code)
            continue
        # each statement separately through eval_string(): a syntax error then only affects
        # this statement (in one batch file it would stop everything after it). The explicit
        # "$" is needed: without one, eval_string() appends a terminator only if the text
        # contains no ";" at all - a ";" inside a string literal then ends in a parse error.
        code.append('print("@@QV %d@@")$' % k)
        code.append("%%_r: errcatch(eval_string(%s))$" % mstring(clean + "$"))
        code.append('if %%_r = [] then print("@@QVERR %d@@")$' % k)
        code.append(tick("question variables, line %d" % line))
    code.append('print("@@QV-END@@")$')
    # values of the assigned variables (raw and as typeset), model answers, castext
    for name in names:
        code.append('block([%%_v: errcatch(string(%s)), %%_t: errcatch(fb_tmpl_tostring(%s))],'
                    ' if %%_v # [] then meclib_out(%s, %%_v[1]), if %%_t # [] then meclib_out(%s, %%_t[1]))$'
                    % (name, name, mstring("var:" + name), mstring("tex:" + name)))
    code.append(tick("values of the question variables"))
    security = security_findings(data)
    for inp in data["inputs"]:
        tans = inp.get("tans") or ""
        if tans.strip() and "model answer of %s" % inp["name"] not in security and inp.get("type") in MCQ_TYPES:
            # choice inputs: the model answer is the list [[value, correct, display], ...]; the
            # teacher's answer is the correct value (dropdown, radio) or the list of them (checkbox)
            pick = "%_l" if inp["type"] == "checkbox" else "first(%_l)"
            code.append('block([%%_v: errcatch(%s), %%_l], if %%_v # [] and listp(%%_v[1]) then ('
                        'meclib_out(%s, stackjson_stringify(map(lambda([%%_e], [string(%%_e[1]), string(is(second(%%_e) = true)),'
                        ' if length(%%_e) > 2 then (if stringp(%%_e[3]) then %%_e[3] else string(%%_e[3])) else "", tex1(%%_e[1])]), %%_v[1]))),'
                        ' %%_l: errcatch(mcq_correct(%%_v[1])), if %%_l # [] and %%_l[1] # [] then (%%_l: %%_l[1],'
                        ' meclib_out(%s, string(%s)), meclib_out(%s, fb_tmpl_tostring(%s)))))$'
                        % (cas_expr(tans), mstring("mcq:" + inp["name"]), mstring("tans:" + inp["name"]), pick,
                           mstring("tanstex:" + inp["name"]), pick))
            continue
        if tans.strip() and "model answer of %s" % inp["name"] not in security:
            code.append('block([%%_v: errcatch(%s)], if %%_v # [] then (meclib_out(%s, string(%%_v[1])),'
                        ' meclib_out(%s, fb_tmpl_tostring(%%_v[1]))))$'
                        % (cas_expr(tans), mstring("tans:" + inp["name"]), mstring("tanstex:" + inp["name"])))
    # matrix inputs: the size and the cells of the model answer (STACK takes the size of the
    # input grid from the model answer)
    for inp in data["inputs"]:
        if inp.get("type") == "matrix" and (inp.get("tans") or "").strip():
            code.append('block([%%_v: errcatch(%s)], if %%_v # [] and matrixp(%%_v[1]) then meclib_out(%s,'
                        ' stackjson_stringify(map(lambda([%%_r], map(string, %%_r)), args(%%_v[1])))))$'
                        % (cas_expr(inp["tans"]), mstring("mcells:" + inp["name"])))
    # syntax hints are castext too (e.g. {@meclib_h_unit@}, multilingual)
    langs_q = languages_used(data["questiontext"])
    for inp in data["inputs"]:
        hint = inp.get("syntaxhint") or ""
        if "syntax hint of %s" % inp["name"] in security:
            continue
        if "{@" in hint or "{#" in hint or "[[" in hint:
            code.append('block([%%_c: errcatch(castext(%s))], if %%_c # [] then (meclib_out(%s, stack_resolve_lang(%%_c[1], %s)),'
                        ' meclib_out(%s, stack_resolve_lang(%%_c[1], %s))))$'
                        % (mstring(hint), mstring("hint:de:" + inp["name"]), mstring(pick_lang("de", langs_q)),
                           mstring("hint:en:" + inp["name"]), mstring(pick_lang("en", langs_q))))
    # the inputs of the question tests: CAS expressions, evaluated with the question variables
    # (as STACK does); their values become the answers when a test runs (the page sends them
    # to Check like typed answers)
    # A choice input given its list of choices (e.g. sb_mcq, as STACK's default test does) means
    # its correct entries, as in STACK: the value of the first (dropdown, radio) or the list of
    # them (checkbox)
    itype = {i["name"]: i.get("type") for i in data["inputs"]}
    for qt in data.get("qtests", []):
        for name, expr in qt["inputs"].items():
            if not expr.strip() or forbidden_identifiers(expr) or unsafe_expr(expr):
                continue
            pick = ""
            if itype.get(name) in MCQ_TYPES:
                pick = (', if %%_v # [] and listp(%%_v[1]) and %%_v[1] # [] and every(listp, %%_v[1]) then %%_v: [%s]'
                        % ("mcq_correct(%_v[1])" if itype[name] == "checkbox" else "first(mcq_correct(%_v[1]))"))
            code.append('block([%%_v: errcatch(%s)]%s, if %%_v # [] then meclib_out(%s, string(%%_v[1])))$'
                        % (cas_expr(expr), pick, mstring("qt:%s:%s" % (qt["testcase"], name))))
    # test mode: the expressions evaluated as the inputs of question tests above, kept as strings
    # (%_tv_<input>, false if the expression fails) for answer_code()
    texprs = test_inputs(data, test_exprs) if answers is not None else {}
    for name, expr in texprs.items():
        if forbidden_identifiers(expr) or unsafe_expr(expr):
            code.append("%%_tv_%s: false$" % name)
            continue
        code.append('block([%%_v: errcatch(%s)], if %%_v # [] then (%%_tv_%s: string(%%_v[1]), meclib_out(%s, %%_tv_%s))'
                    ' else %%_tv_%s: false)$' % (cas_expr(expr), name, mstring("tv:" + name), name, name))
    code.append(tick("model answers, syntax hints"))
    texts = {"questiontext": data["questiontext"], "generalfeedback": data["generalfeedback"],
             "questionnote": data["questionnote"], "prtcorrect": data["prtcorrect"],
             "prtpartiallycorrect": data["prtpartiallycorrect"], "prtincorrect": data["prtincorrect"]}
    langs = languages_used(data["questiontext"])
    if_blocks = 0
    for key, txt in texts.items():
        if not txt.strip() or key in security:
            continue
        code.append('print("@@CT %s@@")$' % key)
        # Markdown texts: {@...@} escaped for Markdown, Markdown's math delimiters (as STACK)
        md = data["formats"].get(key) == "markdown"
        txt = normalize_block_tags(txt)
        if key == "questiontext":     # [[if]] blocks with all branches, marked for the preview
            txt, if_blocks = mark_if_blocks(txt)
        code.append('fb_tmpl_md: %s$' % ("true" if md else "false"))
        code.append('%%_c: errcatch(castext(%s))$' % mstring(mark_html_blocks(txt) if md else txt))
        code.append('fb_tmpl_md: false$')
        code.append('if %%_c = [] then print("@@CTERR %s@@") else (meclib_out(%s, stack_resolve_lang(%%_c[1], %s)),'
                    ' meclib_out(%s, stack_resolve_lang(%%_c[1], %s)))$'
                    % (key, mstring(key + ":de"), mstring(pick_lang("de", langs)),
                       mstring(key + ":en"), mstring(pick_lang("en", langs))))
        code.append(tick(key))
    checked = {}
    if answers is not None:
        code += answer_code(data, answers, langs, resolver, checked, names, texprs)
    stdout, results = session.run_with_results("\n".join(code))
    mark_includes(session, include_sig)

    # attribute Maxima's messages to the statement that produced them
    errors, messages = [], {}
    current = None
    for line in stdout.splitlines():
        m = re.match(r"\s*@@(QV|QVERR|CT|CTERR) ?(\S*)@@\s*$", line)
        if m:
            kind, arg = m.groups()
            if kind in ("QV", "CT"):
                current = (kind, arg)
            elif kind == "QVERR":
                errors.append(("QV", arg))
            elif kind == "CTERR":
                errors.append(("CT", arg))
            continue
        if line.strip() == "@@QV-END@@":
            current = None
            continue
        if current and line.strip():
            messages.setdefault(current, []).append(line.rstrip())
    for info in stmt_info:
        key = ("QV", str(info["index"]))
        if "error" not in info and key in [e for e in errors]:
            info["error"] = "\n".join(messages.get(key, [])) or "error"
        elif key in messages:
            info["output"] = "\n".join(messages[key])
    castext_errors = dict(security)
    castext_errors.update({arg: "\n".join(messages.get(("CT", arg), [])) or "error" for kind, arg in errors if kind == "CT"})
    # Maxima's syntax errors name no place ("Premature termination of input at $."): name the
    # {@...@} that is incomplete, if one is
    for key, msg in list(castext_errors.items()):
        if key in texts and "syntax error" in msg.lower():
            details = castext_syntax_details(texts[key])
            if details:
                castext_errors[key] = "\n".join(details) + "\n(Maxima: " + msg.strip() + ")"

    def first(key):
        text = results.get(key, [None])[0]
        # markers of mark_html_blocks() left over where an HTML block and an [[if]] overlap
        return text.replace("[[htmlformat]]", "").replace("[[/htmlformat]]", "") if text else text

    return {
        "seed": seed,
        "seconds": round(time.time() - t0, 2),
        "statements": [s for s in stmt_info if "error" in s or "output" in s or "note" in s],
        "variables": [{"name": n, "raw": first("var:" + n), "tex": first("tex:" + n)} for n in names],
        "names": names,
        "includes": includes,
        "inputs": [dict(inp, tans_raw=plain_tans(first("tans:" + inp["name"])), tans_tex=first("tanstex:" + inp["name"]),
                        hint_de=first("hint:de:" + inp["name"]), hint_en=first("hint:en:" + inp["name"]),
                        mcells=matrix_cells(first("mcells:" + inp["name"])), choices=mcq_choices(first("mcq:" + inp["name"])))
                   for inp in data["inputs"]],
        "texts": {key: {"de": first(key + ":de"), "en": first(key + ":en")} for key in texts if texts[key].strip()},
        "qtests": [dict(qt, values={n: plain_tans(first("qt:%s:%s" % (qt["testcase"], n))) for n in qt["inputs"]})
                   for qt in data.get("qtests", [])],
        "castext_errors": castext_errors,
        "if_blocks": if_blocks,
        "languages": langs,
        "picked": {"de": pick_lang("de", langs), "en": pick_lang("en", langs)},
        "check": check_results(checked, results, stdout, data) if answers is not None else None,
        "timing": timing(results),
        "includes_reused": bool(skip_includes),
        "includes_note": getattr(session, "include_note", ""),
        # which inputs each PRT reads (feedback variables, SAns, TAns, options): matrix in the Tests column
        "prtinputs": {p["name"]: prt_required_inputs(p, [i["name"] for i in data["inputs"]]) for p in data["prts"]},
        # names to kill before the next evaluation in the same Maxima session
        "kill": names + ([i["name"] for i in data["inputs"]] if answers is not None else []) +
                ["%_tv_" + n for n in texprs] + (
            [n for p in data["prts"] for n in fv_names(p)] if answers is not None else []),
    }


RANDOM_WORD = re.compile(r"(?<![A-Za-z0-9_%])(rand\w*|multiselqn\w*|stack_seed)")


def is_random(data):
    """Whether STACK treats the question as randomised (has_random_variants() in question.php):
    a word of the question variables that begins with rand, multiselqn or stack_seed. STACK
    4.14.0 and earlier do not look into included libraries."""
    code = re.sub(r'"(?:\\.|[^"\\])*"', '""', strip_comments(data.get("questionvariables") or ""))
    return bool(RANDOM_WORD.search(code))


_INCLUDE_NAMES = {}     # (path, checksum) -> names an include file defines


def file_sum(path):
    """Checksum of a file's content: a file fetched again from GitHub with the same content is
    the same include (its time changes with every fetch)."""
    return hashlib.sha1(Path(path).read_bytes()).hexdigest()


def include_names(path):
    """Names that a Maxima file assigns or defines as functions at the top level."""
    key = (str(path), file_sum(path))
    if key not in _INCLUDE_NAMES:
        names = set()
        for st, _l, _i in split_statements(open(path, encoding="utf-8", errors="replace").read()):
            c = strip_comments(st)
            m = ASSIGN.match(c) or FUNDEF.match(c)
            if m:
                names.add(m.group(1))
        _INCLUDE_NAMES[key] = names
    return _INCLUDE_NAMES[key]


def question_names(src):
    """Names the question variables assign or define as functions."""
    out = set()
    for st, _l, _i in split_statements(src):
        c = strip_comments(st)
        m = ASSIGN.match(c) or FUNDEF.match(c)
        ml = LISTASSIGN.match(c)
        out.update([m.group(1)] if m else [x.strip() for x in ml.group(1).split(",")] if ml else [])
    return out


def include_plan(session, data, resolver, previous_names=()):
    """Whether the stack_include files of the question variables are already loaded in this
    session, unchanged: then a run can leave them out (kill() before a run only removes the
    question's own names, the definitions of the includes stay). They are loaded again when a
    file changed (or another one is included), and when the question - now or in the run before -
    assigns a name an include defines (e.g. redefines one of its functions): kill() would have
    removed it, or the question's definition would stay for the next run.
    The file's content counts (a checksum), not its time. session.include_note says what was
    decided and why, for the messages of the page.
    Returns (skip, signature to record with mark_includes() after the run)."""
    sig = {}
    session.include_note = ""
    for st, _l, _i in split_statements(data["questionvariables"]):
        for m in INCLUDE.finditer(strip_comments(st)):
            try:
                path = resolver.local_file(m.group(1))
            except (ValueError, OSError):
                return False, None
            sig[m.group(1)] = (str(path), file_sum(path))
    if not sig:
        return False, None
    loaded = getattr(session, "includes_loaded", None) or {}
    defined = set().union(*(include_names(p) for p, _t in sig.values()))
    clash = defined & (question_names(data["questionvariables"]) | set(previous_names))
    short = lambda u: u.rstrip("/").rsplit("/", 1)[-1]
    new = [short(u) for u in sig if u not in loaded]
    changed = [short(u) for u in sig if u in loaded and loaded[u] != sig[u]]
    if clash:
        session.include_note = "loaded again: the question variables assign %s, defined in the include" % ", ".join(sorted(clash))
    elif changed:
        session.include_note = "loaded again: %s changed" % ", ".join(changed)
    elif new:
        session.include_note = "loaded: %s (first time in this Maxima session)" % ", ".join(new)
    else:
        session.include_note = "reused: already loaded in this Maxima session, unchanged"
    return not (clash or changed or new), sig


def mark_includes(session, sig):
    if sig:
        session.includes_loaded = dict(getattr(session, "includes_loaded", None) or {}, **sig)


def variant(session, data, seed, resolver, previous_names=(), load_includes=True):
    """One variant for the survey of seeds: the question variables with this seed and the
    question note. load_includes=False leaves out the stack_include statements (loaded by the
    previous variant in the same session; kill() only removes the question's own names).
    load_includes=None: as include_plan() says. Returns ({seed, note: {de, en}, error}, names assigned)."""
    names, code = [], []
    include_sig = None
    if load_includes is None:
        skip, include_sig = include_plan(session, data, resolver, previous_names)
        load_includes = not skip
    if previous_names:
        code.append(kill_code(previous_names))
    statements = split_statements(data["questionvariables"])
    first, done = order_code(statements, markers=False)
    code += first
    code.append("simp: %s$" % ("true" if data["questionsimplify"] else "false"))
    code.append("stackfltsep: %s$" % mstring(data["decimals"]))
    code.extend(option_commands(data))
    if uses_units(data):
        code.append("stack_unit_si_declare(true)$")
    code.append("stack_randseed(%d)$" % seed)
    code.append(tick("start"))
    for k, (stmt, line, _ins) in enumerate(statements):
        clean = strip_comments(stmt)
        if k in done:              # ordergreat etc.: run first (order_code)
            continue
        if INCLUDE.search(clean) and not load_includes:
            continue
        # forbidden functions: checked in the statement as written - the load() that replaces
        # stack_include is itself forbidden in questions and would drop the include
        if forbidden_identifiers(clean):
            continue
        try:
            clean = INCLUDE.sub(lambda m: "load(%s)" % mpath(resolver.local_file(m.group(1))), clean)
        except ValueError:
            continue
        m = ASSIGN.match(clean) or FUNDEF.match(clean)
        ml = LISTASSIGN.match(clean)
        for nm in [m.group(1)] if m else [x.strip() for x in ml.group(1).split(",")] if ml else []:
            if re.match(r"^[A-Za-z_%][A-Za-z0-9_%]*$", nm) and nm not in names:
                names.append(nm)
        code.append("%%_r: errcatch(eval_string(%s))$" % mstring(clean + "$"))
        code.append('if %%_r = [] then meclib_out("err", %s)$' % mstring("question variables, line %d" % line))
        code.append(tick("question variables, line %d" % line))
    langs = languages_used(data["questiontext"])
    note = data.get("questionnote") or ""
    if note.strip():
        code.append('block([%%_c: errcatch(castext(%s))], if %%_c = [] then meclib_out("err", "question note") else ('
                    'meclib_out("note:de", stack_resolve_lang(%%_c[1], %s)), meclib_out("note:en", stack_resolve_lang(%%_c[1], %s))))$'
                    % (mstring(normalize_block_tags(note)), mstring(pick_lang("de", langs)), mstring(pick_lang("en", langs))))
    t0 = time.time()
    _stdout, results = session.run_with_results("\n".join(code))
    if load_includes:
        mark_includes(session, include_sig)
    first = lambda k: (results.get(k) or [""])[0]
    tm = timing(results)
    return ({"seed": seed, "note": {"de": first("note:de"), "en": first("note:en")},
             "error": "; ".join(results.get("err") or []),
             "time": {"wall": round(time.time() - t0, 3), "maxima": round(sum(x for _l, x in tm), 3),
                      "includes": bool(load_includes and include_sig),
                      "slow": sorted(tm, key=lambda x: -x[1])[:3]}}, names)


def run_tests(session, data, seed, resolver, previous_names=(), testcases=None, on_test=None, stop=None):
    """The question tests on one variant, in one session: the question variables once (Maxima
    run 1), then per test one short run - its inputs (CAS expressions, evaluated with the question
    variables as STACK does; a choice input given its list of choices means its correct entries)
    and the PRTs, as a Check in test mode. testcases: the tests to run (default all). on_test:
    called after each test with (testcase, check result, error of the question variables), for
    the progress of a test run. stop: asked before each test; if it returns true, the run ends
    there (the result has "cancelled": True and the tests done so far).
    Returns ({seed, error, tests: {testcase: check result as in evaluate()}}, names to kill)."""
    v, names = variant(session, dict(data, questionnote=""), seed, resolver, previous_names, None)
    langs = languages_used(data["questiontext"])
    inputs = [i["name"] for i in data["inputs"]]
    itype = {i["name"]: i.get("type") for i in data["inputs"]}
    fv_all = [n for p in data["prts"] for n in fv_names(p)]
    simp = "simp: %s$" % ("true" if data["questionsimplify"] else "false")
    out, used_tv, times, cancelled = {}, set(), {}, False
    for qt in data.get("qtests", []):
        if testcases is not None and qt["testcase"] not in testcases:
            continue
        if stop and stop():
            cancelled = True
            break
        exprs = {n: e for n, e in qt["inputs"].items() if n in itype and str(e).strip()}
        code = [kill_code(inputs + ["%_tv_" + n for n in sorted(used_tv)])] if inputs or used_tv else []
        code.append(simp)
        for n, e in exprs.items():
            used_tv.add(n)
            if forbidden_identifiers(e) or unsafe_expr(e):
                code.append("%%_tv_%s: false$" % n)
                continue
            pick = ""
            if itype[n] in MCQ_TYPES:
                pick = (', if %%_v # [] and listp(%%_v[1]) and %%_v[1] # [] and every(listp, %%_v[1]) then %%_v: [%s]'
                        % ("mcq_correct(%_v[1])" if itype[n] == "checkbox" else "first(mcq_correct(%_v[1]))"))
            # string(): Maxima source of the value; a string keeps its quotes (string("a") is a)
            code.append('block([%%_v: errcatch(%s)]%s, if %%_v # [] then (%%_tv_%s: if stringp(%%_v[1]) then '
                        'sconcat("\\"", ssubst("\\\\\\"", "\\"", %%_v[1]), "\\"") else string(%%_v[1]), meclib_out(%s, %%_tv_%s))'
                        ' else %%_tv_%s: false)$' % (cas_expr(e), pick, n, mstring("tv:" + n), n, n))
        checked = {}
        code.insert(0, tick("start"))
        code += answer_code(dict(data, specificfeedback=""), {}, langs, resolver, checked, names, exprs)
        code.append(tick("end"))
        t0 = time.time()
        stdout, results = session.run_with_results("\n".join(code))
        out[qt["testcase"]] = check_results(checked, results, stdout, data)
        if on_test:
            on_test(qt["testcase"], out[qt["testcase"]], v["error"])
        tm = timing(results)
        times[qt["testcase"]] = {"wall": round(time.time() - t0, 3), "maxima": round(sum(x for _l, x in tm), 3),
                                 "slow": sorted(tm, key=lambda x: -x[1])[:3]}
    kill = names + inputs + ["%_tv_" + n for n in sorted(used_tv)] + [n for n in fv_all if n not in names]
    res = {"seed": seed, "error": v["error"], "tests": out, "time": {"variables": v["time"], "tests": times}}
    if cancelled:
        res["cancelled"] = True
    return res, kill


# STACK's validation of a units input (stackunits.mac, stack_validate_units()): the answer must be
# number * units; a sum of quantities (12*kg+300*g), units alone, a missing or an extra unit make it
# invalid - the PRT does not run. Same checks with STACK's functions; "" if valid, else the note.
UNITS_CHECK = """meclib_units_check(%_e, %_t) := block([simp:false, %_sa, %_sb],
  if %_e = EMPTYANSWER then return(""),
  %_sa: stackunits_make(%_e), %_sb: stackunits_make(%_t),
  if is_simp(stack_units_nums(%_sa) = NULLNUM) then return("ATUnits_SA_only_units"),
  if not(emptyp(listofvars(stack_units_nums(%_sa)))) then return("ATUnits_SA_bad_units"),
  if is_simp(stack_units_units(%_sa) = NULLUNITS) and not(is_simp(stack_units_units(%_sb) = NULLUNITS))
    then return("ATUnits_SA_no_units"),
  if not(is_simp(stack_units_units(%_sa) = NULLUNITS)) and is_simp(stack_units_units(%_sb) = NULLUNITS)
    then return("ATUnits_SA_excess_units"),
  "")$"""
UNITS_NOTES = {
    "ATUnits_SA_only_units": "only units, no number",
    "ATUnits_SA_bad_units": "the units must be attached to a number by multiplication (e.g. 3.2*m/s); STACK accepts "
                            "no sum of quantities (12*kg+300*g) and no other names in the number",
    "ATUnits_SA_no_units": "no units, but the model answer has units",
    "ATUnits_SA_excess_units": "units, but the model answer has none",
}


def _accept_code(inp, n):
    """Maxima code after the answer n is read: valid (with its TeX) - for a units input only if
    STACK's units validation accepts it, else invalid with the note in ans:<n>:msg."""
    state, tex, msg = (mstring("ans:%s:%s" % (n, k)) for k in ("state", "tex", "msg"))
    ok = 'meclib_out(%s, "valid"), meclib_out(%s, fb_tmpl_tostring(%s))' % (state, tex, n)
    if inp.get("type") != "units":
        return ok
    tans = (inp.get("tans") or "").strip() or "0"
    return ('block([%%_u: errcatch(meclib_units_check(%s, %s))], if %%_u # [] and %%_u[1] # "" then '
            '(meclib_out(%s, "invalid"), meclib_out(%s, %%_u[1])) else (%s))' % (n, tans, state, msg, ok))


def answer_code(data, answers, langs, resolver, checked, qv_names=(), texprs=None):
    """Code for the student's answers (as STACK: simp:false, then name: value) and the PRTs
    whose inputs are all answered. Fills checked with what is evaluated. texprs: inputs of the
    test mode, whose answer is the value of an expression (%_tv_<input>, see evaluate()), read
    as a typed answer is read."""
    names = [i["name"] for i in data["inputs"]]
    raw_by_input = {n: answers.get(n, "") for n in names}
    code = ['print("@@ANSWERS@@")$', "simp: false$"]
    if any(i.get("type") == "units" for i in data["inputs"]):
        code.append(UNITS_CHECK)
    inputs = {}
    for inp in data["inputs"]:
        n = inp["name"]
        raw = raw_by_input[n]
        if texprs and n in texprs:
            inputs[n] = {"state": "?", "test": True}
            code.append('block([%%_p: []], if stringp(%%_tv_%s) then %%_p: errcatch(parse_string(%%_tv_%s)),'
                        ' if %%_p = [] then meclib_out(%s, "invalid") else (%s: %%_p[1], %s))$'
                        % (n, n, mstring("ans:%s:state" % n), n, _accept_code(inp, n)))
            continue
        if inp.get("type") == "matrix":
            mstate, value = matrix_answer(inp, raw, data["decimals"])
            if mstate != "ok":
                inputs[n] = {"state": mstate}
                continue
        elif not raw.strip():
            if not allows_empty(inp):
                inputs[n] = {"state": "blank"}
                continue
            value = empty_value(inp)     # allowempty: a blank answer is valid
            inputs[n] = {"state": "?", "value": value, "empty": True}
            code.append('%s: %s$' % (n, value))
            code.append('meclib_out(%s, "valid")$' % mstring("ans:%s:state" % n))
            continue
        elif inp.get("type") in MCQ_TYPES:
            value = mcq_value(inp, raw)
            if value == "[]" and not allows_empty(inp):     # no box ticked: not answered (STACK)
                inputs[n] = {"state": "blank"}
                continue
        else:
            value = student_value(inp, raw, data["decimals"])
            bad = (student_word_errors(inp, value, qv_names, uses_units(data))
                   if inp.get("type") not in ("string", "notes") else [])
            if bad:
                inputs[n] = {"state": "invalid", "value": value, "msg": " ".join(bad),
                             "hint": "STACK accepts in answers only names of at most two characters, names ending in a "
                                     "digit and names it knows, not the forbidden words of the input or the names of "
                                     "question variables; the input option \"allowed words\" allows more"}
                continue
        inputs[n] = {"state": "?", "value": value}
        code.append('block([%%_p: errcatch(parse_string(%s))], if %%_p = [] then meclib_out(%s, "invalid") else ('
                    '%s: %%_p[1], %s))$' % (mstring(value), mstring("ans:%s:state" % n), n, _accept_code(inp, n)))
    checked["inputs"] = inputs
    checked["prts"] = {}
    code.append(tick("answers"))
    # feedback variables of all PRTs (not question variables or inputs): killed before each PRT,
    # so that a PRT cannot use what another one computed - in STACK each PRT runs on its own
    fv_all = []
    for prt in data["prts"]:
        for n in fv_names(prt):
            if n not in fv_all and n not in qv_names and n not in names:
                fv_all.append(n)

    def includes(stmt):
        return INCLUDE.sub(lambda m: "load(%s)" % mpath(resolver.local_file(m.group(1))), stmt)
    for prt in data["prts"]:
        req = prt_required_inputs(prt, names)
        missing = [n for n in req if inputs[n]["state"] == "blank"]
        if missing:
            checked["prts"][prt["name"]] = {"skipped": "not answered: " + ", ".join(missing)}
            continue
        invalid = [n for n in req if inputs[n]["state"] == "invalid"]
        if invalid:        # rejected already here (question variable names): STACK does not run the PRT
            checked["prts"][prt["name"]] = {"skipped": "invalid answer: " + ", ".join(invalid)}
            continue
        checked["prts"][prt["name"]] = {"inputs": req}
        # an input that does not parse makes the PRT invalid (reported after the run), as in STACK
        code.append("simp: false$")
        code += prt_code(prt, raw_by_input, data.get("penalty") or "0.1", pick_lang("de", langs), pick_lang("en", langs), includes, fv_all)
    # specific feedback, shown below the question: STACK evaluates its CAS parts once when the
    # question starts (question.php, "CAS bits inside the specific feedback"), with the question
    # variables only - not the inputs, not the PRTs' feedback variables. The answers reach it
    # only through [[feedback:..]] of PRTs placed in it (filled in by the page).
    sfb = data.get("specificfeedback") or ""
    if sfb.strip():
        gone = fv_all + [n for n in names if n not in fv_all]
        if gone:
            code.append(kill_code(gone))
        code.append("simp: %s$" % ("false" if str(data.get("questionsimplify", "1")) == "0" else "true"))
        md = data["formats"].get("specificfeedback") == "markdown"
        code.append('fb_tmpl_md: %s$' % ("true" if md else "false"))
        code.append('%%_c: errcatch(castext(%s))$' % mstring(mark_html_blocks(sfb) if md else sfb))
        code.append('fb_tmpl_md: false$')
        code.append('if %%_c = [] then print("@@CTERR specificfeedback@@") else (meclib_out("sfb:de", '
                    'stack_resolve_lang(%%_c[1], %s)), meclib_out("sfb:en", stack_resolve_lang(%%_c[1], %s)))$'
                    % (mstring(pick_lang("de", langs)), mstring(pick_lang("en", langs))))
        code.append(tick("specific feedback"))
        checked["sfb"] = True
    return code


def fv_names(prt):
    out = []
    for st, _l, _i in split_statements(prt["feedbackvariables"]):
        for n in assigned_names(strip_comments(st)):
            if n not in out:
                out.append(n)
    return out


def prt_trace(results, name, prt):
    """The nodes a PRT visited (see prt_code): [{node (number from 1), answertest, options, sans,
    tans (LaTeX), sansraw, tansraw, result (true/false/error), atnote, score (after the
    branch), note (the branch's answer note)}]."""
    get = lambda k: results.get("prt:%s:trace:%s" % (name, k), [])
    nodes = {n["name"]: (k, n) for k, n in enumerate(prt["nodes"])}
    out = []
    for i, nd in enumerate(get("node")):
        k, n = nodes.get(nd, (None, {}))
        pick = lambda k2: (get(k2)[i] if i < len(get(k2)) else "")
        res = pick("result")
        out.append({"node": (k + 1) if k is not None else nd, "answertest": n.get("answertest", ""),
                    "options": n.get("testoptions", ""), "sansexpr": n.get("sans", ""), "tansexpr": n.get("tans", ""),
                    "sans": pick("sans"), "tans": pick("tans"), "sansraw": pick("sansraw"), "tansraw": pick("tansraw"),
                    "result": res, "atnote": pick("atnote"), "score": pick("score"),
                    "note": n.get(("true" if res == "true" else "false") + "answernote", "") if res in ("true", "false") else ""})
    return out


def check_results(checked, results, stdout, data):
    def first(key, default=None):
        return results.get(key, [default])[0]
    out = {"inputs": {}, "prts": {}}
    for n, info in checked["inputs"].items():
        state = first("ans:%s:state" % n, info["state"]) if info["state"] != "blank" else "blank"
        out["inputs"][n] = {"state": state, "tex": first("ans:%s:tex" % n), "value": info.get("value")}
        if info.get("test"):      # test mode: the value of the expression
            out["inputs"][n].update(test=True, value=first("tv:" + n))
            if state == "invalid" and not first("ans:%s:msg" % n):
                out["inputs"][n]["msg"] = "The expression cannot be evaluated with the question variables."
        if info.get("msg"):
            out["inputs"][n].update(msg=info["msg"], hint=info.get("hint"))
        note = first("ans:%s:msg" % n)
        if note:                  # STACK's units validation (UNITS_CHECK)
            out["inputs"][n].update(msg="%s: %s" % (note, UNITS_NOTES.get(note, "invalid")),
                                    hint="the units input of STACK accepts only number * units (stack_validate_units); "
                                         "the PRT does not run")
        if info.get("empty"):
            out["inputs"][n]["empty"] = True     # blank, valid by allowempty
    errors = {}
    current, said = None, []
    for line in stdout.splitlines():
        m = re.match(r"\s*@@PRT (.*)@@\s*$", line)
        if m:
            current, said = m.group(1), []; continue
        if re.match(r"\s*@@PRTST@@\s*$", line):
            said = []; continue
        m = re.match(r"\s*@@PRTERR (.*)@@\s*$", line)
        if m and current:
            # Maxima's own message (printed before the marker), e.g. "apply: subscript must be an integer"
            msg = " ".join(x.strip() for x in said if x.strip() and not x.strip().startswith("--"))
            errors.setdefault(current, []).append(m.group(1) + (": " + msg if msg and ":" not in m.group(1) else
                                                                ("\n" + msg if msg else "")))
            said = []; continue
        if current and not line.strip().startswith("@@"):
            said.append(line)
    prts = {p["name"]: p for p in data["prts"]}
    for name, info in checked["prts"].items():
        if "skipped" in info:
            out["prts"][name] = info; continue
        invalid = [n for n in info["inputs"] if out["inputs"][n]["state"] == "invalid"]
        fbf = results.get("prt:%s:fbformat" % name, [])
        res = {
            "score": first("prt:%s:score" % name), "penalty": first("prt:%s:penalty" % name),
            "notes": first("prt:%s:notes" % name, ""), "value": prts[name]["value"],
            "feedbackstyle": prts[name]["feedbackstyle"],
            "feedback": {"de": list(zip(fbf, results.get("prt:%s:fb:de" % name, []))),
                         "en": list(zip(fbf, results.get("prt:%s:fb:en" % name, [])))},
            # answer test feedback: STACK's message keys, e.g. stack_trans('ATAlgEquiv_SA_not_logic'); !NEWLINE!
            "testfeedback": [", ".join(re.findall(r"stack_trans\('([^']+)'", t)) or t
                             for t in results.get("prt:%s:atfb" % name, [])],
            "errors": errors.get(name, []),
            "variables": [{"name": n, "raw": first("prtvar:%s:%s" % (name, n)), "tex": first("prttex:%s:%s" % (name, n))}
                          for n in fv_names(prts[name])],
            "trace": prt_trace(results, name, prts[name]),
        }
        if invalid:
            res = {"skipped": "invalid input: " + ", ".join(invalid)}
        elif first("prt:%s:bail" % name):
            res = {"skipped": "bailed out (%%stack_prt_stop_p true): no score, no penalty, no feedback; note %s-bail" % name,
                   "bail": True, "variables": res["variables"], "errors": res["errors"]}
        out["prts"][name] = res
    if checked.get("sfb"):
        out["specificfeedback"] = {"de": first("sfb:de", ""), "en": first("sfb:en", ""),
                                   "format": data["formats"].get("specificfeedback", "html"),
                                   "error": "specific feedback: castext error" if "@@CTERR specificfeedback@@" in stdout else ""}
    return out


LANG_CODE = re.compile(r"\[\[\s*lang\s+code\s*=\s*['\"]([^'\"]*)['\"]")


def languages_used(text):
    langs = []
    for m in LANG_CODE.finditer(text or ""):
        for code in m.group(1).split(","):
            code = code.strip().lower().replace("-", "_")
            if code and code not in langs:
                langs.append(code)
    return langs


def pick_lang(lang, langs):
    """STACK's stack_multilang::pick_lang(): the user's language if the question text uses
    it, else 'other' if used, else the first language used. Without any [[lang]] block in
    the question text STACK sets no language at all, so no [[lang]] block (e.g. in the
    feedback functions' texts) is shown - returned here as ""."""
    if not langs:
        return ""
    if lang in langs:
        return lang
    return "other" if "other" in langs else langs[0]
