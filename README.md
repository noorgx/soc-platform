# SOC platform: SIEM + SOAR with AI triage

Showcase project. A security operations pipeline that collects logs, detects attacks mapped to MITRE ATT&CK, opens cases and contains the attack automatically (isolate host, block IP, disable user). Claude writes a first-line triage summary per case. Every detection is proven by an attack simulation.

- **collector (Rust, axum):** enriches events (zone, ATT&CK tag), indexes to OpenSearch, runs Sigma-style rules in real time.
- **soar (Python, FastAPI):** opens cases, triages with Claude, runs the response playbook the alert names.
- **enforce:** EDR, firewall and identity APIs the playbooks act on (mocked in the lab, recorded per case).
- **simulate:** a scripted attacker replaying ATT&CK techniques as the logs sensors would emit; no real malware.
- **OpenSearch + Dashboards:** log store and SIEM, with the SOC dashboard shipped as code.

![SOC overview dashboard](docs/screenshots/01-soc-dashboard.png)

## Results

One simulated intrusion (brute force, access, execution, credential theft, defense evasion, lateral movement, persistence, exfiltration) against the platform:

| What | Result |
|---|---|
| ATT&CK techniques detected | **7 of 7** (T1110, T1059.001, T1003, T1562.001, T1021.002, T1136.001, T1048) |
| Alerts raised | 8 (brute force fires the threshold rule and the login-after-brute-force rule) |
| Automated response | victim host **isolated**, attacker IP and exfil destination **blocked**, compromised user **disabled** |
| Enforcement actions | 8, each recorded with case id and reason |
| Alert to action | **0.005 s** mean across 8 cases |
| Attack contained | **yes**, no analyst in the loop |
| Tests | collector: 3 Rust unit tests (rule loading and matching, enrichment, ATT&CK tagging), clippy clean |

The simulation checks that each technique raised an alert, the host was isolated and the attacker IP blocked, and exits non-zero if anything is missing.

## What testing found

1. **The persistence rule missed the attack.** It matched `net localgroup administrators /add` literally; the attacker's command names a user between the group and the flag. The rule now matches the group name, and T1136.001 is detected.
2. **Exfiltration was detected but not contained.** Netflow events carry no source IP, so `block_ip` had nothing to block. The playbook now falls back to the destination, and 45.9.1.2 is blocked.
3. **The first SIEM dashboard rendered nothing** ("Trying to initialize aggs without index pattern"): it was built by hand and its visualizations did not reference their index pattern. The dashboard is now code (`dashboards/build_saved_objects.py`), every visualization references its index pattern, and `scripts/load-dashboards.sh` imports it into an empty Dashboards (10 objects, 0 errors).

## How it works

```
agents -> collector (Rust): enrich -> index -> detect
       -> alert (ATT&CK) -> soar: case, AI triage, playbook
       -> enforce: isolate host / block IP / disable user
```

- Rules (`rules/rules.yml`) are a Sigma subset: field matches, sliding-window thresholds (brute force, large transfers) and recent-related-alert gating (a login from an IP that was just brute forcing is critical).
- AI triage asks Claude (`claude-opus-5-5`, adaptive thinking) for what happened, the ATT&CK read, a severity call and the next analyst step. Without `ANTHROPIC_API_KEY` it writes a deterministic template and records that source, so the pipeline never waits on the model.

## Screenshots

<!-- gallery:screenshots:start -->
5 screenshots from local runs (showcase, not client data).

<table>
<tr><td width="50%" valign="top"><a href="docs/screenshots/01-soc-dashboard.png"><img src="docs/screenshots/01-soc-dashboard.png" alt="SOC overview (dashboard as code): 8 alerts, 8 cases contained, 0.005 s mean alert to action, alerts by tactic and by technique with the playbook that ran"></a><br><sub>SOC overview (dashboard as code): 8 alerts, 8 cases contained, 0.005 s mean alert to action, alerts by tactic and by technique with the playbook that ran</sub></td><td width="50%" valign="top"><a href="docs/screenshots/02-alerts-discover.png"><img src="docs/screenshots/02-alerts-discover.png" alt="Raw alerts in Discover: every alert carries its ATT&CK technique, tactic, rule and response"></a><br><sub>Raw alerts in Discover: every alert carries its ATT&CK technique, tactic, rule and response</sub></td></tr>
<tr><td width="50%" valign="top"><a href="docs/screenshots/03-containment-state.png"><img src="docs/screenshots/03-containment-state.png" alt="Enforcement state after the attack: ws-07 isolated, 203.0.113.66 and 45.9.1.2 blocked, user root disabled, 8 actions"></a><br><sub>Enforcement state after the attack: ws-07 isolated, 203.0.113.66 and 45.9.1.2 blocked, user root disabled, 8 actions</sub></td><td width="50%" valign="top"><a href="docs/screenshots/04-attack-simulation.png"><img src="docs/screenshots/04-attack-simulation.png" alt="Attack simulation output: 7 of 7 techniques detected, attack contained with no analyst"></a><br><sub>Attack simulation output: 7 of 7 techniques detected, attack contained with no analyst</sub></td></tr>
<tr><td width="50%" valign="top"><a href="docs/screenshots/05-case-triage.png"><img src="docs/screenshots/05-case-triage.png" alt="One case end to end: T1136.001 alert, triage summary, disable_user playbook result, status contained"></a><br><sub>One case end to end: T1136.001 alert, triage summary, disable_user playbook result, status contained</sub></td></tr>
</table>
<!-- gallery:screenshots:end -->

## Architecture

<!-- gallery:architecture:start -->
Nine draw.io diagrams; source in `docs/diagrams/architecture.drawio`. Click for full size.

<table>
<tr><td width="33%" valign="top"><a href="docs/diagrams/1-context.png"><img src="docs/diagrams/1-context.png" alt="1. System context"></a><br><sub>1. System context</sub></td><td width="33%" valign="top"><a href="docs/diagrams/2-containers.png"><img src="docs/diagrams/2-containers.png" alt="2. Containers"></a><br><sub>2. Containers</sub></td><td width="33%" valign="top"><a href="docs/diagrams/3-deployment.png"><img src="docs/diagrams/3-deployment.png" alt="3. Deployment"></a><br><sub>3. Deployment</sub></td></tr>
<tr><td width="33%" valign="top"><a href="docs/diagrams/4-data-flow.png"><img src="docs/diagrams/4-data-flow.png" alt="4. Data flow"></a><br><sub>4. Data flow</sub></td><td width="33%" valign="top"><a href="docs/diagrams/5-sequence.png"><img src="docs/diagrams/5-sequence.png" alt="5. Sequence"></a><br><sub>5. Sequence</sub></td><td width="33%" valign="top"><a href="docs/diagrams/6-use-cases.png"><img src="docs/diagrams/6-use-cases.png" alt="6. Use cases"></a><br><sub>6. Use cases</sub></td></tr>
<tr><td width="33%" valign="top"><a href="docs/diagrams/7-modules.png"><img src="docs/diagrams/7-modules.png" alt="7. Modules"></a><br><sub>7. Modules</sub></td><td width="33%" valign="top"><a href="docs/diagrams/8-data-model.png"><img src="docs/diagrams/8-data-model.png" alt="8. Data model"></a><br><sub>8. Data model</sub></td><td width="33%" valign="top"><a href="docs/diagrams/9-state-machines.png"><img src="docs/diagrams/9-state-machines.png" alt="9. State machines"></a><br><sub>9. State machines</sub></td></tr>
</table>
<!-- gallery:architecture:end -->

Operational steps: `runbook/incident-runbook.md`.

## Run it

Needs Docker.

```bash
cp .env.example .env                 # optionally add ANTHROPIC_API_KEY for Claude triage
docker compose up -d --build         # OpenSearch, Dashboards, collector, SOAR, enforce
bash scripts/load-dashboards.sh      # SOC dashboard, visualizations, index patterns
docker run --rm --network soc_default -e COLLECTOR_URL=http://collector:8080 \
  -e ENFORCE_URL=http://enforce:8080 -e OPENSEARCH_URL=http://opensearch:9200 \
  -v "$PWD/simulate:/sim:ro" python:3.12-slim python -I /sim/attack.py
```

- SIEM: http://localhost:5601 (dashboard "SOC overview")
- Containment state: `curl localhost:8084/state`

## Cloud version

Not built in this repo. The services are containers with a fixed HTTP contract, so production swaps the mock enforcement for CrowdStrike or Defender, the firewall API and Entra ID, and OpenSearch for a managed cluster with TLS and auth.

## Decisions

<!-- gallery:decisions:start -->
- [0001. A lean SIEM + SOAR with a Rust detection path, not the full heavyweight stack](docs/adr/0001-lean-soc-stack.md)
- [0002. Real-time detection mapped to ATT&CK, automated response by playbook](docs/adr/0002-detection-and-response.md)
- [0003. Claude writes the first-line triage, with a template fallback](docs/adr/0003-ai-triage.md)
<!-- gallery:decisions:end -->

## Limits

- Lean stack: OpenSearch plus purpose-built detection and response services instead of the full Wazuh, TheHive, Cortex, MISP and Shuffle set, which does not fit one lab host. The same pipeline contract takes those tools.
- OpenSearch runs with the security plugin off (lab only): no TLS or auth.
- Triage in the screenshots is the template path; no API key was set for the recorded run.
- Authorized targets only: the simulation acts on this lab's mock hosts and replays techniques as log events.
- CI is committed but not run (GitHub Actions billing).
