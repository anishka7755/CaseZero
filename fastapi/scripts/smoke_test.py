"""Smoke test for the CaseZero FastAPI + Gemini round trip."""

import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_URL = "http://127.0.0.1:8000"
ENV_PATH = Path(__file__).resolve().parent.parent / "api" / ".env"


def main() -> int:
    load_dotenv(ENV_PATH)
    raw_admins = os.getenv("ADMIN_USERNAMES", "")
    admin_names = [name.strip() for name in raw_admins.split(",") if name.strip()]
    if not admin_names:
        print("ERROR: ADMIN_USERNAMES is not configured.", file=sys.stderr)
        return 1

    username = admin_names[0]
    password = "SmokeTestPassword123!"

    # 1. Register user (or reuse if already registered) and log in via /auth/token
    reg_res = requests.post(
        f"{BASE_URL}/auth/",
        json={"username": username, "password": password},
        timeout=15,
    )
    if reg_res.status_code not in (201, 400):
        print(f"Step 1 (register) failed: {reg_res.status_code} {reg_res.text}", file=sys.stderr)
        return 1
    if reg_res.status_code == 400 and "already taken" not in reg_res.text.lower():
        print(f"Step 1 (register) failed: {reg_res.status_code} {reg_res.text}", file=sys.stderr)
        return 1
    print(f"Step 1a: Register status {reg_res.status_code}")

    token_res = requests.post(
        f"{BASE_URL}/auth/token",
        data={"username": username, "password": password},
        timeout=15,
    )
    if token_res.status_code != 200:
        print(f"Step 1 (login) failed: {token_res.status_code} {token_res.text}", file=sys.stderr)
        return 1
    token = token_res.json().get("access_token")
    if not token:
        print("Step 1 (login) failed: access_token missing in response.", file=sys.stderr)
        return 1
    headers = {"Authorization": f"Bearer {token}"}
    print("Step 1b: Authenticated successfully.")

    # 2. POST /ai/generate-case/?theme=noir
    gen_res = requests.post(
        f"{BASE_URL}/ai/generate-case/",
        params={"theme": "noir"},
        headers=headers,
        timeout=90,
    )
    if gen_res.status_code != 200:
        print(f"Step 2 (generate-case) failed: {gen_res.status_code} {gen_res.text}", file=sys.stderr)
        return 1
    gen_data = gen_res.json()
    case_id = gen_data.get("case_id")
    if not case_id:
        print(f"Step 2 (generate-case) failed: missing case_id in {gen_data}", file=sys.stderr)
        return 1
    print(f"Step 2: Generated case_id={case_id} ({gen_data.get('title')})")

    # 3. GET /ai/cases/ and assert 5 suspects, 6 evidence items, and no is_guilty
    cases_res = requests.get(f"{BASE_URL}/ai/cases/", headers=headers, timeout=15)
    if cases_res.status_code != 200:
        print(f"Step 3 (get cases) failed: {cases_res.status_code} {cases_res.text}", file=sys.stderr)
        return 1
    assert "is_guilty" not in cases_res.text, "SECURITY FAILURE: 'is_guilty' found in /ai/cases/ response!"
    cases = cases_res.json()
    target_case = next((c for c in cases if c.get("id") == case_id), None)
    if target_case is None:
        print(f"Step 3 failed: case_id={case_id} not found in /ai/cases/", file=sys.stderr)
        return 1
    suspects = target_case.get("suspects", [])
    evidence = target_case.get("evidence", [])
    assert len(suspects) == 5, f"Expected 5 suspects, got {len(suspects)}"
    assert len(evidence) == 6, f"Expected 6 evidence items, got {len(evidence)}"
    print("Step 3: Verified 5 suspects, 6 evidence items, and no 'is_guilty' in response.")

    first_suspect_id = suspects[0]["id"]

    # 4. POST /ai/interrogate/
    interrogate_res = requests.post(
        f"{BASE_URL}/ai/interrogate/",
        json={
            "case_id": case_id,
            "suspect_id": first_suspect_id,
            "question": "Where were you last night?",
        },
        headers=headers,
        timeout=60,
    )
    if interrogate_res.status_code != 200:
        print(
            f"Step 4 (interrogate) failed: {interrogate_res.status_code} {interrogate_res.text}",
            file=sys.stderr,
        )
        return 1
    reply = interrogate_res.json().get("reply")
    print(f"Step 4: Suspect reply -> {reply}")

    # 5. POST /ai/accuse/
    accuse_res = requests.post(
        f"{BASE_URL}/ai/accuse/",
        json={"case_id": case_id, "suspect_id": first_suspect_id},
        headers=headers,
        timeout=60,
    )
    if accuse_res.status_code != 200:
        print(f"Step 5 (accuse) failed: {accuse_res.status_code} {accuse_res.text}", file=sys.stderr)
        return 1
    accuse_data = accuse_res.json()
    print(f"Step 5: success={accuse_data.get('success')}")
    print(f"Step 5: narrative={accuse_data.get('narrative')}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
