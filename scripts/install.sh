#!/usr/bin/env sh
# Install (or remove) the drf-secure skills for Claude Code and other Agent Skills clients.
#   ./scripts/install.sh                 user scope    (~/.claude/skills)
#   ./scripts/install.sh --project       project scope (./.claude/skills)
#   ./scripts/install.sh --target DIR    any skills directory
#   ./scripts/install.sh --force         overwrite existing copies
#   ./scripts/install.sh --uninstall
set -eu

here=$(cd "$(dirname "$0")" && pwd)
source_dir="$here/../skills"
target="$HOME/.claude/skills"
force=0
uninstall=0

while [ $# -gt 0 ]; do
  case "$1" in
    --project) target="$(pwd)/.claude/skills" ;;
    --target) shift; target="$1" ;;
    --force) force=1 ;;
    --uninstall) uninstall=1 ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

[ -d "$source_dir" ] || { echo "skills folder not found: $source_dir" >&2; exit 1; }

agents_source="$here/../agents"
agents_target="$(dirname "$target")/agents"

for dir in "$source_dir"/*/; do
  name=$(basename "$dir")
  dest="$target/$name"
  if [ "$uninstall" -eq 1 ]; then
    [ -d "$dest" ] && rm -rf "$dest" && echo "removed $dest"
    continue
  fi
  mkdir -p "$target"
  if [ -d "$dest" ] && [ "$force" -ne 1 ]; then
    echo "warning: $dest exists: skipped (use --force to overwrite)" >&2
    continue
  fi
  rm -rf "$dest"
  cp -R "$dir" "$dest"
  find "$dest" -type d -name __pycache__ -prune -exec rm -rf {} +
  echo "installed $name -> $dest"
done

if [ -d "$agents_source" ]; then
  for f in "$agents_source"/*.md; do
    dest="$agents_target/$(basename "$f")"
    if [ "$uninstall" -eq 1 ]; then
      [ -f "$dest" ] && rm -f "$dest" && echo "removed $dest"
    elif [ -f "$dest" ] && [ "$force" -ne 1 ]; then
      echo "warning: $dest exists: skipped (use --force to overwrite)" >&2
    else
      mkdir -p "$agents_target" && cp "$f" "$dest" && echo "installed agent $(basename "$f" .md) -> $dest"
    fi
  done
fi

if [ "$uninstall" -ne 1 ]; then
  command -v python3 >/dev/null 2>&1 || command -v python >/dev/null 2>&1 || \
    echo "warning: Python 3.9+ not found: the bundled scripts (audit.py, probe.py) need it." >&2
  echo "Done. Restart your agent session, then ask: 'run a drf-security audit on <backend folder>'."
fi
