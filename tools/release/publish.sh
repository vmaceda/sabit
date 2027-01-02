#!/usr/bin/env bash
# Takes the next free number, builds the itch.io zip under it and publishes both as a GitHub release.
set -euo pipefail
series="v$(node -p "require('./package.json').version.split('.').slice(0, 2).join('.')")"

# The newest release this commit grew out of, for the list of changes.
before=$(git describe --tags --abbrev=0 --match 'v[0-9]*' 2>/dev/null || true)
changes=$(if [ -n "$before" ]; then git log --no-merges --format='- %s' "$before..HEAD"; else git log --no-merges --format='- %s' -n 15; fi)

# Two pushes close together can want the same number. Making the tag decides who has it; the other takes the next one.
for _ in 1 2 3 4 5 6 7 8; do
  last=$(git ls-remote --tags origin "refs/tags/$series.*" | sed -nE "s#.*refs/tags/${series//./\\.}\.([0-9]+)\$#\1#p" | sort -n | tail -1)
  version="$series.$((${last:-0} + 1))"
  git tag "$version"
  if git push --quiet origin "refs/tags/$version"; then break; fi
  git tag -d "$version"
  version=
  sleep 3
done
[ -n "$version" ] || { echo 'No free release number'; exit 1; }

# No release, no number: give it back if anything below fails.
trap 'git push --quiet --delete origin "refs/tags/$version"' ERR
node tools/release/itch.mjs "$version"
printf '**For itch.io:** upload `sabit-itch-%s.zip` as it is. `itch/README.md` has the page settings.\n\n## Changes\n\n%s\n' "$version" "${changes:-- Rebuilt}" > release/notes.md
gh release create "$version" "release/sabit-itch-$version.zip" --verify-tag --latest --title "SABIT $version" --notes-file release/notes.md
