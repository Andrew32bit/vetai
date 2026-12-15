"""Read-only local VetAI briefing. Print aggregates only, never raw API responses."""
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://kombatdrew-vetai-backend.hf.space"
SITE = "https://andrew32bit.github.io/vetai/"


def scheduled_delivery():
    result = subprocess.run(
        ["gh", "run", "list", "-R", "Andrew32bit/vetai", "--workflow", "signup-alerts.yml",
         "--event", "schedule", "--limit", "3", "--json", "createdAt,status,conclusion"],
        text=True, capture_output=True, timeout=30, check=True,
    )
    return json.loads(result.stdout)


def probe(name):
    if name == "schedule":
        return scheduled_delivery()
    if name == "site":
        page = httpx.get(SITE, timeout=20)
        page.raise_for_status()
        return "t.me/vetai_app_bot" in page.text
    if name == "server":
        health = httpx.get(BASE + "/health", timeout=25)
        health.raise_for_status()
        return health.json().get("status") == "ok"

    paths = {"counts": "/api/v1/analytics/daily", "queue": "/admin/signup-alerts",
             "chat": "/api/v1/chat/debug"}
    key = dotenv_values(ROOT / "backend/.env").get("ADMIN_KEY")
    if not key:
        raise RuntimeError("Missing local key")
    response = httpx.get(BASE + paths[name], headers={"admin-key": key}, timeout=45)
    response.raise_for_status()
    data = response.json()
    if name == "chat":
        return {"groq_ok": data.get("groq_call") == "ok"}
    return data


def check(name):
    try:
        return probe(name)
    except httpx.HTTPStatusError as exc:
        return {"error": exc.response.status_code}
    except Exception as exc:
        return {"error": type(exc).__name__}


if __name__ == "__main__":
    probes = ["counts", "queue", "site", "server", "chat", "schedule"]
    with ThreadPoolExecutor(max_workers=6) as pool:
        report = dict(zip(probes, pool.map(check, probes)))
    print(json.dumps(report, ensure_ascii=False))
