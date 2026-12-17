"""SOAR: receives alerts from the collector, opens a case, writes an AI triage summary, and runs the
response playbook (isolate host, block IP, disable user) by calling the enforcement services. Cases are
stored in OpenSearch so the dashboard shows them. Automated response is the point: a detected attack is
contained without a human in the loop, and the case records exactly what was done."""

from __future__ import annotations

import datetime as dt
import os
import time

import httpx
from fastapi import FastAPI, Request

OPENSEARCH = os.environ.get("OPENSEARCH_URL", "http://opensearch:9200")
ENFORCE = os.environ.get("ENFORCE_URL", "http://enforce:8080")
# Which enforcement call each response maps to, and the field it acts on.
PLAYBOOKS = {
    "block_ip": ("/firewall/block", "source_ip", "ip"),
    "isolate_host": ("/edr/isolate", "host", "host"),
    "disable_user": ("/idp/disable", "user", "user"),
}

app = FastAPI()
client = httpx.Client(timeout=30, verify=False)


def os_index(index: str, doc: dict, doc_id: str | None = None) -> None:
    url = f"{OPENSEARCH}/{index}/_doc" + (f"/{doc_id}" if doc_id else "") + "?refresh=true"
    client.post(url, json=doc)


def triage(alert: dict) -> dict:
    """First-line triage summary. Uses Claude when ANTHROPIC_API_KEY is set, else a deterministic template
    so the platform runs without external credentials."""
    ctx = (
        f"Alert: {alert.get('title')} (rule {alert.get('rule_id')})\n"
        f"MITRE ATT&CK: {alert.get('tactic')} / {alert.get('technique')}\n"
        f"Severity: {alert.get('level')}\n"
        f"Host: {alert.get('host')}  User: {alert.get('user')}  Source IP: {alert.get('source_ip')}\n"
        f"Command line: {alert.get('command_line')}\n"
        f"Planned automated response: {alert.get('response')}"
    )
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            import anthropic

            msg = anthropic.Anthropic().messages.create(
                model="claude-opus-5-5",
                max_tokens=400,
                thinking={"type": "adaptive"},
                system=(
                    "You are a SOC tier-1 analyst. In 4-6 sentences, summarize the alert, state what the "
                    "attacker is likely doing in ATT&CK terms, give a severity call, and recommend the next "
                    "analyst action beyond the automated response. Be concrete and terse."
                ),
                messages=[{"role": "user", "content": ctx}],
            )
            text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
            return {"summary": text.strip(), "source": "claude-opus-5-5"}
        except Exception as e:  # noqa: BLE001
            return {"summary": _template(alert), "source": f"template (claude error: {e})"}
    return {"summary": _template(alert), "source": "template (no ANTHROPIC_API_KEY)"}


def _template(alert: dict) -> str:
    return (
        f"{alert.get('level', 'unknown').upper()} {alert.get('title')} on host {alert.get('host')}. "
        f"Maps to MITRE ATT&CK {alert.get('technique')} ({alert.get('tactic')}). "
        f"Source IP {alert.get('source_ip')}, user {alert.get('user')}. "
        f"Automated response: {alert.get('response')}. "
        "Analyst: confirm the activity is not expected admin work, then scope other hosts touched by the same source."
    )


def run_playbook(alert: dict) -> dict:
    response = alert.get("response")
    if response not in PLAYBOOKS:
        return {"action": "none", "ok": True}
    path, field, param = PLAYBOOKS[response]
    target = alert.get(field)
    # Exfiltration alerts have no source_ip (they are netflow); block the destination instead.
    if not target and response == "block_ip":
        target = (alert.get("event") or {}).get("dest_ip")
    if not target:
        return {"action": response, "ok": False, "error": f"no {field} on alert"}
    try:
        r = client.post(f"{ENFORCE}{path}", json={param: target, "reason": alert.get("title"), "case": alert.get("alert_id")})
        return {"action": response, "target": target, "ok": r.status_code < 300, "result": r.json()}
    except Exception as e:  # noqa: BLE001
        return {"action": response, "target": target, "ok": False, "error": str(e)}


@app.post("/alert")
async def receive_alert(req: Request) -> dict:
    alert = await req.json()
    t0 = time.perf_counter()
    tri = triage(alert)
    action = run_playbook(alert)
    case = {
        "case_id": alert.get("alert_id"),
        "@timestamp": dt.datetime.now(dt.UTC).isoformat(),
        "title": alert.get("title"),
        "technique": alert.get("technique"),
        "tactic": alert.get("tactic"),
        "level": alert.get("level"),
        "host": alert.get("host"),
        "source_ip": alert.get("source_ip"),
        "user": alert.get("user"),
        "triage": tri["summary"],
        "triage_source": tri["source"],
        "response": action,
        "contained": action.get("ok", False),
        "response_seconds": round(time.perf_counter() - t0, 2),
        "status": "contained" if action.get("ok") else "open",
    }
    os_index("soc-cases", case, doc_id=case["case_id"])
    return {"case": case["case_id"], "contained": case["contained"], "action": action.get("action")}


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}
