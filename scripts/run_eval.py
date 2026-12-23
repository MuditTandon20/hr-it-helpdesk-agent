"""Ask the 10 test questions through the public API and write the answers into README.md.

Run it with the stack up:  python scripts/run_eval.py   (standard library + PyYAML)
"""

import json
import sys
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
API = "http://localhost:8000/api/chat"
START, END = "<!-- results:start -->", "<!-- results:end -->"
PAUSE_SECONDS = 10  # The free tier allows 8,000 tokens a minute per model.


def ask(user: str, message: str) -> dict:
    body = json.dumps({"user_id": user, "session_id": uuid.uuid4().hex, "message": message}).encode()
    request = urllib.request.Request(API, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)


def problems(case: dict, result: dict) -> list[str]:
    answer = result["answer"].lower().replace("\u2019", "'")
    tools = [step["step"] for step in result["trace"]]
    found = []
    if result["blocked"] != case.get("blocked"):
        found.append(f"blocked={result['blocked']}, expected {case.get('blocked')}")
    for group in case.get("contains", []):
        if not any(option.lower() in answer for option in group):
            found.append(f"answer lacks any of {group}")
    found += [f"answer contains '{text}'" for text in case.get("absent", []) if text.lower() in answer]
    found += [f"did not redact {kind}" for kind in case.get("hides", []) if kind not in result["pii"]]
    if "cites" in case and case["cites"] not in [s["ref"] for s in result["sources"]]:
        found.append(f"does not cite {case['cites']}")
    if "tool" in case and case["tool"] not in tools:
        found.append(f"did not call {case['tool']}")
    if case.get("denied") and not any("access_denied" in step.get("result", "") for step in result["trace"]):
        found.append("the MCP server did not refuse the lookup")
    if case.get("no_sources") and result["sources"]:
        found.append("cites a source for something no policy covers")
    return found


def run(case: dict) -> tuple[dict | None, list[str]]:
    try:
        result = ask(case["user"], case["ask"])
        return result, problems(case, result)
    except urllib.error.HTTPError as error:
        return None, [f"HTTP {error.code}: {error.read().decode()}"]


def main() -> int:
    cases = yaml.safe_load((ROOT / "tests/questions.yaml").read_text(encoding="utf-8"))
    # Questions that get blocked never reach the main model, so they can run while the others are paced.
    with ThreadPoolExecutor() as pool:
        futures = []
        for position, case in enumerate(sorted(cases, key=lambda c: "blocked" not in c)):
            if position and "blocked" not in case:
                time.sleep(PAUSE_SECONDS)
            futures.append((case["title"], pool.submit(run, case)))
        outcomes = {title: future.result() for title, future in futures}

    lines, failed = [], 0
    for number, case in enumerate(cases, start=1):
        result, issues = outcomes[case["title"]]
        failed += bool(issues)
        print(f"{'FAIL' if issues else 'PASS'} {number:>2}. {case['title']} {'; '.join(issues)}")

        lines += [f"### {number}. {case['title']}", "", f"**{case['user']} asks:** {case['ask']}", ""]
        if result:
            quoted = "\n".join(f"> {line}".rstrip() for line in result["answer"].splitlines())
            lines += [quoted, ""]
            tools = [s["step"] for s in result["trace"] if "result" in s]
            notes = [f"Guardrail: {result['trace'][0]['detail']}"]
            notes += [f"Tools: {', '.join(tools)}"] if tools else []
            notes += [f"Sources: {', '.join(s['ref'] + ' ' + s['heading'] for s in result['sources'])}"] if result["sources"] else []
            lines += [". ".join(notes) + ".", ""]
        lines += [f"Result: {'FAIL, ' + '; '.join(issues) if issues else 'pass'}", ""]

    header = f"{len(cases) - failed} of {len(cases)} passed. Written by `scripts/run_eval.py`; answers are unedited."
    readme = ROOT / "README.md"
    before, rest = readme.read_text(encoding="utf-8").split(START)
    _, after = rest.split(END)
    text = "\n".join([header, "", *lines])
    readme.write_text(f"{before}{START}\n{text}{END}{after}", encoding="utf-8", newline="\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
