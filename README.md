# homebrew-eos

Homebrew tap for [eos-cli](https://github.com/pedropipehitter/eos-cli), a command-line tool for managing ETC Eos Family Software release downloads.

## Install

```bash
brew install pedropipehitter/eos/eos
```

Use the full name. Since version 6, Homebrew refuses to load a short name from a third-party tap until you trust it, and the full name trusts this formula only. If you tapped it before and `brew upgrade` now skips `eos`, run this once:

```bash
brew trust --formula pedropipehitter/eos/eos
```

## Usage

See [eos-cli](https://github.com/pedropipehitter/eos-cli) for the full command reference.

```bash
eos list                          # list available releases
eos get 3.3.6                     # download Mac .pkg for v3.3.6
eos get --pc 3.3.6                # download Windows .exe for v3.3.6
eos latest                        # download the newest release
eos latest 2                      # newest in the v2.x line
eos installed                     # list locally downloaded versions
eos clean                         # keep newest local version, delete the rest
```

## Note on access

The actual `.pkg` and `.exe` files live in a private GitHub repo (`pedropipehitter/eos-software`). The CLI requires `gh` (GitHub CLI) and access to that repo. If you don't have access, the download commands will fail; the source is open as a reference for similar private-release-management patterns.

## Formula

`Formula/eos.rb` — depends on `gh`. Installs the shell script from `bin/eos` in the eos-cli release archive.

## Checks

`ci/check.sh` runs Homebrew's style, audit, install and test steps on the formula. `ci/brew-version` records the last Homebrew version it passed with. A weekly workflow repeats the checks when Homebrew or `eos-cli` has a new version, and opens an issue with the result.
