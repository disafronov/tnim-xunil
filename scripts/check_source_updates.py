#!/usr/bin/env python3
"""Check whether the Linux Mint source package has a newer published version."""
import argparse
from pathlib import Path
import re
import subprocess

import yaml


def newer(candidate, current):
    return subprocess.run(
        ["dpkg", "--compare-versions", candidate, "gt", current],
        check=False,
    ).returncode == 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()

    manifest = args.manifest
    data = yaml.safe_load(manifest.read_text())
    source = data["source"]
    package, current = source["package"], source["version"]

    # The source version is pinned in the manifest; Mint can retain versions
    # carrying an older release suffix in newer distribution indices.
    # Restrict to the configured Mint archive rather than the version suffix.
    indices = subprocess.check_output(
        ["apt-get", "indextargets", "--format", "$(FILENAME)",
         "Created-By: Sources", "Origin: linuxmint"],
        text=True,
    ).splitlines()
    candidates = []
    for index in indices:
        output = subprocess.check_output(
            ["/usr/lib/apt/apt-helper", "cat-file", index], text=True,
        )
        for record in re.split(r"\n\s*\n", output):
            if re.search(r"^Package:\s*" + re.escape(package) + r"\s*$",
                         record, re.MULTILINE):
                candidates.extend(re.findall(
                    r"^Version:\s*(\S+)\s*$", record, re.MULTILINE,
                ))
    if not candidates:
        raise RuntimeError(f"No {package} source versions for {distro} in APT indices")

    latest = candidates[0]
    for version in candidates[1:]:
        if newer(version, latest):
            latest = version

    if not newer(latest, current):
        print(f"{package}: no update ({current}; latest: {latest})")
        return

    original = manifest.read_text()
    pattern = r'(?m)^(\s*version:\s*)["\']?' + re.escape(current) + r'["\']?(\s*)$'
    updated, count = re.subn(pattern, lambda m: f'{m.group(1)}"{latest}"{m.group(2)}', original)
    if count != 1:
        raise RuntimeError("Cannot uniquely locate the pinned source version")
    manifest.write_text(updated)
    print(f"{package}: {current} -> {latest}")


if __name__ == "__main__":
    main()
