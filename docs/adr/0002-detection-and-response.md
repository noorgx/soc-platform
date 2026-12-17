# 0002. Real-time detection mapped to ATT&CK, automated response by playbook

Date: 2026-12-17. Status: accepted.

## Detection
Each event is evaluated against the rules as it arrives (not on a schedule), so an alert fires within the
request. Rules support:
- **field match** (equality and command-line substrings),
- **sliding-window thresholds** (brute force: 8 failures from one IP in 60 s; exfiltration: a large
  outbound transfer),
- **recent-related-alert gating** (a successful login from an IP that was just brute forcing is critical,
  a normal login is not).
Every alert carries its MITRE ATT&CK technique and tactic, so the dashboard aggregates by technique and an
analyst sees the kill chain.

## Response
The alert names its response (`block_ip`, `isolate_host`, `disable_user`). The SOAR runs that playbook by
calling the enforcement service and records exactly what was done in the case. Containment is automatic:
a detected attack is blocked without waiting for an analyst, and the case shows the response and how long
it took.

## Proven, not asserted
`simulate/attack.py` replays the attack (brute force, encoded PowerShell, credential dumping, defense
evasion, lateral movement, new admin account, exfiltration) and then checks that each technique raised an
alert and that the victim host was isolated and the attacker IP blocked. It is a scripted stand-in for
Atomic Red Team: the same techniques as the logs an endpoint would emit, with no real malware.
