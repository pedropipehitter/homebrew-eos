#!/usr/bin/env python3
"""Check the formula against new versions of Homebrew and eos-cli.

For each one with a new version, runs ci/check.sh twice, first as recorded and
then with the new version, and reports one of:

  unchanged     nothing new
  passes        the new version works and can be recorded
  breaks        the new version fails and the recorded one passes
  inconclusive  download trouble, or the recorded version does not pass either

With --report, "passes" and "breaks" each keep one open issue per version in
$GITHUB_REPOSITORY, using $GITHUB_TOKEN.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
FORMULA = HERE.parent / "Formula" / "eos.rb"
EOS_CLI = "https://github.com/pedropipehitter/eos-cli"
TITLES = {
    "passes": "{} {} works with the formula: update the recorded version",
    "breaks": "{} {} breaks the formula",
}


def newest(repo, prefix=""):
    """The highest X.Y.Z tag in a repository (no API rate limit)."""
    p = subprocess.run(["git", "ls-remote", "--tags", repo], text=True, capture_output=True)
    versions = re.findall(rf"refs/tags/{prefix}(\d+)\.(\d+)\.(\d+)$", p.stdout, re.M)
    if p.returncode != 0 or not versions:
        raise OSError(f"could not read versions of {repo}: {p.stderr.strip()}")
    return ".".join(map(str, max(tuple(map(int, v)) for v in versions)))


def formula_for(version):
    """The formula text with the url and sha256 of another eos-cli version."""
    url = f"{EOS_CLI}/archive/refs/tags/v{version}.tar.gz"
    with urllib.request.urlopen(url, timeout=60) as r:
        sha = hashlib.sha256(r.read()).hexdigest()
    text = re.sub(r'^  url ".*"$', f'  url "{url}"', FORMULA.read_text(), flags=re.M)
    return re.sub(r'^  sha256 ".*"$', f'  sha256 "{sha}"', text, flags=re.M)


def run_check(brew_version, formula=FORMULA):
    p = subprocess.run([str(HERE / "check.sh"), brew_version, str(formula)], text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    print(p.stdout, flush=True)
    return p.returncode, p.stdout


def classify(recorded_status, new_status):
    """Turn the two exit codes of check.sh into a verdict."""
    if recorded_status != 0:
        return "inconclusive"
    return {0: "passes", 1: "breaks"}.get(new_status, "inconclusive")


def check_brew(brew):
    new = newest("https://github.com/Homebrew/brew")
    if new == brew:
        return "unchanged", brew, new, ""
    recorded_status, _ = run_check(brew)
    status, output = run_check(new)
    return classify(recorded_status, status), brew, new, output


def check_eos(brew):
    old = re.search(r'/v([\d.]+)\.tar\.gz"', FORMULA.read_text()).group(1)
    new = newest(EOS_CLI, "v")
    if new == old:
        return "unchanged", old, new, ""
    with tempfile.TemporaryDirectory() as folder:
        updated = Path(folder) / "eos.rb"
        updated.write_text(formula_for(new))
        recorded_status, _ = run_check(brew)
        status, output = run_check(brew, updated)
        if status == 0:
            output = updated.read_text()
    return classify(recorded_status, status), old, new, output


def api(method, path, body=None):
    request = urllib.request.Request(
        f"{os.environ.get('GITHUB_API_URL', 'https://api.github.com')}/repos/{os.environ['GITHUB_REPOSITORY']}{path}",
        method=method, data=json.dumps(body).encode() if body else None,
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=60) as r:
        return json.load(r)


def report(name, verdict, old, new, details, api=api):
    """Open one issue per version, and reuse the open 'works' issue for newer versions."""
    title = TITLES[verdict].format(name, new)
    issues = [i for i in api("GET", "/issues?state=all&per_page=100") if "pull_request" not in i]
    if any(i["title"] == title for i in issues):
        return "already reported"
    body = f"Recorded version: {old}\nNew version: {new}\n\n"
    body += {"Homebrew": f"Release notes: https://github.com/Homebrew/brew/releases/tag/{new}\n",
             "eos-cli": f"Changes: {EOS_CLI}/compare/v{old}...v{new}\n"}[name]
    if verdict == "breaks":
        body += f"\nThe checks pass with {old} and not with {new}.\n\n```\n{details[-6000:]}\n```\n"
    else:
        body += "\nThe checks pass with both. "
        body += (f"To accept it, change `ci/brew-version` to `{new}`.\n" if name == "Homebrew" else
                 f"To release it, change `Formula/eos.rb` to:\n\n```ruby\n{details}```\n")
        start, end = TITLES["passes"].format(name, "|").split("|")
        for i in issues:
            if i["state"] == "open" and i["title"].startswith(start) and i["title"].endswith(end):
                api("PATCH", f"/issues/{i['number']}", {"title": title, "body": body})
                return f"updated issue {i['number']}"
    return f"opened issue {api('POST', '/issues', {'title': title, 'body': body})['number']}"


def main():
    brew = (HERE / "brew-version").read_text().strip()
    for name, check in (("Homebrew", check_brew), ("eos-cli", check_eos)):
        try:
            verdict, old, new, details = check(brew)
        except OSError as e:  # includes every urllib error
            print(f"::warning::{name} check was inconclusive: {e}")
            continue
        print(f"{name} {verdict}: recorded {old}, newest {new}", flush=True)
        if verdict == "inconclusive":
            print(f"::warning::{name} check was inconclusive, see the log")
        elif verdict in TITLES and "--report" in sys.argv[1:]:
            print(report(name, verdict, old, new, details))


if __name__ == "__main__":
    main()
