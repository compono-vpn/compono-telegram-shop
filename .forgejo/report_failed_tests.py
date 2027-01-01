"""Puts the names of failed tests on the commit: agents cannot read the build log."""

import json
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

MAX_TESTS = 5
MAX_TEXT = 250


def failed_tests(report: Path) -> list[str]:
    if not report.exists():
        return ["stopped before the tests wrote a report"]
    lines = []
    for case in ET.parse(report).iter("testcase"):
        for problem in (*case.findall("failure"), *case.findall("error")):
            reason = (problem.get("message") or "").split("\n")[0]
            if reason == "collection failure":
                reason = (problem.text or reason).strip().split("\n")[-1]
            lines.append(f"{case.get('classname')}::{case.get('name')}: {reason}"[:MAX_TEXT])
    return lines or ["every test passed, another step failed"]


def post(number: int, text: str) -> None:
    server, repo, sha = (os.environ[f"GITHUB_{k}"] for k in ("SERVER_URL", "REPOSITORY", "SHA"))
    body = {"context": f"failed test {number}", "state": "warning", "description": text}
    request = urllib.request.Request(
        f"{server}/api/v1/repos/{repo}/statuses/{sha}",
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"token {os.environ['TOKEN']}",
            "Content-Type": "application/json",
            "User-Agent": "compono-build",
        },
    )
    urllib.request.urlopen(request, timeout=20).close()


if __name__ == "__main__":
    for index, line in enumerate(failed_tests(Path(sys.argv[1]))[:MAX_TESTS], 1):
        post(index, line)
