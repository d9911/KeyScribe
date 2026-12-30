"""Decide what the Release workflow does and pass the answer to the next jobs.

A new version in app/Cargo.toml on the main branch, or its tag, makes a release once.
A manual start only builds the files.
"""

import os
import subprocess
import tomllib
from pathlib import Path

version = tomllib.loads(Path("app/Cargo.toml").read_text(encoding="utf-8"))["package"]["version"]
tag = f"v{version}"
if os.environ["GITHUB_REF_TYPE"] == "tag" and os.environ["GITHUB_REF_NAME"] != tag:
    raise SystemExit(f"Tag {os.environ['GITHUB_REF_NAME']} differs from Cargo.toml: expected {tag}")

manual = os.environ["GITHUB_EVENT_NAME"] == "workflow_dispatch"
listed = subprocess.run(
    ["gh", "release", "list", "--limit", "100", "--json", "tagName", "--jq", ".[].tagName"],
    check=True,
    capture_output=True,
    text=True,
).stdout.split()
publish = not manual and tag not in listed
build = manual or publish
with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
    output.write(f"tag={tag}\nbuild={str(build).lower()}\npublish={str(publish).lower()}\n")
print(f"{tag}: build {build}, publish {publish}")
