# Dev checkout sync

1. Stop play and confirm Script Sync is off or targets the chosen checkout. Run list_roblox_studios and select only WingBound_dev.rbxl in Edit mode.
2. Run python tools/dev_sync/sync.py <checkout> --batch 0 for count N. For each i from 1 through N run python tools/dev_sync/sync.py <checkout> --batch i with max_output_tokens 500000. Pass stdout directly to execute_luau as code in Edit on the verified studio_id. Stop on any error. Keep the checkout unchanged.
3. Alternatively capture default stdout once and split on the exact line `-- DEV_SYNC_NEXT_BATCH` before sending each chunk individually. Never execute the combined output.
4. Write batches verify exact source and checksum. The last batch is read-only and reports ALL, script count and combined checksum after rechecking every path. Rerun to confirm zero changes.

Python normalizes UTF-8 BOM and newlines. Each batch checks the place name and edit mode. No HTTP, publishing, saving or deletion. Extra scripts remain in place. A failed batch may leave partial changes. Correct the error and rerun before play.
