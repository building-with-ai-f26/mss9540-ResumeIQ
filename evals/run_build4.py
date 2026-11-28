"""Capture one response per fictional case for human scoring."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base_url", help="ResumeIQ base URL")
    parser.add_argument("output", type=Path, help="New JSON Lines output file")
    parser.add_argument("--revision", required=True, help="Revision being evaluated")
    parser.add_argument("--case", action="append", help="Run only this case ID (repeatable)")
    args = parser.parse_args()

    origin = urlsplit(args.base_url)
    if (
        not origin.hostname
        or origin.username is not None
        or origin.path not in ("", "/")
        or origin.query
        or origin.fragment
        or not (
            origin.scheme == "https"
            or (origin.scheme == "http" and origin.hostname in ("localhost", "127.0.0.1", "::1"))
        )
    ):
        parser.error("Use an HTTPS origin or local HTTP origin without credentials.")

    cases = json.loads(Path(__file__).with_name("build4-cases.json").read_text())
    if args.case:
        unknown = set(args.case) - {case["id"] for case in cases}
        if unknown:
            parser.error(f"Unknown case IDs: {', '.join(sorted(unknown))}")
        cases = [case for case in cases if case["id"] in args.case]

    with args.output.open("x", encoding="utf-8") as output:
        for case in cases:
            started = datetime.now(timezone.utc).isoformat()
            payload = {
                "mode": "ai",
                "resume": case["resume"],
                "job_description": case["job_description"],
            }
            request = Request(
                args.base_url.rstrip("/") + "/api/analyze",
                data=json.dumps(payload).encode(),
                headers={"Content-Type": "application/json"},
            )
            record = {"case": case["id"], "revision": args.revision, "started_utc": started}
            try:
                with urlopen(request, timeout=90) as response:
                    record["http_status"] = response.status
                    record["response"] = json.load(response)
            except HTTPError as error:
                record["http_status"] = error.code
                record["error"] = error.reason
                if error.headers.get("Retry-After"):
                    record["retry_after"] = error.headers["Retry-After"]
            except (URLError, TimeoutError, ValueError) as error:
                record["error"] = str(error)

            print(json.dumps(record), file=output, flush=True)
            print(f"{case['id']}: {record.get('http_status', 'request failed')}")
            if "error" in record:
                return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
