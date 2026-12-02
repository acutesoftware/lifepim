"""Verify the production proxy with the CA Pocket trusts."""

import json
import ssl
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPSHandler, ProxyHandler, Request, build_opener


def main(base_url, ca_file):
    opener = build_opener(
        ProxyHandler({}),
        HTTPSHandler(context=ssl.create_default_context(cafile=ca_file)),
    )
    api = base_url + "/api/pocket/v1"
    for attempt in range(15):
        try:
            with opener.open(api + "/health", timeout=2) as response:
                health = json.load(response)
            break
        except (URLError, TimeoutError):
            if attempt == 14:
                raise
            time.sleep(1)
    if health.get("service") != "lifepim-pocket" or health.get("ok") is not True:
        raise RuntimeError("Unexpected Pocket health response")

    for method, url, expected in (
        ("GET", api + "/sync/manifest", 401),
        ("POST", api + "/auth/pairing-codes", 404),
        ("GET", base_url + "/notes/", 404),
    ):
        try:
            with opener.open(Request(url, method=method), timeout=2) as response:
                actual = response.status
        except HTTPError as error:
            actual = error.code
            error.close()
        if actual != expected:
            raise RuntimeError(f"{url} returned {actual}, expected {expected}")
    print("Pocket HTTPS, token enforcement, and LAN route restrictions verified.")


if __name__ == "__main__":
    main(*sys.argv[1:])
