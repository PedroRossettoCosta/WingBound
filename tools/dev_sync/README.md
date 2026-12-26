# Dev checkout sync

1. Stop play. Confirm Script Sync is off or targets the intended checkout. Run list_roblox_studios and select only the local file WingBound_dev.rbxl in Edit mode.
2. Run `python tools/dev_sync/sync.py <checkout>` and pass the entire stdout string directly to execute_luau as code with datamodel_type Edit and the verified studio_id. In Codex use exec_command with max_output_tokens 500000 and pass its output internally. Avoid printing the payload to chat.
3. Expect a verified count and changed count. Run again to confirm zero changes. A failure during writes can leave partial changes. Correct the error and rerun before play.

Python normalizes UTF-8 BOM and newlines. The payload checks the place name, class conflicts and rolling checksums before writing, then checks every source by checksum and exact equality. No HTTP, publishing, saving or deletion. Extra scripts remain in place. Review extras when switching branches.
