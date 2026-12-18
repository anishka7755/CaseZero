"""End-to-end smoke test for the CaseZero FastAPI backend."""

import os
import sqlite3
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_URL = "http://127.0.0.1:8000"
API_DIR = Path(__file__).resolve().parent.parent / "api"
ENV_PATH = API_DIR / ".env"
DB_PATH = API_DIR / "case0_app.db"


def main() -> int:
    load_dotenv(ENV_PATH)

    # 1. GET /health
    health_res = requests.get(f"{BASE_URL}/health", timeout=10)
    assert health_res.status_code == 200, f"/health failed: {health_res.status_code}"
    assert health_res.json() == {"status": "ok"}, f"Unexpected /health payload: {health_res.json()}"
    print("Step 1: GET /health -> ok")

    # 2. POST /auth/demo (guest login)
    demo_res = requests.post(f"{BASE_URL}/auth/demo", timeout=15)
    assert demo_res.status_code == 200, f"/auth/demo failed: {demo_res.status_code} {demo_res.text}"
    token = demo_res.json().get("access_token")
    assert token, "Missing access_token from /auth/demo"
    headers = {"Authorization": f"Bearer {token}"}
    print(f"Step 2: Guest login -> {demo_res.json().get('detective_name')}")

    # 3. GET /ai/cases/ -> 3 seeded cases, 5 suspects, 6 evidence, no leaks, description null
    cases_res = requests.get(f"{BASE_URL}/ai/cases/", headers=headers, timeout=15)
    assert cases_res.status_code == 200, f"/ai/cases/ failed: {cases_res.status_code} {cases_res.text}"
    assert "is_guilty" not in cases_res.text, "SECURITY FAILURE: 'is_guilty' leaked in /ai/cases/"
    assert "cipher_word" not in cases_res.text, "SECURITY FAILURE: 'cipher_word' leaked in /ai/cases/"

    cases = cases_res.json()
    assert len(cases) >= 3, f"Expected >= 3 seeded cases, got {len(cases)}"
    target_case = cases[0]
    case_id = target_case["id"]
    suspects = target_case["suspects"]
    evidence = target_case["evidence"]
    assert len(suspects) == 5, f"Expected 5 suspects, got {len(suspects)}"
    assert len(evidence) == 6, f"Expected 6 evidence items, got {len(evidence)}"
    ev0 = evidence[0]
    assert ev0["description"] is None, "Evidence description must be null before decryption"
    assert ev0["decrypted"] is False, "Evidence decrypted must be False before decryption"
    print(f"Step 3: Verified {len(cases)} cases, 5 suspects, 6 evidence, zero leaks, gated description.")

    # 4. Wrong guess does not unlock
    wrong_dec = requests.post(
        f"{BASE_URL}/ai/evidence/{ev0['id']}/decrypt",
        json={"guess": "WRONGWORD"},
        headers=headers,
        timeout=15,
    )
    assert wrong_dec.status_code == 200, f"Decrypt wrong guess failed: {wrong_dec.status_code}"
    assert wrong_dec.json().get("correct") is False, "Wrong guess unexpectedly unlocked evidence"
    print("Step 4: Wrong decryption guess rejected.")

    # 5. Right guess (read from SQLite, test-only) unlocks
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT cipher_word FROM evidence WHERE id = ?", (ev0["id"],)).fetchone()
        assert row, f"Evidence {ev0['id']} not found in SQLite"
        cipher_word = row[0]

        guilty_row = conn.execute(
            "SELECT id, name FROM suspects WHERE case_id = ? AND is_guilty = 1", (case_id,)
        ).fetchone()
        innocent_row = conn.execute(
            "SELECT id, name FROM suspects WHERE case_id = ? AND is_guilty = 0", (case_id,)
        ).fetchone()
        assert guilty_row and innocent_row, "Could not locate guilty/innocent suspects in SQLite"
        guilty_id, guilty_name = guilty_row
        innocent_id, innocent_name = innocent_row

    right_dec = requests.post(
        f"{BASE_URL}/ai/evidence/{ev0['id']}/decrypt",
        json={"guess": cipher_word},
        headers=headers,
        timeout=15,
    )
    assert right_dec.status_code == 200, f"Decrypt right guess failed: {right_dec.status_code}"
    assert right_dec.json().get("correct") is True, "Right guess did not unlock evidence"
    assert right_dec.json().get("description"), "Unlocked evidence missing description"
    print("Step 5: Correct decryption guess unlocked evidence.")

    # 6. Guest cannot call admin endpoints (403)
    gen_res = requests.post(f"{BASE_URL}/ai/generate-case/", params={"theme": "noir"}, headers=headers, timeout=15)
    assert gen_res.status_code == 403, f"Guest generate-case should be 403, got {gen_res.status_code}"
    del_res = requests.delete(f"{BASE_URL}/ai/delete-case/{case_id}", headers=headers, timeout=15)
    assert del_res.status_code == 403, f"Guest delete-case should be 403, got {del_res.status_code}"
    print("Step 6: Guest blocked (403) from admin endpoints.")

    # 7. Interrogate returns a reply; if TEST_DAILY_CAP=1, second call returns 429
    interrogate_res = requests.post(
        f"{BASE_URL}/ai/interrogate/",
        json={"case_id": case_id, "suspect_id": suspects[0]["id"], "question": "Where were you?"},
        headers=headers,
        timeout=45,
    )
    assert interrogate_res.status_code == 200, f"Interrogate failed: {interrogate_res.status_code} {interrogate_res.text}"
    assert interrogate_res.json().get("reply"), "Empty interrogation reply"
    print(f"Step 7a: Interrogation reply -> {interrogate_res.json()['reply']}")

    if os.getenv("TEST_DAILY_CAP") == "1":
        cap_res = requests.post(
            f"{BASE_URL}/ai/interrogate/",
            json={"case_id": case_id, "suspect_id": suspects[0]["id"], "question": "One more question?"},
            headers=headers,
            timeout=15,
        )
        assert cap_res.status_code == 429, f"Expected 429 on daily cap, got {cap_res.status_code}: {cap_res.text}"
        print("Step 7b: Daily cap enforced (429).")

    # 8. Reveal-truth is 403 before solving / <2 wrong attempts
    truth_before = requests.get(f"{BASE_URL}/ai/reveal-truth/{case_id}", headers=headers, timeout=15)
    assert truth_before.status_code == 403, f"reveal-truth before accusation should be 403, got {truth_before.status_code}"

    # 9. Wrong accusation -> success=False, reveal-truth still 403
    wrong_accuse = requests.post(
        f"{BASE_URL}/ai/accuse/",
        json={"case_id": case_id, "suspect_id": innocent_id},
        headers=headers,
        timeout=45,
    )
    assert wrong_accuse.status_code == 200, f"Wrong accusation failed: {wrong_accuse.status_code} {wrong_accuse.text}"
    wrong_data = wrong_accuse.json()
    assert wrong_data["success"] is False
    print(f"Step 9a: Wrong accusation ({innocent_name}) narrative ->\n{wrong_data['narrative']}\n")

    truth_after_one = requests.get(f"{BASE_URL}/ai/reveal-truth/{case_id}", headers=headers, timeout=15)
    assert truth_after_one.status_code == 403, f"reveal-truth after 1 wrong attempt should be 403, got {truth_after_one.status_code}"

    # 10. Right accusation -> success=True, reveal-truth works
    right_accuse = requests.post(
        f"{BASE_URL}/ai/accuse/",
        json={"case_id": case_id, "suspect_id": guilty_id},
        headers=headers,
        timeout=45,
    )
    assert right_accuse.status_code == 200, f"Right accusation failed: {right_accuse.status_code} {right_accuse.text}"
    right_data = right_accuse.json()
    assert right_data["success"] is True
    print(f"Step 10a: Right accusation ({guilty_name}) narrative ->\n{right_data['narrative']}\n")

    truth_after_solve = requests.get(f"{BASE_URL}/ai/reveal-truth/{case_id}", headers=headers, timeout=15)
    assert truth_after_solve.status_code == 200, f"reveal-truth after solve failed: {truth_after_solve.status_code}"
    assert truth_after_solve.json().get("name") == guilty_name
    print(f"Step 10b: Reveal truth after solve -> {truth_after_solve.json()['name']}")

    print("\nALL SMOKE TESTS PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
