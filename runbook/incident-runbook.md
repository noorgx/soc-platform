# Incident runbook: automated detection and containment

This runbook describes what the platform does automatically and what the analyst does next. The detections
and responses below are all exercised by `simulate/attack.py`.

## When an alert fires
1. The collector raises an alert mapped to a MITRE ATT&CK technique and indexes it to `soc-alerts`.
2. The SOAR opens a case, writes a triage summary (Claude, or a template), and runs the response playbook.
3. The enforcement services record the action; the case shows what was contained and how long it took.

## Playbooks by response
| Response | Action taken automatically | Analyst follow-up |
|---|---|---|
| `block_ip` | Firewall blocks the source (or exfil destination) IP | Confirm the IP is not a known good partner; check other hosts it reached |
| `isolate_host` | EDR isolates the host from the network | Preserve volatile data; plan reimage; scope lateral movement |
| `disable_user` | Identity provider disables the account | Reset credentials; review the account's recent activity and sessions |

## Detections and their techniques
- **SSH brute force (T1110):** 8+ failures from one IP in 60 s -> block the IP.
- **Login after brute force (T1110):** a success from an IP that was just brute forcing -> isolate the host.
- **Credential dumping (T1003):** mimikatz / LSASS access -> isolate the host.
- **Suspicious PowerShell (T1059.001):** encoded or downloading commands -> isolate the host.
- **Defense evasion (T1562.001):** security tooling disabled -> isolate the host.
- **Lateral movement (T1021.002):** psexec / remote exec -> isolate the host.
- **New admin account (T1136.001):** local admin added -> disable the user.
- **Exfiltration (T1048):** large outbound transfer -> block the destination IP.

## After containment
1. Confirm the automated action in the case and in `GET /state` on the enforcement service.
2. Decide on eradication (reimage, credential reset) based on the techniques seen.
3. Close the case in `soc-cases` with the outcome.
