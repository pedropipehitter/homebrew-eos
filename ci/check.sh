#!/bin/bash
# Check a formula file with the Homebrew version recorded in ci/brew-version,
# or with the one given.
#
#   ci/check.sh [brew version] [formula file]
#
# Switches the local Homebrew to that version and reinstalls eos, so it is
# meant for CI. Exit status: 0 passed, 1 failed, 3 inconclusive (a download or
# a dependency failed before the formula itself was checked).
set -uo pipefail

here=$(cd "$(dirname "$0")" && pwd)
version=${1:-$(cat "$here/brew-version")}
formula=${2:-$here/../Formula/eos.rb}
name=pedropipehitter/eos/eos
export HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_CLEANUP=1 HOMEBREW_NO_ENV_HINTS=1 HOMEBREW_NO_ANALYTICS=1

setup() { "$@" || { echo "inconclusive: $*" >&2; exit 3; }; }
check() { echo "==> $*"; "$@" || { echo "failed: $*" >&2; exit 1; }; }

repo=$(setup brew --repository) || exit 3
setup git -C "$repo" fetch --quiet --force --depth 1 origin "refs/tags/$version:refs/tags/$version"
setup git -C "$repo" checkout --quiet --force "$version"
setup brew --version

# Put the formula in a tap of its own, the way a user would have it.
brew uninstall --force "$name" >/dev/null 2>&1
tap=$(setup brew --repository pedropipehitter/eos) || exit 3
if [[ ! -d "$tap" ]]; then
  setup mkdir -p "$tap"
  setup git -C "$tap" init --quiet
fi
setup mkdir -p "$tap/Formula"
setup cp "$formula" "$tap/Formula/eos.rb"

# Style, audit and test download Ruby gems on first use. Get them now, so that
# a network problem is not mistaken for a problem with the formula.
setup brew install-bundler-gems --groups=style,audit,formula_test
setup brew trust --formula "$name"
setup brew install --only-dependencies "$name"
if ! fetched=$(brew fetch --build-from-source "$name" 2>&1); then
  echo "$fetched" >&2
  # A wrong sha256 is a problem with the formula, unlike a failed download.
  if [[ "$fetched" == *"different checksum"* ]]; then
    echo "failed: the sha256 does not match the eos-cli archive" >&2
    exit 1
  fi
  echo "inconclusive: brew fetch" >&2
  exit 3
fi

check brew style "$name"
check brew audit --strict --formula "$name"
check brew install --build-from-source "$name"
check brew test "$name"
