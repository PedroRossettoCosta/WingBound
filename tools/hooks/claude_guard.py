"""Claude Code PreToolUse hook for WingBound (docs/team.md > Guardrails).

Denies, unless Pedro started the terminal with WINGBOUND_PEDRO_OK=1:
  - pushes and merges to main
  - publishing the game, and Open Cloud writes other than asset uploads
  - edits to DataStore schema and monetisation code
  - opening the main place file in Studio (agents work on a copy)

This catches mistakes, it is not a sandbox: GitHub branch protection and the git pre-push hook are the backstops.
"""

import json
import os
import re
import subprocess
import sys

PROTECTED_PATH = re.compile(
    r"(DataStore|DataSchema|SaveSchema|PlayerData|ProfileSchema|Moneti[sz]ation|GamePass|DevProduct|"
    r"DeveloperProduct|Purchase|ShopService|ShopConfig)",
    re.I,
)
PROTECTED_CODE = re.compile(
    r"\b(DataStoreService|GetDataStore|GetOrderedDataStore|MarketplaceService|ProcessReceipt|"
    r"Prompt\w*Purchase|UserOwnsGamePassAsync)\b"
)
PUBLISH = re.compile(
    r"versionType=Published|\brojo\s+upload\b|\brbxcloud\b.*\bpublish\b|\bmantle\s+deploy\b|"
    r"\bPublish(Place|ToRoblox|As)\w*|\bSavePlaceAsync\b|\bCreatePlace\w*Async\b",
    re.I,
)
SHELL_WRITE = re.compile(
    r">|\bsed\s+(-\w+\s+)*-i|\b(tee|cp|mv|rm|Set-Content|Add-Content|Out-File|Copy-Item|Move-Item|Remove-Item)\b", re.I
)
GIT = r"^\s*(?:\w+=\S+\s+)*git(?:\.exe)?(?:\s+-[cC]\s+\S+|\s+--[\w-]+(?:=\S+)?)*\s+"
MAIN_REF = re.compile(r"^\+?(?:[^:\s]*:)?(?:refs/heads/)?(?:main|master)$")


def current_branch(segment, cwd):
    found = re.search(r"\s-C\s+(\S+)", segment)
    where = os.path.join(cwd, found.group(1).strip("\"'")) if found else cwd
    try:
        out = subprocess.run(
            ["git", "-C", where, "branch", "--show-current"], capture_output=True, text=True, timeout=5, check=False
        )
        return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def check_shell(command, cwd):
    # Drop heredoc bodies and quoted prose (commit messages) so that only real commands are inspected.
    text = re.sub(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n\s*\2\b", " ", command, flags=re.S)
    text = re.sub(r"@(['\"])\r?\n.*?\r?\n\1@", " TEXT ", text, flags=re.S)
    text = re.sub(r"\"[^\"]*\s[^\"]*\"|'[^']*\s[^']*'", " TEXT ", text)
    for segment in re.split(r"[;&|\n()]+", text):
        push = re.match(GIT + r"push\b(.*)", segment)
        if push:
            args = push.group(1).split()
            refs = [a.strip("\"'") for a in args if not a.startswith("-")]
            if any(a in ("--no-verify", "--all", "--mirror") for a in args):
                return "git push with --no-verify, --all or --mirror skips or widens past the main guard"
            if any(MAIN_REF.match(r) for r in refs[1:]):
                return "push to main"
            if (len(refs) < 2 or "HEAD" in refs[1:]) and current_branch(segment, cwd) in ("main", "master"):
                return "push to main (main is checked out)"
        if re.match(GIT + r"merge\b", segment) and not re.search(r"--(abort|quit)\b", segment):
            if current_branch(segment, cwd) in ("main", "master"):
                return "merge into main"
        if re.match(GIT + r"config\b.*core\.hooksPath", segment, re.I):
            return "changing the git hooks path"
        if re.match(r"\s*gh\s+pr\s+merge\b", segment):
            return "merging a pull request"
        if re.match(r"\s*maestri\s+floor\s+land\b.*--into[\s=]+[\"']?(main|master)\b", segment):
            return "landing a floor into main"
    if PUBLISH.search(text):
        return "publishing the game"
    if SHELL_WRITE.search(text):
        for path in re.findall(r"[^\s\"']*src[\\/][^\s\"']+", command):
            if PROTECTED_PATH.search(path):
                return "changing DataStore schema or monetisation code"
    return None


def check_edit(path, new_text):
    path = path.replace("\\", "/")
    if "/src/" not in path and not path.startswith("src/"):
        return None
    if PROTECTED_PATH.search(path.rsplit("/src/", 1)[-1]) or PROTECTED_CODE.search(new_text):
        return "changing DataStore schema or monetisation code"
    return None


def check_studio(tool, args):
    if tool == "open_place" and re.search(r"Roblox Games[\\/]+WingBound\.rbxl$", args.get("file_path") or "", re.I):
        return "opening the main place file (use a copy)"
    if tool == "open_cloud_invoke" and args.get("method") != "GET":
        if not re.match(r"/assets/v1/assets\b", args.get("endpoint") or ""):
            return "an Open Cloud write (publishing, products or game settings)"
    if tool == "multi_edit":
        new_text = "\n".join(e.get("new_string") or "" for e in args.get("edits") or [])
        if PROTECTED_PATH.search(args.get("file_path") or "") or PROTECTED_CODE.search(new_text):
            return "changing DataStore schema or monetisation code"
    if tool == "execute_luau":
        code = args.get("code") or ""
        if PUBLISH.search(code):
            return "publishing the game"
        if re.search(r"\.Source\s*=|UpdateSourceAsync", code) and PROTECTED_CODE.search(code):
            return "changing DataStore schema or monetisation code"
    return None


def decide(event):
    tool = event.get("tool_name") or ""
    args = event.get("tool_input") or {}
    if tool in ("Bash", "PowerShell"):
        return check_shell(args.get("command") or "", event.get("cwd") or os.getcwd())
    if tool in ("Edit", "Write", "MultiEdit"):
        text = args.get("new_string") or args.get("content") or ""
        text += "\n".join(e.get("new_string") or "" for e in args.get("edits") or [])
        return check_edit(args.get("file_path") or "", text)
    if tool.startswith("mcp__Roblox_Studio__"):
        return check_studio(tool.rsplit("__", 1)[-1], args)
    return None


def main():
    if os.environ.get("WINGBOUND_PEDRO_OK") == "1":
        return
    reason = decide(json.loads(sys.stdin.buffer.read().decode("utf-8")))
    if reason:
        message = (
            f"WingBound guardrail: blocked {reason}. Only Pedro approves this. Do not work around it: "
            "park it in the morning report and switch to your fallback task."
        )
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": message}}))


if __name__ == "__main__":
    main()
