#!/usr/bin/env bash
set -eu

source_file="${HOME}/.config/nix/user.toml"
target_dir="${HOME}/.config/yororaji/dotfiles"
target_file="${target_dir}/user.toml"

fail() {
  printf '%s\n' "$1" >&2
  exit 1
}

# A symlinked parent could redirect the migration into a different owner’s tree.
for directory in "${HOME}/.config" "${HOME}/.config/nix" \
  "${HOME}/.config/yororaji" "$target_dir"; do
  if [ -L "$directory" ] || { [ -e "$directory" ] && [ ! -d "$directory" ]; }; then
    fail "Expected a real directory, not a file or symlink: $directory"
  fi
done

for file in "$source_file" "$target_file"; do
  if [ -L "$file" ] || { [ -e "$file" ] && [ ! -f "$file" ]; }; then
    fail "Expected a regular user.toml, not a directory or symlink: $file"
  fi
done

if [ -f "$source_file" ] && [ -f "$target_file" ]; then
  fail "Both user.toml paths exist; neither was changed. Reconcile the conflict before retrying."
fi

if [ -f "$target_file" ]; then
  echo "user.toml is already at the new path."
elif [ -f "$source_file" ]; then
  umask 077
  mkdir -p "$target_dir"
  mv -n "$source_file" "$target_dir/"
  if [ -e "$source_file" ] || [ -L "$source_file" ]; then
    fail "user.toml was not moved; the destination may have appeared. No overwrite was attempted."
  fi
  echo "Moved user.toml without changing its contents or permissions."
else
  echo "No standalone user.toml to migrate. Private repo user settings remain unchanged."
fi

echo "Generated Git includes and nix.conf were not changed. Use the private repo migration task before its normal rebuild."
