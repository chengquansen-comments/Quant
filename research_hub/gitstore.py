"""Publish one commit on a research ref without using the caller's worktree or index."""
import os
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from .contracts import decode, document, identifier

ROOT = "research_hub"
DEFAULT_REPOSITORY = "chengquansen-comments/Quant"


class Conflict(ValueError):
    pass


def git(*args, data=None, env=None):
    env = dict(os.environ if env is None else env, GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(["git", *args], input=data, env=env, capture_output=True, timeout=90)
    if result.returncode:
        raise ValueError(result.stderr.decode("utf-8", "replace").strip()[:1500] or "Git operation failed")
    return result.stdout


class Snapshot:
    def __init__(self, remote, branch):
        self.remote = identifier(remote)
        url = git("remote", "get-url", self.remote).decode().strip()
        github = re.fullmatch(r"(?:https://github\.com/|git@github\.com:)([\w.-]+/[\w.-]+?)(?:\.git)?", url)
        self.repository = github[1] if github else DEFAULT_REPOSITORY
        if not re.fullmatch(r"research/[a-z0-9][a-z0-9-]{0,79}", branch):
            raise ValueError("use an isolated research/ branch")
        self.ref = f"refs/heads/{branch}"
        self.head = self.remote_head()
        self.fetch(self.head)
        self.paths = set(self.list_paths(self.head))

    def remote_head(self):
        lines = git("ls-remote", "--exit-code", self.remote, self.ref).decode().splitlines()
        if len(lines) != 1 or lines[0].split("\t")[1] != self.ref:
            raise ValueError("research branch is missing or ambiguous")
        return lines[0].split("\t")[0]

    def fetch(self, commit):
        try:
            git("cat-file", "-e", f"{commit}^{{commit}}", env=dict(os.environ, GIT_NO_LAZY_FETCH="1"))
        except ValueError:
            git("-c", "fetch.negotiationAlgorithm=noop", "fetch", "--no-tags", "--no-write-fetch-head",
                self.remote, commit)

    def list_paths(self, commit):
        return git("ls-tree", "-r", "--name-only", commit, ROOT).decode().splitlines()

    def raw(self, path, commit=None):
        return git("cat-file", "blob", f"{commit or self.head}:{path}")

    def read(self, path):
        return decode(self.raw(path)) if path in self.paths else None

    def publish(self, files, message):
        with TemporaryDirectory(prefix="quant-hub-git-") as directory:
            env = dict(os.environ, GIT_INDEX_FILE=str(Path(directory) / "index"))
            git("read-tree", self.head, env=env)
            entries = []
            for path, contents in files.items():
                if not path.startswith(f"{ROOT}/") or not re.fullmatch(r"[a-zA-Z0-9/_.-]+", path):
                    raise ValueError("invalid publication path")
                blob = git("hash-object", "-w", "--stdin", data=contents, env=env).strip()
                entries.append(b"100644 " + blob + b"\t" + path.encode() + b"\n")
            git("update-index", "--index-info", data=b"".join(entries), env=env)
            tree = git("write-tree", env=env).decode().strip()
            commit = git("commit-tree", tree, "-p", self.head, "-m", message + " [skip ci]", env=env).decode().strip()
        try:
            git("push", "--porcelain", f"--force-with-lease={self.ref}:{self.head}",
                self.remote, f"{commit}:{self.ref}")
        except (ValueError, subprocess.TimeoutExpired):
            try:
                current = self.remote_head()
                self.fetch(current)
                git("merge-base", "--is-ancestor", commit, current)
            except (ValueError, subprocess.TimeoutExpired) as reconciliation_error:
                raise Conflict("push unconfirmed or remote changed; retry the identical operation ID") from reconciliation_error
        return commit

    def object(self, path, value):
        previous = self.read(path)
        if previous is not None and previous != value:
            raise Conflict(f"immutable object already exists: {path}")
        return {} if previous is not None else {path: document(value)}
