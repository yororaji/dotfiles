#!/usr/bin/env bash
set -eu

source_file="${HOME}/.config/nix/user.toml"
target_dir="${HOME}/.config/yororaji/dotfiles"
target_file="${target_dir}/user.toml"

fail() {
  printf '%s\n' "$1" >&2
  exit 1
}

# A completed or unnecessary migration does not perform any writes.
if [ ! -e "$source_file" ] && [ ! -L "$source_file" ]; then
  if [ -L "$target_file" ] || { [ -e "$target_file" ] && [ ! -f "$target_file" ]; }; then
    fail "Expected a regular user.toml. Replace the directory or symlink at $target_file before retrying."
  elif [ -f "$target_file" ]; then
    echo "NO CHANGE: user.toml is already at the new path."
  else
    echo "SKIP: no standalone user.toml to migrate."
  fi
  exit 0
fi

# A symlinked parent could redirect the migration into a different owner’s tree.
for directory in "${HOME}/.config" "${HOME}/.config/nix" \
  "${HOME}/.config/yororaji" "$target_dir"; do
  if [ -L "$directory" ] || { [ -e "$directory" ] && [ ! -d "$directory" ]; }; then
    fail "Expected a real directory, not a file or symlink: $directory. Restore a real directory before retrying."
  fi
done

for file in "$source_file" "$target_file"; do
  if [ -L "$file" ] || { [ -e "$file" ] && [ ! -f "$file" ]; }; then
    fail "Expected a regular user.toml, not a directory or symlink: $file. Restore a regular file before retrying."
  fi
done

if [ -f "$source_file" ] && [ -f "$target_file" ]; then
  fail "Both user.toml paths exist; neither was changed. Reconcile the conflict before retrying."
fi

umask 077
mkdir -p "$target_dir"
mv -n "$source_file" "$target_dir/"
if [ -e "$source_file" ] || [ -L "$source_file" ]; then
  fail "user.toml was not moved; the destination may have appeared. Reconcile both paths before retrying."
fi
echo "Moved user.toml without changing its contents or permissions."
