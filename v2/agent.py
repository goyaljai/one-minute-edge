"""Strict, isolated Codex execution. Every role gets a fresh temporary directory."""
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from contracts import proposal_schema, validate


class AgentUnavailable(RuntimeError):
    """A request failed before returning a proposal. Never persist CLI diagnostics."""

    messages = {"configuration": "Check the CLI installation, login and model settings.",
                "schema": "The service rejected the response format.",
                "temporary": "The service is temporarily unavailable.",
                "unknown": "The CLI did not report a known cause."}

    def __init__(self, role, category):
        self.category = category
        super().__init__(f"Codex {role} unavailable. {self.messages[category]}")


def failure_category(result):
    # Only inspect CLI errors. Normal JSON events may contain arbitrary job text.
    diagnostics = [getattr(result, "stderr", "") or ""]
    for line in reversed((getattr(result, "stdout", "") or "").splitlines()):
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("type") in {"turn.failed", "error"}:
            diagnostics.append(str(event.get("error") or event.get("message") or ""))
    detail = "\n".join(diagnostics).casefold()
    if "invalid_json_schema" in detail or "invalid schema for 'text.format'" in detail:
        return "schema"
    if any(tag in detail for tag in ("invalid_api_key", "invalid api key", "not logged in",
                                     "authentication required", "401 unauthorized", "login required",
                                     "model_not_found", "unsupported model", "model is not supported",
                                     "invalid configuration", "unexpected argument")):
        return "configuration"
    if any(tag in detail for tag in ("rate_limit_exceeded", "rate limit reached", "too many requests",
                                     "service unavailable", "server_error", "bad gateway", "timed out",
                                     "connection reset", "connection refused", "stream disconnected")):
        return "temporary"
    return "unknown"


class AgentRejected(ValueError):
    """Route recovery by agent role, independent of error wording."""

    def __init__(self, role, attempts, error, response=None):
        self.role=role
        self.attempts=attempts
        self.response=response
        noun="attempt" if attempts==1 else "attempts"
        super().__init__(f"{role} rejected after {attempts} {noun}: {error}")


def rejected_by(error, role):
    if isinstance(error, AgentRejected):
        return error.role==role
    # Earlier checkpoints keep only the original error text.
    return str(error).startswith((f"{role} rejected twice:", f"{role} rejected after 2 attempt(s):",
                                  f"{role} rejected after 2 attempts:"))


def check_source_visits(events, pages):
    """Require a real document open for each claimed reading. Search snippets do not count."""
    opened={}
    failure_title=re.compile(
        r"^(?:(?:internal |server |http )?error(?:$|:| (?:opening|loading|fetching)\b)"
        r"|(?:failed|unable) to (?:fetch|read|access|open|load)\b"
        r"|(?:page not found|access denied|service unavailable|forbidden|request failed)(?:$|:)"
        r"|(?:[45]\d\d)(?:$|:))",re.I)
    for line in events.splitlines():
        try:
            event=json.loads(line)
        except ValueError:
            continue
        if not isinstance(event,dict) or event.get("type")!="item.completed":
            continue
        item=event.get("item") or {}
        if not isinstance(item,dict) or item.get("type")!="web_search":
            continue
        action=item.get("action") or {}
        # Even a failed open can emit a result containing just an error title.
        if not isinstance(action,dict) or action.get("type")!="open_page" or item.get("error"):
            continue
        for result in item.get("results") or []:
            if (not isinstance(result,dict) or not result.get("url") or result.get("error")
                    or result.get("type")=="error" or failure_title.match((result.get("title") or "").strip())):
                continue
            opened.setdefault(action.get("url"),set()).add(result["url"])
    # Redirected pages can report the original request URL in both action and results.
    if any(p["status"]=="available" and not opened.get(p["url"],set()).intersection({p["url"],p["finalUrl"]})
           for p in pages):
        raise ValueError("Directly open every cited URL in this attempt or mark it inaccessible")


def ask(config, role, prompt, schema, images=(), check=None):
    env = {k: os.environ[k] for k in ("PATH", "CODEX_HOME", "HOME", "LANG", "SSL_CERT_FILE") if k in os.environ}
    env["TMPDIR"] = str(config.data / "tmp")
    feedback = ""
    # Direction repairs have their own durable two-attempt budget. Never hide an
    # extra generation/rejection inside one logged attempt.
    attempts=1 if role=="visual repair director" else 2
    for attempt in range(attempts):
        with TemporaryDirectory(dir=config.data / "tmp") as directory:
            output = Path(directory) / "response.json"
            contract = Path(directory) / "schema.json"
            contract.write_text(json.dumps(proposal_schema(schema)))
            args = ["codex", "exec", "--model", os.getenv("STUDIO_V3_MODEL", "gpt-6.2-sol"),
                    "--effort", "medium" if role in {"director","visual repair director"} else "low", "--no-subagents", "--disable", "shell_tool",
                    "--disable", "shell_snapshot", "--no-read-memories", "--ignore-user-config",
                    "--ephemeral", "--web-search", "live" if role in {"researcher","source verifier"} else "disabled",
                    "--skip-git-repo-check",
                    "--sandbox", "read-only", "--output-schema", str(contract),
                    "--output-last-message", str(output), "--json"]
            for image in images:
                args.extend(["-i", str(image)])
            try:
                result = subprocess.run([*args, "-"], input=prompt + feedback, text=True, cwd=directory,
                                        capture_output=True, timeout=240, env=env, errors="replace")
            except subprocess.TimeoutExpired as error:
                raise TimeoutError(f"Codex {role} timed out before returning an answer") from error
            except (FileNotFoundError, PermissionError):
                raise AgentUnavailable(role, "configuration") from None
            except OSError:
                raise AgentUnavailable(role, "unknown") from None
            if result.returncode or not output.is_file():
                raise AgentUnavailable(role, failure_category(result))
            response = None
            try:
                response = json.loads(output.read_text())
                validate(schema, response)
                if role=="source verifier":
                    check_source_visits(result.stdout, response["pages"])
                return check(response) if check else response
            except ValueError as error:
                if attempt+1==attempts:
                    raise AgentRejected(role,attempts,error,response) from error
                feedback = "\n" + json.dumps({"prior":response,
                    "repair_required": str(error),
                    "instruction":"Fix the specific issue. Preserve the valid evidence and return the complete corrected object."})
