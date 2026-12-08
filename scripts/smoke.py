"""Real HTTP smoke check; a wrong status, body or version returns nonzero."""
import argparse
import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


def check(base_url, expected_version, attempts=20, delay=1):
    last_error = None
    for _ in range(attempts):
        try:
            with urlopen(f"{base_url}/health", timeout=5) as response:
                health = json.load(response)
            if health != {"status": "ok"}:
                raise ValueError(f"Unexpected health response: {health!r}")
            with urlopen(f"{base_url}/", timeout=5) as response:
                index = json.load(response)
            if index.get("service") != "demo-app":
                raise ValueError(f"Unexpected service: {index!r}")
            if index.get("version") != expected_version:
                raise ValueError(f"Expected {expected_version!r}, received {index!r}")
            print(json.dumps(health))
            print(json.dumps(index))
            return
        except (HTTPError, URLError, ValueError, TimeoutError, OSError) as error:
            last_error = error
            time.sleep(delay)
    raise SystemExit(f"Smoke check failed after {attempts} attempts: {last_error}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--expected-version", required=True)
    parser.add_argument("--attempts", type=int, default=20)
    args = parser.parse_args()
    check(args.base_url.rstrip("/"), args.expected_version, attempts=args.attempts)
