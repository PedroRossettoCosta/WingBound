#!/bin/sh
# Installs the git hooks for this clone and all of its worktrees. Run once per clone: sh tools/hooks/install.sh
set -e
here=$(cd "$(dirname "$0")" && pwd)
dest="$(git -C "$here" rev-parse --path-format=absolute --git-common-dir)/hooks"
if [ -f "$dest/pre-push" ] && ! cmp -s "$here/pre-push" "$dest/pre-push" && ! grep -q WingBound "$dest/pre-push"; then
	echo "A different pre-push hook already exists in $dest; not overwriting it." >&2
	exit 1
fi
cp "$here/pre-push" "$dest/pre-push"
chmod +x "$dest/pre-push"
echo "Installed $dest/pre-push"
