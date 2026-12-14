"""
Question files of the workbench: Moodle XML files in the user's own folders, read and written
back in place.

Writing changes only the fields that were edited, directly in the file text: the question is
located in the text, and only the content of the changed elements (and a changed format
attribute) is replaced. Everything else - order, indentation, CDATA sections, line endings,
elements the workbench does not know - stays as it is, so a version control diff shows just
the edits. ElementTree is used for reading only.

Safety: a write is refused if the file changed on disk since it was read (the client sends the
revision it knows, a hash of the file content); the first write after opening a file can make
a backup copy <file>.bak; files are written through a temporary file and renamed.
"""

import hashlib
import html
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATES = HERE / "templates"

QUESTION = re.compile(r'<question\s+type="([^"]*)"\s*>.*?</question>', re.S)
TEXT_FIELDS = ["questiontext", "generalfeedback", "specificfeedback", "questionnote", "questiondescription"]
INPUT_FIELDS = ["type", "tans", "boxsize", "strictsyntax", "insertstars", "syntaxhint", "syntaxattribute",
                "forbidwords", "allowwords", "forbidfloat", "requirelowestterms", "checkanswertype",
                "mustverify", "showvalidation", "options"]
FORMATS = ["html", "markdown", "moodle_auto_format", "plain_text"]
# question-level options (stack/options.class.php and the question form); value lists where fixed
OPTIONS = {
    "decimals": [".", ","], "multiplicationsign": ["dot", "cross", "onum", "none", "space"],
    "questionsimplify": ["1", "0"], "scientificnotation": ["*10", "E"], "assumepositive": ["0", "1"],
    "assumereal": ["0", "1"], "sqrtsign": ["1", "0"], "complexno": ["i", "j", "symi", "symj"],
    "inversetrig": ["cos-1", "acos", "arccos", "arsinh"], "logicsymbol": ["lang", "symbol"],
    "matrixparens": ["[", "(", "", "{", "|"], "defaultgrade": None, "penalty": None, "idnumber": None,
}


class ConflictError(Exception):
    """The file changed on disk since the client read it."""


# ---------------------------------------------------------------------- reading
def read_file(path):
    """(text, revision). The text keeps its line endings (newline="")."""
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    return text, revision(text)


def revision(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def spans(text):
    """[(start, end, type)] of all <question> elements, in document order."""
    return [(m.start(), m.end(), m.group(1)) for m in QUESTION.finditer(text)]


def list_questions(text):
    """[{index, name, type, category}] - index counts all <question> elements (as
    stack_question does), category questions are not listed but set the category."""
    out, category = [], ""
    for i, (a, b, qtype) in enumerate(spans(text)):
        el = ET.fromstring(text[a:b])
        if qtype == "category":
            category = _text(el, "category/text")
            continue
        out.append({"index": i, "name": _text(el, "name/text"), "type": qtype, "category": category})
    return out


def _text(el, path, default=""):
    found = el.find(path)
    return found.text if found is not None and found.text is not None else default


def question_span(text, index):
    s = spans(text)
    if not 0 <= index < len(s):
        raise ValueError("no question %d in this file" % index)
    return s[index]


def question_fields(text, index):
    """The editable fields of a STACK question as plain strings."""
    a, b, qtype = question_span(text, index)
    if qtype != "stack":
        raise ValueError("question %d is not a STACK question" % index)
    el = ET.fromstring(text[a:b])
    fields = {"name": _text(el, "name/text"), "questionvariables": _text(el, "questionvariables/text")}
    for key in TEXT_FIELDS:
        node = el.find(key)
        fields[key] = _text(el, key + "/text")
        fields[key + "_format"] = (node.get("format") if node is not None else None) or "html"
    fields["inputs"] = [{k: _text(inp, k) for k in ["name"] + INPUT_FIELDS} for inp in el.findall("input")]
    fields["prts"] = [prt_summary(p) for p in el.findall("prt")]
    fields["options"] = {k: _text(el, k) for k in OPTIONS if el.find(k) is not None}
    return fields


NODE_FIELDS = ("description", "answertest", "sans", "tans", "testoptions", "quiet",
               "truescoremode", "truescore", "truepenalty", "truenextnode", "trueanswernote",
               "falsescoremode", "falsescore", "falsepenalty", "falsenextnode", "falseanswernote")
PRT_FIELDS = ("value", "autosimplify", "feedbackstyle")


def prt_summary(p):
    """A PRT as plain strings (the PRT editor of the Questions page)."""
    nodes = []
    for n in p.findall("node"):
        node = {k: _text(n, k) for k in ("name",) + NODE_FIELDS}
        for br in ("true", "false"):
            fb = n.find(br + "feedback")
            node[br + "feedback"] = _text(n, br + "feedback/text")
            node[br + "feedback_format"] = (fb.get("format") if fb is not None else None) or "html"
        nodes.append(node)
    return {"name": _text(p, "name"), "value": _text(p, "value"), "autosimplify": _text(p, "autosimplify"),
            "feedbackstyle": _text(p, "feedbackstyle"), "feedbackvariables": _text(p, "feedbackvariables/text"),
            "nodes": nodes}


# ---------------------------------------------------------------------- writing
def _newline(text):
    return "\r\n" if text.count("\r\n") * 2 > text.count("\n") else "\n"


def encode_text(value, was_cdata):
    """Content of a <text> element: CDATA where the file had CDATA or where the value needs
    escaping (as Moodle writes it), plain text otherwise."""
    if was_cdata or re.search(r"[<>&]", value):
        return "<![CDATA[" + value.replace("]]>", "]]]]><![CDATA[>") + "]]>"
    return value


def encode_plain(value):
    return html.escape(value, quote=False)


def _decode(raw):
    """Element content as text (CDATA sections and entities resolved)."""
    return ET.fromstring("<x>" + raw + "</x>").text or ""


def _replace_text_child(q, tag, value, nl, fmt=None, first_only=True):
    """In question text q, sets <tag ...><text>value</text></tag>. Returns (q, changed)."""
    pat = re.compile(r"(<%s\b([^>]*)>\s*<text>)(.*?)(</text>)" % re.escape(tag), re.S)
    m = pat.search(q)
    if not m:
        empty = re.compile(r"(<%s\b([^>]*)>\s*)<text\s*/>" % re.escape(tag), re.S).search(q)
        if not empty:
            raise ValueError("element <%s> not found in the question" % tag)
        q = q[:empty.end(1)] + "<text></text>" + q[empty.end():]
        m = pat.search(q)
    raw = m.group(3)
    changed = False
    if _decode(raw).replace("\r\n", "\n") != value.replace("\r\n", "\n"):
        new = encode_text(value.replace("\r\n", "\n").replace("\n", nl), raw.lstrip().startswith("<![CDATA["))
        q = q[:m.start(3)] + new + q[m.end(3):]
        changed = True
    if fmt is not None:
        attrs = m.group(2)
        fm = re.search(r'format="([^"]*)"', attrs)
        current = fm.group(1) if fm else "html"
        if fmt != current:
            if fmt not in FORMATS:
                raise ValueError("unknown format %r" % fmt)
            newattrs = (attrs[:fm.start(1)] + fmt + attrs[fm.end(1):]) if fm else attrs + ' format="%s"' % fmt
            start = m.start(2)
            q = q[:start] + newattrs + q[start + len(attrs):]
            changed = True
    return q, changed


def _replace_simple(block, tag, value):
    """<tag>value</tag> inside block (first occurrence). Returns (block, changed)."""
    m = re.search(r"<%s>(.*?)</%s>|<%s\s*/>" % (tag, tag, tag), block, re.S)
    if not m:
        raise ValueError("element <%s> not found" % tag)
    current = _decode(m.group(1) or "")
    if current == value:
        return block, False
    return block[:m.start()] + "<%s>%s</%s>" % (tag, encode_plain(value), tag) + block[m.end():], True


def apply_changes(text, index, changes):
    """New file text with the changes applied to question index, and the list of changed fields.
    changes: {name?, questionvariables?, <textfield>?, <textfield>_format?, inputs?: [{name, ...}]}"""
    a, b, qtype = question_span(text, index)
    if qtype != "stack":
        raise ValueError("question %d is not a STACK question" % index)
    nl = _newline(text)
    q = text[a:b]
    changed = []
    if "name" in changes:
        q, c = _replace_text_child(q, "name", changes["name"], nl)
        changed += ["name"] if c else []
    if "questionvariables" in changes:
        q, c = _replace_text_child(q, "questionvariables", changes["questionvariables"], nl)
        changed += ["questionvariables"] if c else []
    for key in TEXT_FIELDS:
        if key in changes or key + "_format" in changes:
            if key not in changes:
                changes[key] = question_fields(text, index)[key]
            q, c = _replace_text_child(q, key, changes[key], nl, changes.get(key + "_format"))
            changed += [key] if c else []
    for tag, value in (changes.get("options") or {}).items():
        if tag not in OPTIONS:
            raise ValueError("unknown option %r" % tag)
        if OPTIONS[tag] is not None and value not in OPTIONS[tag]:
            raise ValueError("option %s: %r not allowed" % (tag, value))
        # only the question's own element: before the first <input>/<prt> (nodes have e.g. truepenalty)
        cut = min([i for i in (q.find("<input>"), q.find("<prt>")) if i >= 0] or [len(q)])
        head, tail = q[:cut], q[cut:]
        if re.search(r"<%s>.*?</%s>|<%s\s*/>" % (tag, tag, tag), head, re.S):
            head, c = _replace_simple(head, tag, value)
        else:   # missing in the file: add it before the inputs
            line = head.rfind("\n") + 1
            indent = re.match(r"[ \t]*", head[line:]).group(0) or "    "
            head, c = head[:line] + "%s<%s>%s</%s>%s" % (indent, tag, encode_plain(value), tag, nl) + head[line:], True
        q = head + tail
        if c:
            changed.append("option " + tag)
    for inp in changes.get("inputs", []):
        blocks = list(re.finditer(r"<input>.*?</input>", q, re.S))
        target = next((m for m in blocks if re.search(r"<name>%s</name>" % re.escape(inp["name"]), m.group(0))), None)
        if target is None:
            raise ValueError("input %r not found" % inp["name"])
        block = target.group(0)
        for k in INPUT_FIELDS:
            if k in inp and inp[k] is not None:
                block, c = _replace_simple(block, k, str(inp[k]))
                if c:
                    changed.append("input %s: %s" % (inp["name"], k))
        q = q[:target.start()] + block + q[target.end():]
    for pc in changes.get("prts", []):
        q, c = _apply_prt(q, pc, nl)
        changed += c
    return text[:a] + q + text[b:], changed


def write_file(path, text, expected_rev, backup=False):
    """Writes text to path unless the file changed since expected_rev. Returns the new revision."""
    path = Path(path)
    if path.exists():
        current, rev = read_file(path)
        if expected_rev is not None and rev != expected_rev:
            raise ConflictError("the file was changed outside the workbench")
        if backup:
            Path(str(path) + ".bak").write_text(current, encoding="utf-8", newline="")
    elif expected_rev is not None:
        raise ConflictError("the file no longer exists")
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="")
    os.replace(tmp, path)
    return revision(text)


def save_changes(path, index, changes, expected_rev, backup=False):
    text, rev = read_file(path)
    if rev != expected_rev:
        raise ConflictError("the file was changed outside the workbench")
    new, changed = apply_changes(text, index, changes)
    if not changed:
        return {"rev": rev, "changed": [], "saved": False}
    return {"rev": write_file(path, new, rev, backup), "changed": changed, "saved": True}


# ---------------------------------------------------------------------- inputs and PRTs
# Kinds offered by the "Input ..." dialog of the Questions page, with the defaults of the meclib
# wiki pages (fb_unit - also for numbers without unit, fb_number is obsolete - fb_vars; multilingual syntax hints meclib_h_* from fb_value.mac,
# wiki page "Multilingual questions"). X is the name given in the dialog: input S_X,
# PRT X, teacher's answer X (a question variable).
INPUT_KINDS = {
    "units": {
        "input": {"type": "units", "boxsize": "8", "insertstars": "3", "syntaxhint": "{@meclib_h_unit@}",
                  "syntaxattribute": "1", "forbidfloat": "0", "mustverify": "1", "showvalidation": "3"},
        "prt": {"autosimplify": "0", "answertest": "UnitsRelative", "options": True,
                "true": "{@fb_unit(%(s)s, %(t)s, 0)@}", "false": "{@fb_unit(%(s)s, %(t)s, %(tol)s)@}"},
    },
    "number": {
        "input": {"type": "numerical", "boxsize": "8", "insertstars": "0", "syntaxhint": "{@meclib_h_number@}",
                  "syntaxattribute": "1", "forbidfloat": "0", "mustverify": "1", "showvalidation": "3"},
        "prt": {"autosimplify": "1", "answertest": "NumRelative", "options": True,
                "true": "{@fb_unit(%(s)s, %(t)s, 0)@}", "false": "{@fb_unit(%(s)s, %(t)s, %(tol)s)@}"},
    },
    "expression": {
        "input": {"type": "algebraic", "boxsize": "15", "insertstars": "3", "syntaxhint": "{@meclib_h_alg@}",
                  "syntaxattribute": "1", "forbidfloat": "1", "mustverify": "1", "showvalidation": "3"},
        "prt": {"autosimplify": "1", "answertest": "AlgEquiv", "options": False,
                "true": "{@fb_vars(%(s)s, %(t)s)@}", "false": "{@fb_vars(%(s)s, %(t)s)@}"},
    },
    # expression with rounded coefficients: numbers compared one by one with a relative tolerance
    "floats": {
        "input": {"type": "algebraic", "boxsize": "15", "insertstars": "3", "syntaxhint": "{@meclib_h_alg@}",
                  "syntaxattribute": "1", "forbidfloat": "0", "mustverify": "1", "showvalidation": "3"},
        "prt": {"autosimplify": "1", "answertest": "AlgEquiv", "options": False, "sans": "isOK", "tans": "true",
                "fv": "[txt, isOK]: fb_floats(%(s)s, %(t)s, %(tol)s);",
                "true": "{@txt@}", "false": "{@txt@}"},
    },
    # matrix inputs: grid size from the model answer; element-wise feedback (fb_value.mac)
    "matrix": {
        "input": {"type": "matrix", "boxsize": "4", "insertstars": "3", "syntaxhint": "",
                  "syntaxattribute": "0", "forbidfloat": "0", "mustverify": "1", "showvalidation": "3"},
        "prt": {"autosimplify": "1", "answertest": "AlgEquiv", "options": False, "sans": "isOK", "tans": "true",
                "fv": "[txt, isOK]: fb_unit_matrix(%(s)s, %(t)s, %(tol)s%(lab)s);",
                "true": "{@txt@}", "false": "{@txt@}"},
    },
    # symbolic vectors: fb_floats() per element (terms, signs, factors, units); decimal numbers
    # allowed, as fb_floats() needs them; the answer test compares exactly (tolerance 0)
    "matrixexpr": {
        "input": {"type": "matrix", "boxsize": "8", "insertstars": "3", "syntaxhint": "",
                  "syntaxattribute": "0", "forbidfloat": "0", "mustverify": "1", "showvalidation": "3"},
        "prt": {"autosimplify": "1", "answertest": "AlgEquiv", "options": False,
                "fv": "[txt, isOK]: fb_floats_matrix(%(s)s, %(t)s, 0%(lab)s);",
                "true": "{@txt@}", "false": "{@txt@}"},
    },
    # choice inputs: the model answer is the list [[value, correct, display], ...]; the PRT
    # compares with the (first) correct value; no feedback text, the choice speaks for itself
    "dropdown": {
        "input": {"type": "dropdown", "boxsize": "15", "insertstars": "0", "syntaxhint": "",
                  "syntaxattribute": "0", "forbidfloat": "0", "mustverify": "0", "showvalidation": "0"},
        "prt": {"autosimplify": "1", "answertest": "AlgEquiv", "options": False, "tans": "mcq_correct(%(t)s)[1]",
                "true": "", "false": ""},
    },
    "radio": {
        "input": {"type": "radio", "boxsize": "15", "insertstars": "0", "syntaxhint": "",
                  "syntaxattribute": "0", "forbidfloat": "0", "mustverify": "0", "showvalidation": "0"},
        "prt": {"autosimplify": "1", "answertest": "AlgEquiv", "options": False, "tans": "mcq_correct(%(t)s)[1]",
                "true": "", "false": ""},
    },
}
CHOICE_KINDS = ("dropdown", "radio")


def split_top(s):
    """Splits s at commas outside brackets."""
    parts, depth, cur = [], 0, ""
    for ch in s:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return [p.strip() for p in parts if p.strip()]


def matrix_labels(labels):
    """Component labels of the dialog as the labels argument of fb_unit_matrix/fb_floats_matrix:
    empty -> "" (default x, y, z), "index" -> ', "index"', else a list of quoted symbols
    ('x_A) or strings, e.g. 'x_A, y_A' -> ", ['x_A, 'y_A]"."""
    labels = (labels or "").strip()
    if not labels or labels == "xyz":
        return ""
    if labels == "index":
        return ', "index"'
    items = []
    for it in split_top(labels):
        if it.startswith('"') or it.startswith("'"):
            items.append(it)
        else:
            items.append("'" + it)
    return ", [" + ", ".join(items) + "]"


NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


def input_block(name, kind, tans, nl, indent="    "):
    spec = dict(INPUT_KINDS[kind]["input"])
    fields = [("name", name), ("type", spec["type"]), ("tans", tans), ("boxsize", spec["boxsize"]),
              ("strictsyntax", "1"), ("insertstars", spec["insertstars"]), ("syntaxhint", spec["syntaxhint"]),
              ("syntaxattribute", spec["syntaxattribute"]), ("forbidwords", ""), ("allowwords", ""),
              ("forbidfloat", spec["forbidfloat"]), ("requirelowestterms", "0"), ("checkanswertype", "0"),
              ("mustverify", spec["mustverify"]), ("showvalidation", spec["showvalidation"]), ("options", "")]
    inner = "".join("%s  <%s>%s</%s>%s" % (indent, k, encode_plain(v), k, nl) for k, v in fields)
    return "%s<input>%s%s%s</input>" % (indent, nl, inner, indent)


def prt_block(name, kind, sans, tans, tol, nl, indent="    ", labels=""):
    spec = INPUT_KINDS[kind]["prt"]
    sub = {"s": sans, "t": tans, "tol": tol, "lab": matrix_labels(labels)}
    fvars = spec.get("fv", "") % sub
    sans, tans = spec.get("sans", sans), (spec["tans"] % sub if "tans" in spec else tans)
    i2, i3, i4 = indent + "  ", indent + "    ", indent + "      "

    def fb(tag, text):
        return "%s<%s format=\"html\">%s%s<text>%s</text>%s%s</%s>%s" % (
            i3, tag, nl, i4, encode_text(text, False), nl, i3, tag, nl)
    node = (i2 + "<node>" + nl +
            "".join("%s<%s>%s</%s>%s" % (i3, k, encode_plain(v), k, nl) for k, v in [
                ("name", "0"), ("description", ""), ("answertest", spec["answertest"]), ("sans", sans),
                ("tans", tans), ("testoptions", tol if spec["options"] else ""), ("quiet", "1"),
                ("truescoremode", "="), ("truescore", "1"), ("truepenalty", ""), ("truenextnode", "-1"),
                ("trueanswernote", name + "-1-T")]) +
            fb("truefeedback", spec["true"] % sub) +
            "".join("%s<%s>%s</%s>%s" % (i3, k, encode_plain(v), k, nl) for k, v in [
                ("falsescoremode", "="), ("falsescore", "0"), ("falsepenalty", ""), ("falsenextnode", "-1"),
                ("falseanswernote", name + "-1-F")]) +
            fb("falsefeedback", spec["false"] % sub) +
            i2 + "</node>" + nl)
    head = "".join("%s<%s>%s</%s>%s" % (i2, k, v, k, nl) for k, v in [
        ("name", name), ("value", "1.0000000"), ("autosimplify", spec["autosimplify"]), ("feedbackstyle", "2")])
    fv = "%s<feedbackvariables>%s%s<text>%s</text>%s%s</feedbackvariables>%s" % (i2, nl, i3, encode_plain(fvars), nl, i2, nl)
    return indent + "<prt>" + nl + head + fv + node + indent + "</prt>"


def _insert_after_last(q, closing, block, nl, fallbacks):
    """Inserts block (a whole line) after the last closing tag, else before the first of
    fallbacks (opening tags, in order of preference), else before </question>."""
    pos = q.rfind(closing)
    if pos >= 0:
        end = pos + len(closing)
        return q[:end] + nl + block + q[end:]
    for tag in fallbacks:
        m = re.search(r"\n([ \t]*)" + re.escape(tag), q)
        if m:
            return q[:m.start() + 1] + block + nl + q[m.start() + 1:]
    end = q.rfind("</question>")
    line = q.rfind("\n", 0, end) + 1
    return q[:line] + block + nl + q[line:]


DEPLOYED_LINE = re.compile(r"[ \t]*<deployedseed>\s*-?\d+\s*</deployedseed>[ \t]*\r?\n?")


def deployed_seeds(q):
    """The deployed seeds of a question block, in file order."""
    return [int(s) for s in re.findall(r"<deployedseed>\s*(-?\d+)\s*</deployedseed>", q)]


def seeds_op(text, index, seeds):
    """The question with exactly these deployed seeds (sorted, without repeats), where STACK
    writes them: after the PRTs, before the question tests. Returns (new text, label)."""
    a, b, qtype = question_span(text, index)
    if qtype != "stack":
        raise ValueError("question %d is not a STACK question" % index)
    seeds = sorted({int(s) for s in seeds})
    nl = _newline(text)
    q = text[a:b]
    old = deployed_seeds(q)
    q = DEPLOYED_LINE.sub("", q)
    if seeds:
        m = re.search(r"\n([ \t]*)<prt>", q) or re.search(r"\n([ \t]*)<input>", q)
        indent = m.group(1) if m else "    "
        block = nl.join("%s<deployedseed>%d</deployedseed>" % (indent, s) for s in seeds)
        q = _insert_after_last(q, "</prt>", block, nl, ["<qtest>", "<hint"])
    added, removed = sorted(set(seeds) - set(old)), sorted(set(old) - set(seeds))
    label = "deployed variants: " + ", ".join(
        ([("+" + ", +".join(map(str, added)))] if added else []) + ([("-" + ", -".join(map(str, removed)))] if removed else [])
    ) if added or removed else "deployed variants unchanged"
    return text[:a] + q + text[b:], label


def add_input(text, index, name, kind, tans=None, tol="0.005", labels=""):
    """New input S_<name> and PRT <name> (see INPUT_KINDS). Returns (text, input name, prt name)."""
    if kind not in INPUT_KINDS:
        raise ValueError("unknown kind %r" % kind)
    if not NAME.match(name or ""):
        raise ValueError("name: a letter, then letters, digits or _")
    a, b, qtype = question_span(text, index)
    if qtype != "stack":
        raise ValueError("question %d is not a STACK question" % index)
    nl = _newline(text)
    q = text[a:b]
    el = ET.fromstring(q)
    iname, pname = "S_" + name, name
    if any(_text(i, "name") == iname for i in el.findall("input")):
        raise ValueError("there is already an input %s" % iname)
    if any(_text(p, "name") == pname for p in el.findall("prt")):
        raise ValueError("there is already a PRT %s" % pname)
    tans = tans or name
    q = _insert_after_last(q, "</input>", input_block(iname, kind, tans, nl), nl,
                           ["<prt>", "<deployedseed>", "<qtest>", "<hint"])
    q = _insert_after_last(q, "</prt>", prt_block(pname, kind, iname, tans, str(tol), nl, labels=labels), nl,
                           ["<deployedseed>", "<qtest>", "<hint"])
    # a question with PRTs needs a mark; the template starts with 0
    m = re.search(r"<defaultgrade>([^<]*)</defaultgrade>", q)
    if m and float(m.group(1) or 0) == 0:
        q = q[:m.start(1)] + "1" + q[m.end(1):]
    return text[:a] + q + text[b:], iname, pname


# ---------------------------------------------------------------------- PRTs
def _prt_span(q, name):
    for m in re.finditer(r"<prt>.*?</prt>", q, re.S):
        if re.match(r"<prt>\s*<name>%s</name>" % re.escape(name), m.group(0)):
            return m
    raise ValueError("PRT %r not found" % name)


def _node_span(block, name):
    for m in re.finditer(r"<node>.*?</node>", block, re.S):
        if re.match(r"<node>\s*<name>%s</name>" % re.escape(name), m.group(0)):
            return m
    raise ValueError("node %r not found" % name)


def _apply_prt(q, pc, nl):
    """Changes of one PRT: {name, value?, autosimplify?, feedbackstyle?, feedbackvariables?,
    nodes?: [{name, <node field>?, truefeedback?, truefeedback_format?, ...}]}."""
    m = _prt_span(q, pc["name"])
    blk, changed = m.group(0), []
    head_end = blk.find("<node>") if "<node>" in blk else len(blk)
    head, rest = blk[:head_end], blk[head_end:]
    for k in PRT_FIELDS:
        if k in pc:
            head, c = _replace_simple(head, k, str(pc[k]))
            changed += ["PRT %s: %s" % (pc["name"], k)] if c else []
    if "feedbackvariables" in pc:
        head, c = _replace_text_child(head, "feedbackvariables", pc["feedbackvariables"], nl)
        changed += ["PRT %s: feedback variables" % pc["name"]] if c else []
    blk = head + rest
    for nc in pc.get("nodes", []):
        n = _node_span(blk, nc["name"])
        nb = n.group(0)
        for k in NODE_FIELDS:
            if k in nc:
                nb, c = _replace_simple(nb, k, str(nc[k]))
                changed += ["PRT %s node %s: %s" % (pc["name"], _node_no(nc["name"]), k)] if c else []
        for br in ("true", "false"):
            if br + "feedback" in nc or br + "feedback_format" in nc:
                cur = ET.fromstring(nb).find(br + "feedback/text")
                value = nc.get(br + "feedback", cur.text if cur is not None and cur.text else "")
                nb, c = _replace_text_child(nb, br + "feedback", value, nl, nc.get(br + "feedback_format"))
                changed += ["PRT %s node %s: %s feedback" % (pc["name"], _node_no(nc["name"]), br)] if c else []
        blk = blk[:n.start()] + nb + blk[n.end():]
    return q[:m.start()] + blk + q[m.end():], changed


def _node_no(name):
    """Node names count from 0, STACK's form and answer notes from 1."""
    return str(int(name) + 1) if str(name).isdigit() else str(name)


def _node_xml(prt, name, nl, indent):
    i3, i4 = indent + "  ", indent + "    "
    no = _node_no(name)
    fields = [("name", name), ("description", ""), ("answertest", "AlgEquiv"), ("sans", ""), ("tans", ""),
              ("testoptions", ""), ("quiet", "1"), ("truescoremode", "="), ("truescore", "1"), ("truepenalty", ""),
              ("truenextnode", "-1"), ("trueanswernote", "%s-%s-T" % (prt, no))]
    fields2 = [("falsescoremode", "="), ("falsescore", "0"), ("falsepenalty", ""), ("falsenextnode", "-1"),
               ("falseanswernote", "%s-%s-F" % (prt, no))]

    def simple(fs):
        return "".join("%s<%s>%s</%s>%s" % (i3, k, encode_plain(v), k, nl) for k, v in fs)

    def fb(tag):
        return '%s<%s format="html">%s%s<text></text>%s%s</%s>%s' % (i3, tag, nl, i4, nl, i3, tag, nl)
    return "%s<node>%s%s%s%s%s%s</node>" % (indent, nl, simple(fields), fb("truefeedback"), simple(fields2),
                                            fb("falsefeedback"), indent)


def prt_op(text, index, op):
    """Structural PRT changes: {op: add-node, prt, from?, branch?} (new node, optionally linked
    from a branch of node from), {op: delete-node, prt, node} (references to it end the PRT),
    {op: add-prt, name}, {op: delete-prt, name} (with [[feedback:..]] and expected test results).
    Returns (new text, label)."""
    a, b, qtype = question_span(text, index)
    if qtype != "stack":
        raise ValueError("question %d is not a STACK question" % index)
    nl = _newline(text)
    q = text[a:b]
    kind = op.get("op")
    if kind == "add-prt":
        name = op.get("name") or ""
        if not NAME.match(name):
            raise ValueError("PRT name: a letter, then letters, digits or _")
        if any(re.match(r"<prt>\s*<name>%s</name>" % re.escape(name), m.group(0))
               for m in re.finditer(r"<prt>.*?</prt>", q, re.S)):
            raise ValueError("there is already a PRT %s" % name)
        i2 = "      "
        block = ("    <prt>%s" % nl + "".join("%s<%s>%s</%s>%s" % (i2, k, v, k, nl) for k, v in [
            ("name", name), ("value", "1.0000000"), ("autosimplify", "1"), ("feedbackstyle", "2")]) +
            "%s<feedbackvariables>%s%s  <text></text>%s%s</feedbackvariables>%s" % (i2, nl, i2, nl, i2, nl) +
            _node_xml(name, "0", nl, i2) + nl + "    </prt>")
        q = _insert_after_last(q, "</prt>", block, nl, ["<deployedseed>", "<qtest>", "<hint"])
        m = re.search(r"<defaultgrade>([^<]*)</defaultgrade>", q)
        if m and float(m.group(1) or 0) == 0:
            q = q[:m.start(1)] + "1" + q[m.end(1):]
        label = "PRT %s added" % name
    elif kind == "delete-prt":
        name = op["name"]
        _prt_span(q, name)
        q = _remove_block(q, r"<prt>(?:(?!</prt>).)*?<name>%s</name>.*?</prt>" % re.escape(name))
        q = _remove_block(q, r"<expected>(?:(?!</expected>).)*?<name>%s</name>.*?</expected>" % re.escape(name))
        q = re.sub(r" ?\[\[\s*feedback:%s\s*\]\]" % re.escape(name), "", q)
        q = re.sub(r"[ \t]*<p( hidden)?>\s*</p>[ \t]*\r?\n?", "", q)
        label = "PRT %s deleted" % name
    elif kind in ("add-node", "delete-node"):
        P = op["prt"]
        m = _prt_span(q, P)
        blk = m.group(0)
        names = re.findall(r"<node>\s*<name>([^<]*)</name>", blk)
        if kind == "add-node":
            new = str(max([int(x) for x in names if x.isdigit()] + [-1]) + 1)
            last = list(re.finditer(r"([ \t]*)<node>.*?</node>", blk, re.S))[-1]
            blk = blk[:last.end()] + nl + _node_xml(P, new, nl, last.group(1)) + blk[last.end():]
            if op.get("from") is not None and op.get("branch") in ("true", "false"):
                n = _node_span(blk, str(op["from"]))
                nb, _ = _replace_simple(n.group(0), op["branch"] + "nextnode", new)
                blk = blk[:n.start()] + nb + blk[n.end():]
            label = "PRT %s: node %s added" % (P, _node_no(new))
        else:
            node = str(op["node"])
            if len(names) < 2:
                raise ValueError("a PRT needs at least one node; delete the PRT instead")
            if node == prt_root(blk):
                raise ValueError("node %s is the first node of the PRT and cannot be deleted" % _node_no(node))
            n = _node_span(blk, node)
            blk = _remove_block(blk, re.escape(n.group(0)))
            for br in ("true", "false"):      # references to the deleted node now end the PRT
                blk = re.sub(r"<%snextnode>%s</%snextnode>" % (br, re.escape(node), br),
                             "<%snextnode>-1</%snextnode>" % (br, br), blk)
            label = "PRT %s: node %s deleted" % (P, _node_no(node))
        q = q[:m.start()] + blk + q[m.end():]
    else:
        raise ValueError("unknown PRT operation %r" % kind)
    return text[:a] + q + text[b:], label


# ---------------------------------------------------------------------- renaming
# A question variable, feedback variable, input or PRT gets a new name everywhere: in Maxima code
# (question and feedback variables, SAns/TAns/options/scores of the nodes, model answers, values of
# test inputs) as an identifier outside strings and comments, in the Maxima parts of castext
# ({@..@}, {#..#}, [[if test=..]], [[define]], [[foreach]]) - not in its plain text -, and for an
# input also [[input:..]], [[validation:..]], input-ref-.. and the test inputs, for a PRT
# [[feedback:..]] and the expected results of the tests. Answer notes (e.g. prt1-1-T) stay as they are.
MAXIMA_TAGS = ("questionvariables", "feedbackvariables", "sans", "tans", "testoptions", "truescore",
               "falsescore", "truepenalty", "falsepenalty", "value")
CASTEXT_TAGS = ("questiontext", "generalfeedback", "specificfeedback", "questionnote", "truefeedback",
                "falsefeedback", "prtcorrect", "prtpartiallycorrect", "prtincorrect", "syntaxhint")


def _ident_re(name):
    return re.compile(r"(?<![A-Za-z0-9_%&?])" + re.escape(name) + r"(?![A-Za-z0-9_%])")


def rename_in_maxima(code, old, new):
    """code with the identifier old replaced by new, outside strings and comments."""
    rx, out, i, n = _ident_re(old), [], 0, len(code)
    while i < n:
        if code.startswith("/*", i):
            j = code.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append(code[i:j]); i = j; continue
        if code[i] == '"':
            j = i + 1
            while j < n and code[j] != '"':
                j += 2 if code[j] == "\\" else 1
            out.append(code[i:j + 1]); i = j + 1; continue
        j = i
        while j < n and code[j] != '"' and not code.startswith("/*", j):
            j += 1
        out.append(rx.sub(new, code[i:j])); i = j
    return "".join(out)


def rename_in_castext(text, old, new):
    """castext with old replaced by new in its Maxima parts only."""
    import stack_question as sq
    text = sq.CT_CAS.sub(lambda m: "{%s%s%s}" % (m.group(1), rename_in_maxima(m.group(2), old, new), m.group(1)), text)

    def block(m):
        if m.group(1).lower() not in sq.CAS_BLOCKS:
            return m.group(0)
        attrs = sq.CT_ATTR.sub(lambda a: a.group(0).replace(a.group(1) if a.group(1) is not None else a.group(2),
                                                            rename_in_maxima(a.group(1) if a.group(1) is not None else a.group(2), old, new), 1),
                               m.group(2))
        return m.group(0).replace(m.group(2), attrs, 1)
    return sq.CT_BLOCK.sub(block, text)


def _map_content(q, tags, fn):
    """Applies fn to the text content of every <tag> (its <text> child where it has one), CDATA
    or entity-encoded; untouched content stays byte for byte."""
    def one(m):
        raw = m.group(2)
        # the <text> child: CDATA (up to its end, it cannot contain ]]>) or plain text; after it
        # there may be <file> elements (images of the text), kept as they are
        t = re.match(r"(\s*<text>)(\s*<!\[CDATA\[.*?\]\]>\s*|[^<]*)(</text>.*)$", raw, re.S)
        if not t and re.search(r"<\w", raw):
            return m.group(0)               # other child elements only: nothing to do
        pre, body, post = (t.group(1), t.group(2), t.group(3)) if t else ("", raw, "")
        c = re.match(r"(\s*<!\[CDATA\[)(.*)(\]\]>\s*)$", body, re.S)
        if c:
            new = c.group(1) + fn(c.group(2)) + c.group(3)
        else:
            dec = _decode(body)
            res = fn(dec)
            new = body if res == dec else encode_plain(res)
        return m.group(1) + pre + new + post + m.group(3)
    for tag in tags:
        q = re.sub(r"(<%s(?:\s[^>]*)?>)(.*?)(</%s>)" % (tag, tag), one, q, flags=re.S)
    return q


def _identifiers(q):
    """Identifiers used in the Maxima code and castext Maxima parts of a question block."""
    import stack_question as sq
    found = set()

    def collect(code):
        found.update(sq.IDENT.findall(re.sub(r'"(?:\\.|[^"\\])*"', '""', sq.strip_comments(code))))
        return code
    _map_content(q, MAXIMA_TAGS, collect)
    _map_content(q, CASTEXT_TAGS, lambda t: ([collect(p) for p in sq.castext_cas_parts(t)], t)[1])
    return found


class AmbiguousName(ValueError):
    """The name is that of a PRT and also of an input or variable: kind must be given."""
    def __init__(self, name, kinds):
        super().__init__("%s is %s: which one?" % (name, " and ".join("a " + k for k in kinds)))
        self.kinds = kinds


def rename_op(text, index, old, new, kind=None):
    """Renames old to new in question index. kind (input, PRT, variable) is found from the name;
    a PRT may share its name with an input or variable (AmbiguousName unless kind is given).
    Returns (new text, label)."""
    a, b, qtype = question_span(text, index)
    if qtype != "stack":
        raise ValueError("question %d is not a STACK question" % index)
    q = text[a:b]
    old, new = (old or "").strip(), (new or "").strip()
    if not NAME.match(new):
        raise ValueError("new name: a letter, then letters, digits or _")
    inputs = re.findall(r"<input>\s*<name>([^<]*)</name>", q)
    prts = re.findall(r"<prt>\s*<name>([^<]*)</name>", q)
    used = _identifiers(q)
    kinds = ([] if old not in prts else ["PRT"]) + (["input"] if old in inputs else ["variable"] if old in used else [])
    if not kinds:
        raise ValueError("%s is not a question variable, feedback variable, input or PRT of this question" % old)
    if kind is None and len(kinds) > 1:
        raise AmbiguousName(old, kinds)
    kind = kind or kinds[0]
    if kind not in kinds:
        raise ValueError("%s is not a %s of this question" % (old, kind))
    if new in inputs or new in prts or new in used:
        raise ValueError("%s is already used in this question" % new)
    import stack_question as sq
    if kind != "PRT" and new in sq.STACK_UNITS:
        raise ValueError("%s is a STACK unit; a variable or input of that name hides the unit" % new)
    if kind != "PRT":
        q = _map_content(q, MAXIMA_TAGS, lambda c: rename_in_maxima(c, old, new))
        q = _map_content(q, CASTEXT_TAGS, lambda c: rename_in_castext(c, old, new))
    if kind == "input":
        q = re.sub(r"(<input>\s*<name>)%s(</name>)" % re.escape(old), r"\g<1>%s\2" % new, q)
        q = re.sub(r"(<testinput>\s*<name>)%s(</name>)" % re.escape(old), r"\g<1>%s\2" % new, q)
        q = re.sub(r"\[\[(\s*)(input|validation):%s(\s*)\]\]" % re.escape(old), r"[[\1\2:%s\3]]" % new, q)
        q = re.sub(r"\binput-ref-%s(?=\s*=)" % re.escape(old), "input-ref-" + new, q)
    elif kind == "PRT":
        q = re.sub(r"(<prt>\s*<name>)%s(</name>)" % re.escape(old), r"\g<1>%s\2" % new, q)
        q = re.sub(r"(<expected>\s*<name>)%s(</name>)" % re.escape(old), r"\g<1>%s\2" % new, q)
        q = re.sub(r"\[\[(\s*)feedback:%s(\s*)\]\]" % re.escape(old), r"[[\1feedback:%s\2]]" % new, q)
    return text[:a] + q + text[b:], "%s %s renamed to %s" % (kind, old, new)


def prt_root(prt_block):
    """The first node: the one no other node leads to (as STACK determines it)."""
    names = re.findall(r"<node>\s*<name>([^<]*)</name>", prt_block)
    targets = set(re.findall(r"<(?:true|false)nextnode>([^<]*)</(?:true|false)nextnode>", prt_block))
    roots = [n for n in names if n not in targets]
    return roots[0] if roots else (names[0] if names else None)


def _remove_block(q, pattern):
    """Removes the elements matching pattern together with their line (indentation, line end)."""
    def cut(m):
        return ""
    return re.sub(r"[ \t]*" + pattern + r"[ \t]*\r?\n?", cut, q, flags=re.S)


def delete_input(text, index, iname, with_prt=None):
    """Removes input iname, its [[input:..]]/[[validation:..]] placeholders, its test inputs, and
    optionally PRT with_prt with its [[feedback:..]] placeholder and expected test results."""
    a, b, qtype = question_span(text, index)
    return text[:a] + _delete_input_q(text[a:b], iname, with_prt) + text[b:]


def _delete_input_q(q, iname, with_prt=None):
    """delete_input() on the question block q."""
    blocks = [m for m in re.finditer(r"<input>.*?</input>", q, re.S)
              if re.search(r"<name>%s</name>" % re.escape(iname), m.group(0))]
    if not blocks:
        raise ValueError("input %r not found" % iname)
    q = _remove_block(q, r"<input>(?:(?!</input>).)*?<name>%s</name>.*?</input>" % re.escape(iname))
    q = _remove_block(q, r"<testinput>(?:(?!</testinput>).)*?<name>%s</name>.*?</testinput>" % re.escape(iname))
    placeholders = [r"\[\[\s*input:%s\s*\]\]" % re.escape(iname), r"\[\[\s*validation:%s\s*\]\]" % re.escape(iname)]
    if with_prt:
        q = _remove_block(q, r"<prt>(?:(?!</prt>).)*?<name>%s</name>.*?</prt>" % re.escape(with_prt))
        q = _remove_block(q, r"<expected>(?:(?!</expected>).)*?<name>%s</name>.*?</expected>" % re.escape(with_prt))
        placeholders.append(r"\[\[\s*feedback:%s\s*\]\]" % re.escape(with_prt))
    # placeholders in the texts (inside CDATA or escaped text, both are plain characters here)
    for ph in placeholders:
        q = re.sub(r" ?" + ph, "", q)
    # an emptied paragraph (e.g. <p hidden> </p>) is removed as well
    q = re.sub(r"[ \t]*<p( hidden)?>\s*</p>[ \t]*\r?\n?", "", q)
    return q


# ---------------------------------------------------------------------- graphics: interactive or static
# A [[jsxgraph]] block is interactive when its header binds inputs (input-ref-objects="stateRef"
# input-ref-names="fbd_names", as in the template): meclib writes the state of the graphic into
# them. A static block binds nothing and declares "var stateRef;" itself (meclib.js reads it).
JSX_OPEN = re.compile(r"\[\[\s*jsxgraph\b([^\]]*)\]\]")
JSX_CLOSE = re.compile(r"\[\[\s*/\s*jsxgraph\s*\]\]")
INPUT_REF = re.compile(r"""\s*input-ref-([A-Za-z0-9_]+)\s*=\s*(["'])([^"']*)\2""")
STATEREF_DECL = re.compile(r"^[ \t]*var[ \t]+stateRef[ \t]*;[^\n]*\n?", re.M)
SCENE_INPUTS = (("objects", "stateRef"), ("names", "fbd_names"))   # input base name, JavaScript variable


def jsx_blocks(text):
    """The [[jsxgraph]] blocks of a text: [{start, head_end, end, refs: {input: js variable}}]."""
    out = []
    for m in JSX_OPEN.finditer(text):
        c = JSX_CLOSE.search(text, m.end())
        out.append({"start": m.start(), "head_end": m.end(), "end": c.end() if c else len(text),
                    "refs": {r.group(1): r.group(3) for r in INPUT_REF.finditer(m.group(1))}})
    return out


def _uses(text, name):
    return re.search(r"(?<![A-Za-z0-9_%])" + re.escape(name) + r"(?![A-Za-z0-9_%])", text or "") is not None


def _prts_using(q, names):
    """PRTs whose feedback variables or nodes use one of the input names: {prt: [inputs]}."""
    el = ET.fromstring(q)
    out = {}
    for p in el.findall("prt"):
        code = " ".join([_text(p, "feedbackvariables/text")] + [
            _text(n, k) for n in p.findall("node") for k in ("sans", "tans", "testoptions")])
        used = [n for n in names if _uses(code, n)]
        if used:
            out[_text(p, "name")] = used
    return out


def _make_static_text(text, blk):
    """text with the block blk static: no input-ref attributes, "var stateRef;" in the body."""
    head = text[blk["start"]:blk["head_end"]]
    head = INPUT_REF.sub("", head)
    head = re.sub(r"\s*\]\]$", " ]]", head)
    body = text[blk["head_end"]:blk["end"]]
    if not re.search(r"\b(var|let|const)\s+stateRef\b", body):
        m = re.search(r"^[ \t]*var[ \t]+mode\b[^\n]*\n", body, re.M)
        at = m.end() if m else (body.find("\n") + 1 if body.startswith("\n") else 0)
        body = body[:at] + "var stateRef;\n" + body[at:]
    return text[:blk["start"]] + head + body + text[blk["end"]:]


def scene_plan(q, k, to):
    """What switching block k of the question text of the question block q to "static" or
    "interactive" does: {to, inputs (removed or added), prts (blocking: they use the inputs),
    tans (model answer of the new objects input), error}."""
    el = ET.fromstring(q)
    qtext = _text(el, "questiontext/text")
    blocks = jsx_blocks(qtext)
    if not 0 <= k < len(blocks):
        return {"error": "the cursor is not in a [[jsxgraph]] block of the question text"}
    blk = blocks[k]
    inputs = [_text(i, "name") for i in el.findall("input")]
    other = {n for j, b in enumerate(blocks) if j != k for n in b["refs"]}
    if to == "static":
        if not blk["refs"]:
            return {"error": "this graphic is static already"}
        remove = [n for n in blk["refs"] if n in inputs and n not in other]
        prts = _prts_using(q, remove)
        return {"to": to, "inputs": remove, "prts": prts,
                "error": ("%s %s the graphic's inputs - delete %s first" % (
                    "PRT" if len(prts) == 1 else "PRTs", ", ".join("%s (%s)" % (p, ", ".join(v)) for p, v in prts.items()),
                    "uses" if len(prts) == 1 else "use", "it" if len(prts) == 1 else "them")) if prts else None}
    if blk["refs"]:
        return {"error": "this graphic is interactive already"}
    # input names: objects/names, or objects2/names2, ... when another graphic uses them
    taken = set(inputs) | other
    suffix = ""
    n = 1
    while any(base + suffix in taken for base, _ in SCENE_INPUTS):
        n += 1
        suffix = str(n)
    qv = _text(el, "questionvariables/text")
    tans = next((v for v in ("tans", "init") if re.search(r"(^|[;\s])%s\s*:" % v, qv)), None)
    return {"to": to, "inputs": [base + suffix for base, _ in SCENE_INPUTS], "prts": {},
            "tans": tans, "error": None}


def scene_switch_q(q, k, to):
    """Switches block k of the question text of question block q (see scene_plan). Returns q."""
    plan = scene_plan(q, k, to)
    if plan.get("error"):
        raise ValueError(plan["error"])
    nl = _newline(q)
    qtext = _text(ET.fromstring(q), "questiontext/text").replace("\r\n", "\n")
    blk = jsx_blocks(qtext)[k]
    if to == "static":
        qtext = _make_static_text(qtext, blk)
        q, _ = _replace_text_child(q, "questiontext", qtext, nl)
        for name in plan["inputs"]:
            q = _delete_input_q(q, name)
        return q
    obj, nam = plan["inputs"]
    head = qtext[blk["start"]:blk["head_end"]]
    head = re.sub(r"\s*\]\]$", ' input-ref-%s="stateRef" input-ref-%s="fbd_names" ]]' % (obj, nam), head)
    body = STATEREF_DECL.sub("", qtext[blk["head_end"]:blk["end"]])
    # the hidden inputs before the block, or before the <div> that holds it
    line = qtext.rfind("\n", 0, blk["start"]) + 1
    if not qtext[line:blk["start"]].strip() and line > 0:
        prev = qtext.rfind("\n", 0, line - 1) + 1
        if re.match(r"\s*<div\b[^>]*>\s*$", qtext[prev:line]):
            line = prev
    hidden = "<p hidden>[[input:%s]] [[validation:%s]]</p>\n<p hidden>[[input:%s]] [[validation:%s]]</p>\n" % (
        obj, obj, nam, nam)
    qtext = qtext[:line] + hidden + qtext[line:blk["start"]] + head + body + qtext[blk["end"]:]
    q, _ = _replace_text_child(q, "questiontext", qtext, nl)
    # the inputs as in the template, after the last input
    tpl = (TEMPLATES / "meclib_question.xml").read_text(encoding="utf-8")
    for base, name in (("names", nam), ("objects", obj)):
        m = re.search(r"([ \t]*)<input>\s*<name>%s</name>.*?</input>" % base, tpl, re.S)
        block = m.group(0).replace("<name>%s</name>" % base, "<name>%s</name>" % name)
        if base == "objects":
            block = block.replace("<tans>tans</tans>", "<tans>%s</tans>" % encode_plain(plan["tans"] or '""'))
        ind = re.search(r"\n([ \t]*)<input>", q)
        ind = ind.group(1) if ind else "    "
        block = "\n".join(ind + ln[len(m.group(1)):] if ln.startswith(m.group(1)) else ln
                          for ln in block.replace("\r\n", "\n").split("\n")).replace("\n", nl)
        q = _insert_after_last(q, "</input>", block, nl, ["<prt>", "<deployedseed>", "<qtest>", "<hint"])
    return q


def scene_switch(text, index, k, to):
    a, b, qtype = question_span(text, index)
    if qtype != "stack":
        raise ValueError("question %d is not a STACK question" % index)
    return text[:a] + scene_switch_q(text[a:b], k, to) + text[b:]


# ---------------------------------------------------------------------- new questions
def question_from_template(name, questionvariables=None, questiontext=None):
    """A STACK question (the <question> element as text) from templates/meclib_question.xml."""
    tpl = (TEMPLATES / "meclib_question.xml").read_text(encoding="utf-8")
    block = QUESTION.search(tpl).group(0)
    block, _ = _replace_text_child(block, "name", name, "\n")
    if questionvariables is not None:
        block, _ = _replace_text_child(block, "questionvariables", questionvariables, "\n")
    if questiontext is not None:
        block, _ = _replace_text_child(block, "questiontext", questiontext, "\n")
    import rules   # "Generated by Meclib Workbench <date>" in the internal description
    block, _ = _replace_text_child(block, "questiondescription", rules.generated_description(), "\n", "html")
    return block


def new_file_text(question_blocks):
    return '<?xml version="1.0" encoding="UTF-8"?>\n<quiz>\n' + "".join(
        "  " + qb + "\n\n" for qb in question_blocks) + "</quiz>\n"


def append_question(text, block, after_index=None):
    """File text with block inserted after question after_index, or as the last question."""
    nl = _newline(text)
    block = block.replace("\r\n", "\n").replace("\n", nl)
    if after_index is not None:
        _, end, _ = question_span(text, after_index)
        return text[:end] + nl + nl + "  " + block + text[end:]
    end = text.rfind("</quiz>")
    if end < 0:
        raise ValueError("no </quiz> in this file")
    line = text.rfind("\n", 0, end) + 1          # start of the line with </quiz>
    return text[:line] + "  " + block + nl + nl + text[line:]


def duplicate_block(text, index, suffix=" (copy)"):
    a, b, _ = question_span(text, index)
    block = text[a:b]
    name = _text(ET.fromstring(block), "name/text")
    block, _ = _replace_text_child(block, "name", name + suffix, _newline(text))
    # an idnumber must be unique in a category
    block = re.sub(r"<idnumber>[^<]*</idnumber>", "<idnumber></idnumber>", block, count=1)
    return block


def safe_filename(name, ext=".xml"):
    base = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", name).strip(" .")[:80] or "question"
    return base + ext


# ---------------------------------------------------------------------- folders and recent files
class State:
    """Persistent workbench state (folders added in the page, recently opened files), kept in
    .cache/workbench_state.json - per machine, not committed."""

    def __init__(self, path):
        self.path = Path(path)
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}
        self.data.setdefault("folders", [])
        self.data.setdefault("recent", [])

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=1, ensure_ascii=False), encoding="utf-8")

    def add_folder(self, folder):
        # Windows Explorer's "copy as path" puts the path in quotes
        folder = folder.strip().strip('"').strip("'").strip()
        folder = str(Path(folder).expanduser().resolve())
        if not Path(folder).is_dir():
            raise ValueError("not a folder: %s" % folder)
        if folder not in self.data["folders"]:
            self.data["folders"].append(folder)
            self.save()
        return folder

    def remove_folder(self, folder):
        self.data["folders"] = [f for f in self.data["folders"] if f != folder]
        self.save()

    def touch(self, path, index=None, name=None):
        recent = [r for r in self.data["recent"] if not (r["path"] == path and r.get("index") == index)]
        recent.insert(0, {"path": path, "index": index, "name": name, "time": time.strftime("%Y-%m-%d %H:%M")})
        self.data["recent"] = recent[:15]
        self.save()


# ---------------------------------------------------------------------- question tests
# STACK's question tests as Moodle exports them: <qtest> with <testcase> (number), <description>,
# <testinput> (name, value: a CAS expression, evaluated with the question variables) and
# <expected> per PRT (score, penalty, answer note; the note may be a pattern, see
# stack_question.test_answer_note).
def qtests(block):
    """[{testcase, description, inputs: {name: value}, expected: {prt: {score, penalty, note}}}]"""
    out = []
    for m in re.finditer(r"<qtest>(.*?)</qtest>", block, re.S):
        body = m.group(1)

        def tag(t, s):
            x = re.search(r"<%s>(.*?)</%s>" % (t, t), s, re.S)
            return _decode(x.group(1)).strip() if x else ""
        tc = tag("testcase", body)
        inputs = {tag("name", t.group(1)): tag("value", t.group(1))
                  for t in re.finditer(r"<testinput>(.*?)</testinput>", body, re.S)}
        expected = {}
        for e in re.finditer(r"<expected>(.*?)</expected>", body, re.S):
            s = e.group(1)
            expected[tag("name", s)] = {"score": tag("expectedscore", s), "penalty": tag("expectedpenalty", s),
                                        "note": tag("expectedanswernote", s)}
        out.append({"testcase": int(tc) if tc.isdigit() else tc, "description": tag("description", body),
                    "inputs": inputs, "expected": expected})
    return out


def _num7(x):
    """A score or penalty as Moodle writes it (7 decimals); empty stays empty (the question's default)."""
    if x is None or str(x).strip() == "":
        return ""
    return "%.7f" % float(x)


def _qtest_xml(testcase, description, inputs, expected, nl):
    i1, i2, i3 = "    ", "      ", "        "
    lines = [i1 + "<qtest>", "%s<testcase>%s</testcase>" % (i2, testcase),
             "%s<description>%s</description>" % (i2, encode_plain(description or "")) if description else i2 + "<description/>"]
    for name, value in inputs.items():
        lines += [i2 + "<testinput>", "%s<name>%s</name>" % (i3, name),
                  "%s<value>%s</value>" % (i3, encode_plain(value)), i2 + "</testinput>"]
    for prt, e in expected.items():
        lines += [i2 + "<expected>", "%s<name>%s</name>" % (i3, prt),
                  "%s<expectedscore>%s</expectedscore>" % (i3, _num7(e.get("score"))),
                  "%s<expectedpenalty>%s</expectedpenalty>" % (i3, _num7(e.get("penalty"))),
                  "%s<expectedanswernote>%s</expectedanswernote>" % (i3, encode_plain(e.get("note") or "")),
                  i2 + "</expected>"]
    lines.append(i1 + "</qtest>")
    return nl.join(lines)


# STACK stores a test input value in qtype_stack_qtest_inputs.value, char(255): a longer value
# makes the import into Moodle fail ("error writing to the database"). Such a value goes into a
# question variable qt<testcase>_<input>, the test input holds its name (test input values are
# expressions evaluated with the question variables, so the test is unchanged).
QTEST_VALUE_MAX = 255
QTEST_VARS_COMMENT = "/* question tests: input values longer than STACK's 255 characters */"


def _qvars_text(q):
    m = re.search(r"<questionvariables\b[^>]*>\s*<text>(.*?)</text>", q, re.S)
    return _decode(m.group(1)) if m else ""


def _statement_span(code, name):
    """(start, end) of the statement `name: ...;` at the start of a line (end after ; or $ and the
    line break), strings and brackets respected; None if there is none."""
    m = re.search(r"(?m)^[ \t]*%s[ \t]*:" % re.escape(name), code)
    if not m:
        return None
    i, depth, n = m.end(), 0, len(code)
    while i < n:
        c = code[i]
        if c == '"':
            i += 1
            while i < n and code[i] != '"':
                i += 2 if code[i] == "\\" else 1
        elif code.startswith("/*", i):
            j = code.find("*/", i + 2)
            i = n - 1 if j < 0 else j + 1
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c in ";$" and depth <= 0:
            end = i + 1
            br = re.match(r"[ \t]*\r?\n", code[end:])
            return m.start(), end + (br.end() if br else 0)
        i += 1
    return m.start(), n


def _set_qtest_vars(q, remove, add, nl):
    """Question variables of block q without the statements of the names in remove and with
    `name: value;` for add (under QTEST_VARS_COMMENT at the end); the comment goes when no such
    variable is left."""
    code = _qvars_text(q).replace("\r\n", "\n")
    trailing = code.endswith("\n")
    for name in list(remove) + list(add):
        sp = _statement_span(code, name)
        if sp:
            code = code[:sp[0]] + code[sp[1]:]
    if add:
        if QTEST_VARS_COMMENT not in code:
            code = code.rstrip("\n") + ("\n" if code.strip() else "") + QTEST_VARS_COMMENT + "\n"
        code = code.rstrip("\n") + "\n" + "".join("%s: %s;\n" % (k, v) for k, v in add.items())
    if not re.search(r"(?m)^[ \t]*qt\d+_\w+[ \t]*:", code):
        code = re.sub(r"[ \t]*%s[ \t]*\n?" % re.escape(QTEST_VARS_COMMENT), "", code)
    code = code.rstrip("\n") + ("\n" if trailing else "")
    return _replace_text_child(q, "questionvariables", code, nl)[0]


def qtest_externalize(q, tc, nl):
    """Block q with the long input values of test tc moved into question variables qt<tc>_<input>
    and the variables of tc no longer referenced removed. Returns (q, [variable names added])."""
    test = next((t for t in qtests(q) if t["testcase"] == tc), None)
    if test is None:
        return q, []
    prefix = "qt%s_" % tc
    inputs, add = {}, {}
    for name, value in test["inputs"].items():
        if len(value) > QTEST_VALUE_MAX:
            var = prefix + name
            add[var] = value
            inputs[name] = var
        else:
            inputs[name] = value
    used = set(inputs.values())
    code = _qvars_text(q)
    old = set(re.findall(r"(?m)^[ \t]*(%s\w+)[ \t]*:" % re.escape(prefix), code))
    remove = {v for v in old if v not in used}
    if not add and not remove:
        return q, []
    if add:
        m = re.search(r"[ \t]*<qtest>(?:(?!</qtest>).)*?<testcase>\s*%s\s*</testcase>.*?</qtest>" % re.escape(str(tc)), q, re.S)
        q = q[:m.start()] + _qtest_xml(tc, test["description"], inputs, test["expected"], nl) + q[m.end():]
    return _set_qtest_vars(q, remove, add, nl), list(add)


def qtest_op(text, index, op):
    """{op: add, description, inputs, expected} (a new test case, number = highest + 1),
    {op: replace, testcase, description?, inputs, expected}, {op: delete, testcase},
    {op: describe, testcase, description}, {op: expect, testcase, expected} (Accept in the test
    details: the actual result as expected, inputs and description unchanged). Returns (new text, label)."""
    a, b, qtype = question_span(text, index)
    if qtype != "stack":
        raise ValueError("question %d is not a STACK question" % index)
    nl = _newline(text)
    q = text[a:b]
    tests = {t["testcase"]: t for t in qtests(q)}
    kind = op.get("op")

    def span(tc):
        for m in re.finditer(r"[ \t]*<qtest>(?:(?!</qtest>).)*?<testcase>\s*%s\s*</testcase>.*?</qtest>" % re.escape(str(tc)), q, re.S):
            return m
        raise ValueError("no test case %s" % tc)
    if kind == "add":
        tc = max([t for t in tests if isinstance(t, int)] + [0]) + 1
        block = _qtest_xml(tc, op.get("description", ""), op.get("inputs") or {}, op.get("expected") or {}, nl)
        q = _insert_after_last(q, "</qtest>", block, nl, ["<hint"]) if "</qtest>" in q else \
            _insert_after_last(q, "</deployedseed>", block, nl, ["<hint"]) if "</deployedseed>" in q else \
            _insert_after_last(q, "</prt>", block, nl, ["<hint"])
        q, moved = qtest_externalize(q, tc, nl)
        label = "test %d added" % tc + (" (long values in %s)" % ", ".join(moved) if moved else "")
    elif kind == "expect":
        tc = int(op["testcase"])
        old = tests.get(tc)
        if not old:
            raise ValueError("no test case %s" % tc)
        m = span(tc)
        block = _qtest_xml(tc, old["description"], old["inputs"], op.get("expected") or {}, nl)
        q = q[:m.start()] + block + q[m.end():]
        label = "test %d: actual result accepted as expected" % tc
    elif kind in ("replace", "describe"):
        tc = int(op["testcase"])
        old = tests.get(tc)
        if not old:
            raise ValueError("no test case %s" % tc)
        m = span(tc)
        desc = op["description"] if "description" in op else old["description"]
        new = old if kind == "describe" else {"inputs": op.get("inputs") or {}, "expected": op.get("expected") or {}}
        block = _qtest_xml(tc, desc, new["inputs"], new["expected"], nl)
        q = q[:m.start()] + block + q[m.end():]
        moved = []
        if kind == "replace":
            q, moved = qtest_externalize(q, tc, nl)
        label = "test %d %s" % (tc, "replaced" if kind == "replace" else "described") + \
            (" (long values in %s)" % ", ".join(moved) if moved else "")
    elif kind == "delete":
        tc = int(op["testcase"])
        span(tc)
        q = _remove_block(q, r"<qtest>(?:(?!</qtest>).)*?<testcase>\s*%s\s*</testcase>.*?</qtest>" % re.escape(str(tc)))
        own = set(re.findall(r"(?m)^[ \t]*(qt%s_\w+)[ \t]*:" % tc, _qvars_text(q)))
        if own:
            q = _set_qtest_vars(q, own, {}, nl)
        label = "test %d deleted" % tc
    else:
        raise ValueError("unknown op")
    return text[:a] + q + text[b:], label
