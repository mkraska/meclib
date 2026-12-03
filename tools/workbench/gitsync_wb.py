"""gitsync from the workbench: the state of a gitsync repository (questions exported from a Moodle
question bank by qbank_gitsync, one file per question, with a *_question_manifest.json), commits,
and runs of gitsync's import/export scripts with their "Abort? y/n" questions answered in the page.

The gitsync scripts (https://github.com/maths/moodle-qbank_gitsync, cli/) run with PHP; their
config.php holds the web service token - the workbench never reads it. It passes the root
directory (-r), the manifest (-f) and the Moodle instance (-i, the nickname that starts the
manifest's name) on the command line instead.

Settings (workbench_config.local.json): "gitsync_cli" the cli folder of the gitsync clone
(default: ../gitsync/cli next to the meclib working copy), "php" the PHP executable (default: php
on the PATH)."""

import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.parse
from pathlib import Path

MANIFEST_GLOB = "*_question_manifest.json"
GITIGNORE_LINES = [".workbench-history/", "*.xml.bak"]
PROMPT = re.compile(r"(Abort\?|Continue\?)\s*y/n\s*$", re.I)
NAME = re.compile(r"<name>\s*<text>(.*?)</text>", re.S)
HERE = Path(__file__).resolve().parent


def cli_dir(cfg):
    return Path(cfg.get("gitsync_cli") or (HERE.parent.parent.parent / "gitsync" / "cli")).expanduser()


def php_exe(cfg):
    return cfg.get("php") or shutil.which("php") or "php"


def find_repo(path):
    """The gitsync repository a question file lies in (the folder with the manifest and .git), or None."""
    p = Path(path).resolve()
    for d in [p] + list(p.parents) if p.is_dir() else list(p.parents):
        if (d / ".git").exists() and any(d.glob(MANIFEST_GLOB)):
            return d
        if (d / ".git").exists():
            return None
    return None


def manifest(repo):
    f = sorted(repo.glob(MANIFEST_GLOB))[0]
    return f, json.loads(f.read_text(encoding="utf-8"))


def git(repo, *args, timeout=120):
    return subprocess.run(["git", "-c", "core.quotepath=false"] + list(args), cwd=str(repo), capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=timeout)


def changed_files(repo):
    """{path relative to the repo (with /): porcelain code} of changed, new and deleted files."""
    r = git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    if r.returncode:
        raise RuntimeError("git status: " + (r.stderr or r.stdout).strip())
    out, parts, i = {}, r.stdout.split("\0"), 0
    while i < len(parts):
        e = parts[i]
        i += 1
        if len(e) < 4:
            continue
        code, path = e[:2], e[3:]
        if code[0] in "RC":          # rename/copy: the old path follows
            i += 1
        out[path] = code
    return out


def last_commits(repo):
    """{path: hash of the last commit that changed it} - as gitsync computes "currentcommit" at
    import time (git log -n 1 -- <file>), for all files with one git call."""
    r = git(repo, "log", "--format=%x01%H", "--name-only")
    out, cur = {}, None
    if r.returncode:
        return out
    for ln in r.stdout.splitlines():
        if ln.startswith("\x01"):
            cur = ln[1:].strip()
        elif ln.strip() and cur and ln not in out:
            out[ln] = cur
    return out


def question_name(f):
    try:
        with open(f, encoding="utf-8") as fh:
            m = NAME.search(fh.read(4000))
        return re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", m.group(1)).strip() if m else ""
    except OSError:
        return ""


def moodle_links(ctx, qbeid=None):
    url = (ctx.get("moodleurl") or "").rstrip("/")
    if not url:
        return None, None
    cmid = ctx.get("instanceid")
    bank = "%s/question/edit.php?cmid=%s" % (url, cmid) if ctx.get("contextlevel") == 70 and cmid else None
    q = None
    if qbeid:
        q = "%s/question/bank/history/history.php?entryid=%s" % (url, qbeid)
        if cmid:
            q += "&cmid=%s&returnurl=%s" % (cmid, urllib.parse.quote("/question/edit.php?cmid=%s" % cmid, safe=""))
    return bank, q


def instance_of(manifest_file):
    return manifest_file.name.split("_")[0]


def repo_info(repo):
    """The repository and its questions with their state: ok, modified (changed, not committed),
    new (not committed, not in Moodle yet), toimport (committed, not imported into Moodle)."""
    mf, data = manifest(repo)
    ctx = data.get("context", {})
    changed = changed_files(repo)
    lasts = last_commits(repo)
    bank, _ = moodle_links(ctx)
    questions, seen = [], set()
    for q in data.get("questions", []):
        rel = q["filepath"].lstrip("/")
        seen.add(rel)
        last = lasts.get(rel, q.get("currentcommit"))
        state = "modified" if rel in changed else ("toimport" if last != q.get("moodlecommit") else "ok")
        if rel in changed and changed[rel].strip() == "D":
            state = "deleted"
        _, link = moodle_links(ctx, q.get("questionbankentryid"))
        questions.append({"path": rel, "name": question_name(repo / rel), "state": state, "url": link,
                          "version": max(int(q.get("importedversion") or 0), int(q.get("exportedversion") or 0)) or None})
    # question files not in the manifest: new in Moodle with the next import (committed or not)
    for f in repo.rglob("*.xml"):
        rel = f.relative_to(repo).as_posix()
        if (rel not in seen and f.name != "gitsync_category.xml"
                and not any(part.startswith(".") for part in f.relative_to(repo).parts)):
            questions.append({"path": rel, "name": question_name(f), "state": "new", "url": None, "version": None})
    questions.sort(key=lambda x: x["path"].lower())
    head = git(repo, "log", "-1", "--format=%h %s")
    return {"repo": str(repo), "manifest": mf.name, "instance": instance_of(mf), "moodleurl": ctx.get("moodleurl"),
            "course": ctx.get("coursename"), "module": ctx.get("modulename"), "cmid": ctx.get("instanceid"),
            "bank_url": bank, "questions": questions, "changes": len(changed),
            "other_changes": sorted(p for p in changed if not p.endswith(".xml")),
            "last_commit": head.stdout.strip() if head.returncode == 0 else ""}


def file_states(folder):
    """{path relative to folder (with /): state} for the question files of gitsync repositories in
    or around folder that are not "ok" (for the marks in the file list)."""
    folder = Path(folder)
    out = {}
    repos = set()
    r = find_repo(folder)
    if r:
        repos.add(r)
    for mf in folder.glob("**/" + MANIFEST_GLOB):
        if ".git" not in mf.parts and (mf.parent / ".git").exists():
            repos.add(mf.parent)
    for repo in repos:
        try:
            info = repo_info(repo)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, IndexError):
            continue
        for q in info["questions"]:
            if q["state"] != "ok":
                full = (repo / q["path"]).resolve()
                try:
                    out[full.relative_to(folder.resolve()).as_posix()] = q["state"]
                except ValueError:
                    pass
    return out


def ensure_gitignore(repo):
    """The workbench's own files (backups, edit history) next to the questions stay out of git."""
    f = repo / ".gitignore"
    text = f.read_text(encoding="utf-8") if f.exists() else ""
    missing = [ln for ln in GITIGNORE_LINES if ln not in text.splitlines()]
    if missing:
        if text and not text.endswith("\n"):
            text += "\n"
        text += "# Meclib Workbench: backup copies and edit history next to the question files\n" + "\n".join(missing) + "\n"
        f.write_text(text, encoding="utf-8")
    return missing


def commit(repo, message):
    message = (message or "").strip()
    if not message:
        raise ValueError("a commit needs a message")
    ensure_gitignore(repo)
    r = git(repo, "add", "-A")
    if r.returncode:
        raise RuntimeError("git add: " + (r.stderr or r.stdout).strip())
    r = git(repo, "commit", "-m", message)
    if r.returncode:
        raise RuntimeError("git commit: " + ((r.stdout or "") + (r.stderr or "")).strip())
    return (r.stdout or "").strip()


# ------------------------------------------------------------------------------- gitsync runs
class Job:
    """One run of a gitsync script; its output is collected, a "Abort? y/n" question stops it until
    the page answers (answer()). state: running, prompt, done, failed, stopped."""

    def __init__(self, cmd, cwd, action, repo):
        self.action, self.repo, self.cmd = action, str(repo), cmd
        self.out, self.state, self.code, self.t0 = "", "running", None, time.time()
        self.lock = threading.Lock()
        self.proc = subprocess.Popen(cmd, cwd=str(cwd), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, bufsize=0,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        buf = b""
        while True:
            chunk = self.proc.stdout.read(4096)
            if not chunk:
                break
            buf += chunk
            text = buf.decode("utf-8", "replace")
            with self.lock:
                self.out = text
                if PROMPT.search(text.rstrip()) and self.state == "running":
                    self.state = "prompt"
        self.proc.wait()
        with self.lock:
            self.code = self.proc.returncode
            if self.state != "stopped":
                self.state = "done" if self.code == 0 else "failed"

    def prompt_text(self):
        m = PROMPT.search(self.out.rstrip())
        return m.group(0) if m else ""

    def answer(self, go_on):
        with self.lock:
            if self.state != "prompt":
                return False
            continue_word = "y" if "continue" in self.prompt_text().lower() else "n"
            reply = continue_word if go_on else ("n" if continue_word == "y" else "y")
            self.out += reply + "\n"
            self.state = "running"
        try:
            self.proc.stdin.write((reply + "\n").encode())
            self.proc.stdin.flush()
        except OSError:
            pass
        return True

    def stop(self):
        with self.lock:
            self.state = "stopped"
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)], capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        else:
            self.proc.kill()

    def view(self):
        with self.lock:
            return {"action": self.action, "repo": self.repo, "state": self.state, "code": self.code,
                    "output": self.out, "prompt": self.prompt_text() if self.state == "prompt" else "",
                    "seconds": round(time.time() - self.t0, 1)}


JOB = None
SCRIPTS = {"import": "importrepotomoodle.php", "export": "exportrepofrommoodle.php"}


def start(cfg, repo, action):
    global JOB
    if JOB and JOB.state in ("running", "prompt"):
        raise RuntimeError("a gitsync run is still going on (%s)" % JOB.action)
    if action not in SCRIPTS:
        raise ValueError("unknown gitsync action " + action)
    cli = cli_dir(cfg)
    if not (cli / SCRIPTS[action]).exists():
        raise RuntimeError("gitsync scripts not found in %s - set \"gitsync_cli\" in workbench_config.local.json" % cli)
    mf, _ = manifest(repo)
    if action == "import" or action == "export":
        dirty = changed_files(repo)
        if dirty:
            raise RuntimeError("the repository has changes that are not committed (%d file(s)) - commit first" % len(dirty))
    cmd = [php_exe(cfg), SCRIPTS[action], "-r", repo.parent.as_posix(), "-f", "%s/%s" % (repo.name, mf.name),
           "-i", instance_of(mf)]
    JOB = Job(cmd, cli, action, repo)
    return JOB.view()


def job_view():
    return JOB.view() if JOB else {"state": "none"}
