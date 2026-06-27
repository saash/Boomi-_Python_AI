#!/usr/bin/env python3
"""Invoke a Boomi process using the AtomSphere REST API."""

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_BASE_URL = "https://api.boomi.com"


def build_basic_auth_header(username: str, password: str) -> str:
    credentials = f"{username}:{password}"
    encoded = base64.b64encode(credentials.encode("utf-8")).decode("ascii")
    return f"Basic {encoded}"


def get_configuration() -> dict:
    parser = argparse.ArgumentParser(
        description="Invoke a Boomi AtomSphere process using REST API authentication."
    )
    parser.add_argument("--account-id", help="Boomi account ID or tenant ID")
    parser.add_argument("--username", help="Boomi AtomSphere username")
    parser.add_argument("--password", help="Boomi AtomSphere password")
    parser.add_argument("--process-id", help="Process ID to invoke")
    parser.add_argument("--environment-id", help="Environment ID where the process should run")
    parser.add_argument(
        "--base-url",
        default=os.environ.get("BOOMI_BASE_URL", DEFAULT_BASE_URL),
        help=f"Boomi API base URL (default: {DEFAULT_BASE_URL})",
    )
    parser.add_argument(
        "--async",
        dest="async_exec",
        action="store_true",
        help="Execute the process asynchronously if supported by the API.",
    )
    args = parser.parse_args()

    config = {
        "account_id": args.account_id or os.environ.get("BOOMI_ACCOUNT_ID"),
        "username": args.username or os.environ.get("BOOMI_USERNAME"),
        "password": args.password or os.environ.get("BOOMI_PASSWORD"),
        "process_id": args.process_id or os.environ.get("BOOMI_PROCESS_ID"),
        "environment_id": args.environment_id or os.environ.get("BOOMI_ENVIRONMENT_ID"),
        "base_url": args.base_url,
        "async_exec": args.async_exec,
    }

    missing = [key for key, value in config.items() if value is None and key != "async_exec"]
    if missing:
        parser.error(
            "Missing required configuration. Provide command-line arguments or environment variables: "
            + ", ".join(missing)
        )

    return config


def build_execute_url(base_url: str, account_id: str, process_id: str, environment_id: str, async_exec: bool) -> str:
    base_url = base_url.rstrip("/")
    query = {"environmentId": environment_id}
    if async_exec:
        query["async"] = "true"
    query_string = urllib.parse.urlencode(query)
    return f"{base_url}/api/rest/v1/{urllib.parse.quote(account_id)}/Process/{urllib.parse.quote(process_id)}/execute?{query_string}"


def send_request(url: str, username: str, password: str, payload: dict) -> dict:
    body = json.dumps(payload).encode("utf-8")
    headers = {
        "Authorization": build_basic_auth_header(username, password),
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")

    try:
        with urllib.request.urlopen(request) as response:
            response_text = response.read().decode("utf-8")
            if not response_text:
                return {"status": response.status, "message": "No response body returned."}
            try:
                return json.loads(response_text)
            except json.JSONDecodeError:
                return {"status": response.status, "raw_response": response_text}
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="ignore")
        raise RuntimeError(
            f"HTTP {exc.code} {exc.reason}: {error_body}"
        ) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Failed to connect to Boomi API: {exc.reason}") from exc


def main() -> int:
    config = get_configuration()
    endpoint_url = build_execute_url(
        config["base_url"],
        config["account_id"],
        config["process_id"],
        config["environment_id"],
        config["async_exec"],
    )

    payload = {
        "processId": config["process_id"],
        "environmentId": config["environment_id"],
    }

    print("Invoking Boomi process:")
    print(f"  Base URL: {config['base_url']}")
    print(f"  Account ID: {config['account_id']}")
    print(f"  Process ID: {config['process_id']}")
    print(f"  Environment ID: {config['environment_id']}")
    print(f"  Async: {config['async_exec']}")
    print(f"  Endpoint: {endpoint_url}")

    try:
        result = send_request(
            endpoint_url,
            config["username"],
            config["password"],
            payload,
        )
    except RuntimeError as exc:
        print(f"Error invoking Boomi process: {exc}", file=sys.stderr)
        return 1

    print("Boomi API response:")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
