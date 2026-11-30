"""The ledger's transport: a dedicated branch on the existing GitHub repository.

Independent cloud sessions share no filesystem, so a local lock cannot stop two
of them spending under one approval. They do share the remote repository, and a
git push without ``--force`` is a compare-and-swap: a commit whose parent is the
branch tip the writer last saw is accepted only if the tip has not moved since.
Two sessions racing for the same lock both build on the same tip; the server
accepts the first push and rejects the second as a non-fast-forward. The loser
re-reads, sees the lock, and refuses.

Every write goes through :meth:`GitLedgerStore.transact`, which re-reads the
tip, re-validates by calling the caller's function on fresh state, and pushes.
A rejected push is retried from a fresh read; any other failure - no network,
no permission, no remote - raises :class:`LedgerUnavailable`, and callers treat
that as "do not spend". Nothing here ever force-pushes.

The ledger branch is written with git plumbing and a private index file, so the
caller's checkout, index and branches are never touched. Commits carry a fixed,
impersonal identity rather than the session's git config.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping

from ask_christopher.ledger import (
    LOCK_PATH,
    Authorization,
    LedgerError,
    authorization_path,
    execution_path,
    load_yaml,
    parse_authorization,
    validate_execution,
)

__all__ = [
    "LEDGER_BRANCH",
    "LedgerUnavailable",
    "PushRejected",
    "LedgerView",
    "GitLedgerStore",
]

LEDGER_BRANCH = "eval-ledger"
_TIP_REF = "refs/ask-christopher/eval-ledger-tip"
_IDENTITY = {
    "GIT_AUTHOR_NAME": "eval-ledger",
    "GIT_AUTHOR_EMAIL": "eval-ledger@invalid",
    "GIT_COMMITTER_NAME": "eval-ledger",
    "GIT_COMMITTER_EMAIL": "eval-ledger@invalid",
}
_REJECTED_MARKERS = ("[rejected]", "non-fast-forward", "fetch first", "stale info", "! [remote rejected]")


class LedgerUnavailable(LedgerError):
    """The shared ledger could not be read or written. Fail closed: do not spend."""


class PushRejected(LedgerError):
    """Someone else moved the ledger tip first. Re-read and re-validate."""


class LedgerView:
    """Read-only view of the ledger at one tip."""

    def __init__(self, store: "GitLedgerStore", tip: str | None) -> None:
        self.store = store
        self.tip = tip

    def read(self, path: str) -> bytes | None:
        return None if self.tip is None else self.store.read(self.tip, path)

    def authorization(self, auth_id: str) -> Authorization:
        raw = self.read(authorization_path(auth_id))
        if raw is None:
            raise LedgerError(f"no authorization {auth_id!r} on the ledger")
        return parse_authorization(raw)

    def execution(self, auth_id: str) -> dict[str, Any] | None:
        raw = self.read(execution_path(auth_id))
        if raw is None:
            return None
        state = load_yaml(raw)
        validate_execution(state)
        return state

    def lock(self) -> dict[str, Any] | None:
        raw = self.read(LOCK_PATH)
        if raw is None:
            return None
        data = load_yaml(raw)
        return data or None

    def list(self, prefix: str) -> list[str]:
        return [] if self.tip is None else self.store.list(self.tip, prefix)


@dataclass
class GitLedgerStore:
    repo: Path
    remote: str = "origin"
    branch: str = LEDGER_BRANCH
    attempts: int = 5

    def _git(
        self,
        *args: str,
        input_bytes: bytes | None = None,
        env: Mapping[str, str] | None = None,
    ) -> subprocess.CompletedProcess[bytes]:
        full_env = dict(os.environ)
        full_env.update(_IDENTITY)
        full_env["GIT_TERMINAL_PROMPT"] = "0"
        if env:
            full_env.update(env)
        return subprocess.run(
            ["git", *args],
            cwd=self.repo,
            input=input_bytes,
            capture_output=True,
            env=full_env,
            check=False,
        )

    def _ok(self, proc: subprocess.CompletedProcess[bytes], what: str) -> bytes:
        if proc.returncode != 0:
            raise LedgerUnavailable(f"{what} failed: {proc.stderr.decode(errors='replace').strip()}")
        return proc.stdout

    # -- reading ---------------------------------------------------------

    def fetch(self) -> str | None:
        """Fetch the ledger tip. ``None`` means the branch does not exist yet."""
        listing = self._git("ls-remote", "--heads", self.remote, f"refs/heads/{self.branch}")
        out = self._ok(listing, "reading the ledger branch").decode().strip()
        if not out:
            self._git("update-ref", "-d", _TIP_REF)
            return None
        proc = self._git(
            "fetch", "--no-tags", "--quiet", self.remote,
            f"+refs/heads/{self.branch}:{_TIP_REF}",
        )
        self._ok(proc, "fetching the ledger")
        return self._ok(self._git("rev-parse", _TIP_REF), "resolving the ledger tip").decode().strip()

    def read(self, tip: str, path: str) -> bytes | None:
        proc = self._git("cat-file", "blob", f"{tip}:{path}")
        if proc.returncode != 0:
            return None
        return proc.stdout

    def list(self, tip: str, prefix: str) -> list[str]:
        proc = self._git("ls-tree", "-r", "--name-only", tip, "--", prefix)
        return [line for line in self._ok(proc, "listing").decode().splitlines() if line]

    def view(self) -> LedgerView:
        return LedgerView(self, self.fetch())

    # -- writing ---------------------------------------------------------

    def commit(self, parent: str | None, changes: Mapping[str, bytes | None], message: str) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            env = {"GIT_INDEX_FILE": str(Path(tmp) / "index")}
            if parent:
                self._ok(self._git("read-tree", parent, env=env), "read-tree")
            else:
                self._ok(self._git("read-tree", "--empty", env=env), "read-tree")
            for path, data in sorted(changes.items()):
                if data is None:
                    self._ok(
                        self._git("update-index", "--force-remove", "--", path, env=env),
                        "removing a ledger file",
                    )
                    continue
                blob = self._ok(
                    self._git("hash-object", "-w", "--stdin", input_bytes=data), "hash-object"
                ).decode().strip()
                self._ok(
                    self._git("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env),
                    "update-index",
                )
            tree = self._ok(self._git("write-tree", env=env), "write-tree").decode().strip()
        args = ["commit-tree", tree, "-m", message]
        if parent:
            args[2:2] = ["-p", parent]
        return self._ok(self._git(*args), "commit-tree").decode().strip()

    def push(self, commit: str) -> None:
        """Non-force push. Rejection and failure are different exceptions."""
        proc = self._git("push", "--porcelain", self.remote, f"{commit}:refs/heads/{self.branch}")
        if proc.returncode == 0:
            return
        text = (proc.stdout + proc.stderr).decode(errors="replace")
        if any(marker in text for marker in _REJECTED_MARKERS):
            raise PushRejected(text.strip())
        raise LedgerUnavailable(f"pushing the ledger failed: {text.strip()}")

    def transact(
        self,
        build: Callable[[LedgerView], Mapping[str, bytes | None] | None],
        message: str,
    ) -> LedgerView:
        """Read, validate, write, push - retried from a fresh read on rejection.

        ``build`` receives a view of the current tip and returns the files to
        change (``None`` deletes), or ``None``/``{}`` to write nothing. It may
        raise a LedgerError to refuse; that propagates unchanged.
        """
        for _ in range(self.attempts):
            view = self.view()
            changes = build(view)
            if not changes:
                return view
            commit = self.commit(view.tip, changes, message)
            try:
                self.push(commit)
            except PushRejected:
                continue
            return LedgerView(self, commit)
        raise LedgerUnavailable(
            f"the ledger moved {self.attempts} times while writing; giving up without spending"
        )
