"""Stress the write paths: concurrent enquiries, malformed payloads, and method misuse.

A single SQLite file backing an enquiry queue must survive simultaneous submissions from
several guests. This script fires parallel requests at a live server and reports any 5xx,
any dropped submission, or any payload that should have been rejected but was stored.

Usage:
    python scripts/stress_api.py
    python scripts/stress_api.py --base-url http://127.0.0.1:8000 --workers 24
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def free_port(preferred: int) -> int:
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", preferred))
            return preferred
        except OSError:
            probe.bind(("127.0.0.1", 0))
            return probe.getsockname()[1]


def start_server(port: int, extra_env: dict[str, str]) -> subprocess.Popen:
    environment = {**os.environ, **extra_env}
    return subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(ROOT), env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def stop_server(server: subprocess.Popen) -> None:
    server.terminate()
    try:
        server.wait(timeout=10)
    except subprocess.TimeoutExpired:
        server.kill()


def wait_for_server(base: str, timeout: float = 45.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{base}/api/health", timeout=2) as response:
                if response.status == 200:
                    return True
        except Exception:
            time.sleep(0.4)
    return False


def stored_enquiries(database: Path) -> int:
    """Count rows written to the queue file â€” proof that accepted requests really persisted."""
    if not database.exists():
        return 0
    with sqlite3.connect(database) as connection:
        row = connection.execute("select count(*) from enquiries where name like 'Concurrent Guest%'").fetchone()
    return int(row[0]) if row else 0


def post(base: str, path: str, payload: dict | None, raw: bytes | None = None,
         content_type: str = "application/json") -> tuple[int, str]:
    body = raw if raw is not None else json.dumps(payload or {}).encode()
    request = urllib.request.Request(f"{base}{path}", data=body, method="POST",
                                     headers={"Content-Type": content_type,
                                              "User-Agent": "TPO-Stress/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except Exception as exc:
        return 0, f"{type(exc).__name__}: {exc}"


def valid_payload(index: int) -> dict:
    return {
        "name": f"Concurrent Guest {index}",
        "email": f"guest{index}@example.com",
        "message": f"Concurrent submission number {index} â€” please verify the queue write path.",
        "consent": True,
        "category": "hotels",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="")
    parser.add_argument("--port", type=int, default=8355)
    parser.add_argument("--workers", type=int, default=20)
    args = parser.parse_args()

    problems: list[str] = []
    if args.base_url:
        base = args.base_url.rstrip("/")
        database = Path(tempfile.gettempdir()) / "tpo_stress_remote.sqlite3"
        return run_checks(base, database, args.workers, problems)
    port = free_port(args.port)
    base = f"http://127.0.0.1:{port}"
    # Separate files per pass: SQLite keeps a handle open until the process exits on Windows.
    database = Path(tempfile.gettempdir()) / "tpo_stress_pass1.sqlite3"
    database.unlink(missing_ok=True)

    # Pass one: the limiter is opened wide so the write path itself is what gets exercised.
    server = start_server(port, {"TPO_DB_PATH": str(database), "TPO_LIMIT_ENQUIRY": "200"})
    try:
        if not wait_for_server(base):
            print("server did not start", file=sys.stderr)
            return 2
        run_checks(base, database, args.workers, problems)
        print(f"rows stored in the queue file: {stored_enquiries(database)}")
    finally:
        stop_server(server)

    # Pass two: a narrow limit must throttle politely rather than fail.
    database = Path(tempfile.gettempdir()) / "tpo_stress_pass2.sqlite3"
    database.unlink(missing_ok=True)
    server = start_server(port, {"TPO_DB_PATH": str(database), "TPO_LIMIT_ENQUIRY": "5"})
    try:
        if not wait_for_server(base):
            problems.append("server did not restart for the throttling pass")
        else:
            statuses = [post(base, "/api/enquiries", valid_payload(index))[0] for index in range(10)]
            accepted = statuses.count(200)
            throttled = statuses.count(429)
            print(f"throttling pass: accepted {accepted}, throttled {throttled}, statuses {statuses}")
            if accepted != 5 or throttled != 5:
                problems.append(f"limiter allowed {accepted} and throttled {throttled}; expected 5 and 5")
            if stored_enquiries(database) != 5:
                problems.append("throttled submissions were stored anyway")
    finally:
        stop_server(server)

    print(f"stress problems: {len(problems)}")
    for problem in problems:
        print(" -", problem)
    return 1 if problems else 0


def run_checks(base: str, database: Path, workers: int, problems: list[str]) -> int:
    results: list[tuple[int, str] | None] = [None] * workers
    barrier = threading.Barrier(workers)

    def submit(index: int) -> None:
        barrier.wait()
        results[index] = post(base, "/api/enquiries", valid_payload(index))

    threads = [threading.Thread(target=submit, args=(index,)) for index in range(workers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    accepted = 0
    references: set[str] = set()
    for result in results:
        status, body = result if result else (0, "thread returned no result")
        if status == 200:
            accepted += 1
            try:
                references.add(json.loads(body)["reference"])
            except Exception:
                problems.append(f"submission returned an unexpected body: {body[:120]}")
        elif status != 429:
            problems.append(f"submission returned HTTP {status}: {body[:120]}")

    print(f"concurrent submissions: {workers}, accepted: {accepted}, unique references: {len(references)}")
    if len(references) != accepted:
        problems.append("duplicate or missing reference numbers under concurrency")
    stored = stored_enquiries(database)
    if stored != accepted:
        problems.append(f"queue file holds {stored} rows but {accepted} submissions were accepted")

    # Payloads that must be rejected, and the status we expect.
    rejects = [
        ("missing consent", {"name": "A", "email": "a@example.com", "message": "no consent given here"}),
        ("bad email", {"name": "A", "email": "not-an-email", "message": "invalid address test", "consent": True}),
        ("oversized message", {"name": "A", "email": "a@example.com", "message": "x" * 6000, "consent": True}),
        ("unknown category", {"name": "A", "email": "a@example.com", "message": "unknown category test",
                              "consent": True, "category": "spaceships"}),
        ("honeypot filled", {"name": "A", "email": "a@example.com", "message": "bot submission here",
                             "consent": True, "website": "http://spam.example"}),
    ]
    for label, payload in rejects:
        status, body = post(base, "/api/enquiries", payload)
        if status == 200:
            problems.append(f"{label} was accepted but should be rejected")
        elif status >= 500:
            problems.append(f"{label} caused HTTP {status}: {body[:120]}")
        else:
            print(f"rejected as expected ({status}): {label}")

    status, _ = post(base, "/api/enquiries", None, raw=b"{not json", content_type="application/json")
    if status >= 500 or status == 0:
        problems.append(f"malformed JSON caused HTTP {status}")
    else:
        print(f"rejected as expected ({status}): malformed JSON")

    status, _ = post(base, "/api/enquiries", None, raw=b"", content_type="text/plain")
    if status >= 500 or status == 0:
        problems.append(f"wrong content type caused HTTP {status}")
    else:
        print(f"rejected as expected ({status}): non-JSON content type")

    status, _ = post(base, "/api/concierge/parse", {"text": "x" * 5000})
    if status >= 500:
        problems.append(f"oversized brief caused HTTP {status}")

    status, body = post(base, "/api/office/status", {"status": "in_review"})
    if status == 200:
        problems.append("anonymous visitor was allowed to change a request status")
    else:
        print(f"rejected as expected ({status}): anonymous status change")

    status, _ = post(base, "/api/catalog", {"limit": 1})
    if status >= 500:
        problems.append(f"POST to a read endpoint caused HTTP {status}")

    print(f"stress problems: {len(problems)}")
    for problem in problems:
        print(" -", problem)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())

