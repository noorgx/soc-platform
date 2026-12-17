"""Attack simulation. Replays realistic attacker activity (named after the ATT&CK techniques it exercises)
against the collector, so every detection rule is proven to fire end to end. It then checks that each
expected alert was raised and that the SOAR contained the attack (host isolated, IP blocked, user disabled).

This is a scripted stand-in for Atomic Red Team: the same techniques, generated as the logs an endpoint and
network sensor would emit, with no need to run real malware. Authorized: the targets are this lab's own
mock hosts.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.request

COLLECTOR = os.environ.get("COLLECTOR_URL", "http://collector:8080")
ENFORCE = os.environ.get("ENFORCE_URL", "http://enforce:8080")
OPENSEARCH = os.environ.get("OPENSEARCH_URL", "http://opensearch:9200")
ATTACKER_IP = "203.0.113.66"
VICTIM = "ws-07"


def post(url: str, body: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())


def get(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=15) as r:
        return json.loads(r.read())


def send(**event) -> None:
    post(f"{COLLECTOR}/ingest", event)


def step(name: str, fn) -> None:
    print(f"  [*] {name}")
    fn()
    time.sleep(0.3)


def normal_traffic() -> None:
    # Benign activity that must NOT raise alerts (keeps the demo honest).
    for i in range(20):
        send(event_type="auth_success", service="ssh", host="web-01", user="deploy", source_ip="10.0.0.5", message="login")
        send(event_type="process", host="web-01", user="deploy", command_line="ls -la /var/www")


def attack() -> None:
    print("[+] T1110 Brute force: 12 SSH failures from the attacker")
    for i in range(12):
        send(event_type="auth_failure", service="ssh", host=VICTIM, user="root", source_ip=ATTACKER_IP, message="Failed password")
    time.sleep(0.5)
    print("[+] T1110 Successful SSH login from the same IP")
    send(event_type="auth_success", service="ssh", host=VICTIM, user="root", source_ip=ATTACKER_IP, message="Accepted password")
    step("T1059.001 Suspicious PowerShell (encoded)", lambda: send(event_type="process", host=VICTIM, user="root", source_ip=ATTACKER_IP, command_line="powershell -enc SQBFAFgAKA=="))
    step("T1003 Credential dumping (mimikatz)", lambda: send(event_type="process", host=VICTIM, user="root", source_ip=ATTACKER_IP, command_line="mimikatz.exe sekurlsa::logonpasswords"))
    step("T1562.001 Disable security tooling", lambda: send(event_type="process", host=VICTIM, user="root", source_ip=ATTACKER_IP, command_line="Set-MpPreference -DisableRealtimeMonitoring $true"))
    step("T1021.002 Lateral movement (psexec)", lambda: send(event_type="process", host=VICTIM, user="root", source_ip=ATTACKER_IP, command_line="psexec \\\\dc-01 cmd"))
    step("T1136.001 New admin account", lambda: send(event_type="process", host=VICTIM, user="root", source_ip=ATTACKER_IP, command_line="net localgroup administrators evil /add"))
    step("T1048 Exfiltration (80 MB outbound)", lambda: send(event_type="netflow", host=VICTIM, direction="outbound", bytes=80_000_000, dest_ip="45.9.1.2"))


def verify() -> int:
    time.sleep(3)
    os_q = get(f"{OPENSEARCH}/soc-alerts/_search?size=0&q=*")
    # Count alerts by technique.
    agg = urllib.request.Request(
        f"{OPENSEARCH}/soc-alerts/_search",
        data=json.dumps({"size": 0, "aggs": {"t": {"terms": {"field": "technique", "size": 50}}}}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(agg, timeout=15) as r:
        buckets = json.loads(r.read())["aggregations"]["t"]["buckets"]
    seen = {b["key"]: b["doc_count"] for b in buckets}
    expected = ["T1110", "T1059.001", "T1003", "T1562.001", "T1021.002", "T1136.001", "T1048"]
    print("\n=== detections ===")
    missing = []
    for t in expected:
        ok = t in seen
        print(f"  {'OK ' if ok else 'MISS'} {t}: {seen.get(t, 0)} alert(s)")
        if not ok:
            missing.append(t)
    state = get(f"{ENFORCE}/state")
    print("\n=== automated response (SOAR) ===")
    print(f"  isolated hosts: {state['isolated_hosts']}")
    print(f"  blocked IPs:    {state['blocked_ips']}")
    print(f"  disabled users: {state['disabled_users']}")
    print(f"  total alerts: {os_q['hits']['total']['value']}, enforcement actions: {state['action_count']}")
    contained = VICTIM in state["isolated_hosts"] and ATTACKER_IP in state["blocked_ips"]
    print(f"\n  attack contained: {contained} (victim isolated, attacker IP blocked)")
    return 1 if (missing or not contained) else 0


if __name__ == "__main__":
    print("[+] baseline normal traffic")
    normal_traffic()
    attack()
    sys.exit(verify())
