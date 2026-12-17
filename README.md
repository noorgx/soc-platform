# SOC platform: SIEM + SOAR with AI triage

Showcase project. A security operations pipeline that collects logs, detects attacks mapped to MITRE
ATT&CK, opens cases, and contains the attack automatically (isolate host, block IP, disable user). Claude
writes a first-line triage summary for each alert. Every detection is proven by an attack simulation.

![Detected attack in the SIEM](docs/screenshots/01-soc-alerts.png)

## Results

A single simulated intrusion (brute force -> access -> execution -> credential theft -> defense evasion ->
lateral movement -> persistence -> exfiltration) run against the platform:

| What | Result |
|---|---|
| ATT&CK techniques detected | **7/7** (T1110, T1059.001, T1003, T1562.001, T1021.002, T1136.001, T1048) |
| Alerts raised | 8 (brute force fires both the threshold and the login-after-brute-force rule) |
| Automated response | victim host **isolated**, attacker IP and exfil destination **blocked**, compromised user **disabled** |
| Enforcement actions | 8, all recorded with the case id and reason |
| Attack contained | **yes**, with no analyst in the loop |
| Tests | collector: 3 Rust unit tests (rule loading/matching, enrichment, ATT&CK tagging), clippy clean |

The attack simulation checks each technique raised an alert and that the host was isolated and the attacker
IP blocked, then exits non-zero if anything is missing. So "detected and contained" is proven, not claimed.

## Pipeline

```
agents (servers, laptops, sensors)
  -> collector (Rust): enrich (zone, ATT&CK tag) -> index to OpenSearch -> real-time detection
  -> alert (mapped to MITRE ATT&CK) -> SOAR: open case, AI triage, run response playbook
  -> enforce (EDR / firewall / IdP): isolate host, block IP, disable user
```

- **collector (Rust, axum):** the log shipper, enricher and detection engine. Rules are a Sigma-style
  subset in YAML with field matches, sliding-window thresholds (brute force, large transfers) and
  recent-related-alert gating (a login from an IP that was just brute forcing is critical). Rule
  evaluation is unit-tested.
- **soar (Python, FastAPI):** cases, Claude triage, and response playbooks. The alert names its response;
  the SOAR runs it and records what was done.
- **enforce (Python):** mock EDR / firewall / identity APIs the playbooks act on; they record the actions
  so the demo shows real containment. In production these are CrowdStrike/Defender, the firewall, Entra ID.
- **simulate:** the attacker, a scripted stand-in for Atomic Red Team: the same techniques as the logs an
  endpoint and network sensor emit, with no real malware.
- **OpenSearch + Dashboards:** the log store and SIEM UI.

## AI triage

When an alert becomes a case, the SOAR asks Claude (`claude-opus-5-5`, adaptive thinking) for a short
tier-1 summary: what happened, the ATT&CK read, a severity call, the next analyst action. With no
`ANTHROPIC_API_KEY` it writes a deterministic template instead and records that the source was the
template, so the platform runs without external credentials and the model never blocks the pipeline.

## Architecture

![Containers](docs/diagrams/2-containers.png)

| | |
|---|---|
| ![Context](docs/diagrams/1-context.png) | ![Deployment](docs/diagrams/3-deployment.png) |
| ![Data flow](docs/diagrams/4-data-flow.png) | ![Sequence](docs/diagrams/5-sequence.png) |
| ![Use cases](docs/diagrams/6-use-cases.png) | ![Modules](docs/diagrams/7-modules.png) |
| ![Data model](docs/diagrams/8-data-model.png) | ![State machines](docs/diagrams/9-state-machines.png) |

Decisions in `docs/adr/`: the lean stack, detection and response, AI triage. Operational steps in
`runbook/incident-runbook.md`.

## Run it

Needs Docker.

```bash
cp .env.example .env                 # optionally add ANTHROPIC_API_KEY for Claude triage
docker compose up -d --build         # OpenSearch, Dashboards, collector, SOAR, enforce
docker run --rm --network soc_default -e COLLECTOR_URL=http://collector:8080 \
  -e ENFORCE_URL=http://enforce:8080 -e OPENSEARCH_URL=http://opensearch:9200 \
  -v "$PWD/simulate:/sim:ro" python:3.12-slim python -I /sim/attack.py   # run the attack, see it contained
```

- SIEM: http://localhost:5601 (index patterns `soc-alerts`, `soc-cases`, `soc-events`)
- Containment state: `curl localhost:8084/state`
- Detection rules: `rules/rules.yml` (Sigma-style, mapped to ATT&CK)

## Scope and safety

Authorized targets only: the attack simulation acts on this lab's own mock hosts and replays techniques as
log events, not real malware. Point it at nothing you do not own.

## Limits

- A lean stack: OpenSearch plus purpose-built detection and response services, instead of the full
  Wazuh / TheHive / Cortex / MISP / Shuffle set, which does not fit one lab host. The same pipeline
  contract takes those tools in production.
- OpenSearch runs with the security plugin off (lab only): no TLS or auth.
- Rules are a Sigma subset; the format is close enough that real Sigma rules can be converted in.
- CI is committed but has not run (GitHub Actions billing).
