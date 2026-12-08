"""Create the four Artifactory repositories used in the lab (localhost only)."""
import base64
import argparse
import json
import os
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE_URL = os.environ.get("ARTIFACTORY_URL", "http://127.0.0.1:8081/artifactory")


def credentials():
    path = Path(__file__).resolve().parents[1] / ".local" / "registry-credentials.json"
    local = json.loads(path.read_text()) if path.exists() else {}
    return (os.environ.get("ARTIFACTORY_USER", local.get("user", "admin")),
            os.environ.get("ARTIFACTORY_PASSWORD", local.get("password", "password")))


def api(method, path, data=None, content_type="application/json"):
    user, password = credentials()
    encoded = base64.b64encode(f"{user}:{password}".encode()).decode()
    if isinstance(data, dict):
        data = json.dumps(data).encode()
    elif isinstance(data, str):
        data = data.encode()
    request = Request(
        f"{BASE_URL}{path}", data=data, method=method,
        headers={"Authorization": f"Basic {encoded}", "Content-Type": content_type},
    )
    for attempt in range(5):
        try:
            with urlopen(request, timeout=90) as response:
                result = response.read().decode()
            break
        except HTTPError as error:
            message = error.read().decode(errors="replace")
            if attempt < 4 and "blocked due to recurrent request failures" in message:
                print("JCR temporary authentication lock: retrying after eight seconds.", flush=True)
                time.sleep(8)
                continue
            raise RuntimeError(f"{method} {path}: HTTP {error.code}: {message}") from error
    try:
        return json.loads(result)
    except ValueError:
        return result


def setup(browser=False):
    # JCR refuses Docker requests before its first-run EULA is accepted.
    print(api("POST", "/ui/jcr/eula/accept"))
    print(api("PUT", "/api/system/configuration/baseUrl",
              "http://localhost:8081", "text/plain"))
    if browser:
        from registry_browser import configure_browser
        configure_browser(*credentials())
        print("Authenticated JCR version:", api("GET", "/api/system/version"))
        return
    repositories = [
        {"key": "docker-ghcr", "rclass": "remote", "packageType": "docker",
         "url": "https://ghcr.io", "dockerApiVersion": "V2",
         "enableTokenAuthentication": True, "storeArtifactsLocally": True},
        {"key": "docker-staging-local", "rclass": "local", "packageType": "docker"},
        {"key": "docker-release-local", "rclass": "local", "packageType": "docker"},
        {"key": "docker", "rclass": "virtual", "packageType": "docker",
         "repositories": ["docker-ghcr"]},
    ]
    for config in repositories:
        config["repoLayoutRef"] = "simple-default"
        print(api("PUT", f"/api/repositories/{config['key']}", config))
    print(json.dumps(api("GET", "/api/repositories"), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", action="store_true", help="Use the free JCR repository UI")
    setup(parser.parse_args().browser)
