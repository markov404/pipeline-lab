"""Reject an incomplete full-cycle run even if a shell command returned success."""
import json
from pathlib import Path


def verify():
    evidence = Path(__file__).resolve().parents[1] / "report" / "evidence"

    def read(name):
        return json.loads((evidence / name).read_text(encoding="utf-8"))

    for filename in ("release-0.1.0.json", "release-1.0.0.json", "release-1.0.1.json",
                     "rollback-1.0.0.json", "rollback-1.0.1.json"):
        report = read(filename)
        if report.get("success") is not True:
            raise SystemExit(f"Incomplete execution: {filename}")
    for name, version in (("http-1.0.0.json", "1.0.0"), ("http-1.0.1.json", "1.0.1"),
                          ("http-after-rollback.json", "1.0.0")):
        if read(name).get("version") != version:
            raise SystemExit(f"Unexpected HTTP version in {name}")
    if read("http-1.0.1.json").get("deployment") != "release":
        raise SystemExit("Visible release change missing")
    if "deployment" in read("http-after-rollback.json"):
        raise SystemExit("Rollback did not restore the original response")
    if read("final-health.json") != {"status": "ok"}:
        raise SystemExit("Application is not healthy")
    ids = (evidence / "promoted-image-ids.txt").read_text().strip().splitlines()
    if len(ids) != 2 or not ids[0] or ids[0] != ids[1]:
        raise SystemExit("Staging and release image IDs do not match")
    if read("rollback-1.0.0.json")["duration_seconds"] >= 60:
        raise SystemExit("Rollback took more than one minute")
    print("Verified: three releases, rollback, restored version, health and matching image IDs.")


if __name__ == "__main__":
    verify()
