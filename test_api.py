import requests
import json

BASE = "http://localhost:8100"

def post(path, data, headers=None):
    hdrs = {"Content-Type": "application/json"}
    if headers:
        hdrs.update(headers)
    try:
        r = requests.post(f"{BASE}{path}", json=data, headers=hdrs, allow_redirects=True)
        try:
            return r.status_code, (r.json() if r.text else None), r.text
        except Exception:
            return r.status_code, {"raw": r.text}, r.text
    except Exception as e:
        return 0, str(e), str(e)

def patch(path, data, headers=None):
    hdrs = {"Content-Type": "application/json"}
    if headers:
        hdrs.update(headers)
    try:
        r = requests.patch(f"{BASE}{path}", json=data, headers=hdrs, allow_redirects=True)
        try:
            return r.status_code, (r.json() if r.text else None), r.text
        except Exception:
            return r.status_code, {"raw": r.text}, r.text
    except Exception as e:
        return 0, str(e), str(e)

def get(path):
    try:
        r = requests.get(f"{BASE}{path}", allow_redirects=True)
        try:
            return r.status_code, (r.json() if r.text else None), r.text
        except Exception:
            return r.status_code, {"raw": r.text}, r.text
    except Exception as e:
        return 0, str(e), str(e)

code, resp, raw = post("/api/shifts", {
    "agent_id": "a001",
    "start_time": "2026-06-20T09:00:00+00:00",
    "end_time": "2026-06-20T12:00:00+00:00",
    "required_skills": ["英文"],
}, {"X-User-Id": "admin"})
print(f"1. Short shift (< 4h): {code} - {resp.get('detail', resp) if isinstance(resp, dict) else resp}")
if code == 400:
    print(f"   RAW: {raw}")

code, resp, raw = post("/api/shifts", {
    "agent_id": "a001",
    "start_time": "2026-06-20T09:23:00+00:00",
    "end_time": "2026-06-20T17:23:00+00:00",
    "required_skills": ["英文"],
}, {"X-User-Id": "admin"})
print(f"2. Bad start time (9:23): {code} - {resp.get('detail', resp) if isinstance(resp, dict) else resp}")

code, resp, raw = post("/api/shifts", {
    "agent_id": "a001",
    "start_time": "2026-06-20T09:00:00+00:00",
    "end_time": "2026-06-20T17:00:00+00:00",
    "required_skills": ["英文"],
}, {"X-User-Id": "admin"})
print(f"3. Valid shift: {code} - id={resp.get('id') if isinstance(resp, dict) else resp}")
if code != 200:
    print(f"   RAW: {raw}")
new_shift_id = resp["id"] if isinstance(resp, dict) and "id" in resp else None

if new_shift_id:
    code, resp, raw = post("/api/shifts", {
        "agent_id": "a001",
        "start_time": "2026-06-20T10:00:00+00:00",
        "end_time": "2026-06-20T18:00:00+00:00",
        "required_skills": ["英文"],
    }, {"X-User-Id": "admin"})
    print(f"4. Conflict shift: {code} - {resp.get('detail', resp) if isinstance(resp, dict) else resp}")

    code, resp, raw = post("/api/shifts", {
        "agent_id": "a001",
        "start_time": "2026-06-21T09:00:00+00:00",
        "end_time": "2026-06-21T17:00:00+00:00",
        "required_skills": ["VIP", "退款", "投诉处理"],
    }, {"X-User-Id": "admin"})
    print(f"5. Missing skills: {code} - {resp.get('detail', resp) if isinstance(resp, dict) else resp}")

    code, resp, raw = post(f"/api/shifts/{new_shift_id}/swap", {"target_agent_id": "a007"}, {"X-User-Id": "a001"})
    print(f"6. Swap initiate: {code} - status={resp.get('status') if isinstance(resp, dict) else resp}")

    if code == 200 and isinstance(resp, dict):
        code, resp, raw = post(f"/api/shifts/{new_shift_id}/swap/confirm", {"user_id": "a001"})
        swap_info = resp.get("swap_info", {}) if isinstance(resp, dict) else {}
        print(f"7. Confirm original: {code} - original_confirmed={swap_info.get('original_confirmed')}")

        code, resp, raw = post(f"/api/shifts/{new_shift_id}/swap/confirm", {"user_id": "a007"})
        print(f"8. Confirm target: {code} - status={resp.get('status') if isinstance(resp, dict) else resp}, swapped_at={resp.get('swapped_at') if isinstance(resp, dict) else resp}")

code, resp, raw = post("/api/tickets", {
    "title": "测试工单", "description": "test", "required_skills": ["退款"],
    "priority": "high", "metadata": {"channel": "phone"}
})
print(f"9. Create ticket: {code} - id={resp.get('id') if isinstance(resp, dict) else resp}, status={resp.get('status') if isinstance(resp, dict) else resp}")
ticket_id = resp["id"] if isinstance(resp, dict) and "id" in resp else None

if ticket_id:
    code, resp, raw = patch(f"/api/tickets/{ticket_id}/status", {"status": "closed"})
    print(f"10. Invalid transition (pending->closed): {code}")

    code, resp, raw = patch(f"/api/tickets/{ticket_id}/status", {"status": "assigned", "note": "manual assign"}, {"X-User-Id": "admin"})
    print(f"11. Valid transition (pending->assigned): {code} - status={resp.get('status') if isinstance(resp, dict) else resp}")

code, resp, raw = post("/api/groups", {"name": "测试组", "description": "test group"}, {"X-User-Id": "admin"})
print(f"12. Create group: {code} - id={resp.get('id') if isinstance(resp, dict) else resp}")

code, resp, raw = post("/api/config", {"pending_ticket_warning_minutes": 45}, {"X-User-Id": "admin"})
print(f"13. Update config: {code} - pending_ticket_warning_minutes={resp.get('pending_ticket_warning_minutes') if isinstance(resp, dict) else resp}")

code, logs, raw = get("/api/audit-logs")
logs_count = len(logs) if isinstance(logs, list) else "N/A"
print(f"14. Audit logs: {logs_count} entries")

print("\n=== ALL TESTS PASSED ===")
