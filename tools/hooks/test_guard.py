"""Checks for claude_guard.py. Run: python tools/hooks/test_guard.py"""

import claude_guard as g

g.current_branch = lambda segment, cwd: cwd  # tests pass the branch name as cwd


def shell(command, branch="agent/astra"):
    return {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": branch}


def studio(tool, **args):
    return {"tool_name": "mcp__Roblox_Studio__" + tool, "tool_input": args}


def edit(path, text="x = 1"):
    return {"tool_name": "Edit", "tool_input": {"file_path": path, "new_string": text}}


BLOCK = [
    shell("git push origin main"),
    shell("git push origin HEAD:main"),
    shell("git push -f origin +agent/astra:refs/heads/main"),
    shell("cd x && git -C repo push origin main"),
    shell("git push", "main"),
    shell("git push -u origin HEAD", "main"),
    shell("git push --no-verify origin agent/astra"),
    shell("git push --all"),
    shell("git merge agent/astra", "main"),
    shell("git config core.hooksPath /dev/null"),
    shell("gh pr merge 3"),
    shell('maestri floor land "Astra" --into main'),
    shell("rojo upload --asset_id 1"),
    shell("sed -i s/a/b/ src/Server/Services/PlayerDataService.luau"),
    edit(r"C:\r\WingBound\src\Server\Services\PlayerDataService.luau"),
    edit("C:/r/src/Shared/Config.luau", 'game:GetService("MarketplaceService")'),
    studio("open_cloud_invoke", method="POST", endpoint="/game-passes/v1/universes/1/game-passes"),
    studio("open_place", file_path=r"C:\Users\USER\Documents\Roblox Games\WingBound.rbxl"),
    studio("multi_edit", file_path="game.ServerScriptService.X", edits=[{"new_string": "DataStoreService"}]),
    studio("execute_luau", code="game:GetService('AssetService'):SavePlaceAsync()"),
]
ALLOW = [
    shell("git push -u origin agent/astra"),
    shell("git push"),
    shell("git push origin feat/main-menu"),
    shell("git merge main"),
    shell("git pull --ff-only", "main"),
    shell('git commit -m "docs: never git push origin main"', "main"),
    shell("cat <<'E' > notes.md\ngit push origin main\nE\n"),
    shell("grep -rn DataStoreService src"),
    edit("C:/r/src/Shared/Config.luau"),
    edit("C:/r/docs/QUEUE.md", "DataStoreService is Pedro-only"),
    studio("open_cloud_invoke", method="GET", endpoint="/cloud/v2/universes/1"),
    studio("open_cloud_invoke", method="POST", endpoint="/assets/v1/assets"),
    studio("open_place", file_path=r"C:\Users\USER\Documents\Roblox Games\WingBound_dev.rbxl"),
    studio("execute_luau", code="print(1)"),
]

bad = [("should block", e) for e in BLOCK if not g.decide(e)] + [("should allow", e, g.decide(e)) for e in ALLOW if g.decide(e)]
for item in bad:
    print("FAIL", *item)
print(f"{len(BLOCK) + len(ALLOW) - len(bad)}/{len(BLOCK) + len(ALLOW)} passed")
raise SystemExit(bool(bad))
