# 0001. A lean SIEM + SOAR with a Rust detection path, not the full heavyweight stack

Date: 2026-12-17. Status: accepted.

## Context
The reference tools for a SOC are Wazuh, OpenSearch, Suricata/Zeek, TheHive + Cortex, Shuffle and MISP.
Run together they need far more memory than one lab host has, and most of that is operational plumbing,
not the thing a SOC is judged on: does it detect an attack and contain it.

## Decision
Keep OpenSearch (the log store and dashboard, the industry default) and build the detection and response
path as small, fast services:
- **collector (Rust):** the log shipper, enricher and real-time detection engine in front of OpenSearch.
- **soar (Python):** case management, AI triage and response playbooks.
- **enforce (Python):** mock EDR / firewall / identity APIs the playbooks act on.
- **simulate:** the attacker, exercising every rule so each detection is proven.

## Why
The value is the pipeline (log -> enrich -> detect -> alert -> case -> contain), and it is fully shown
with these pieces. The detection logic lives in one Rust service, so it is fast and the rule evaluation is
unit-tested. In production the same contract swaps in Wazuh agents, real Sigma rules, TheHive and Shuffle.

## Consequences
- OpenSearch runs with the security plugin off (lab only): no TLS or auth, which keeps the collector and
  dashboard simple. A real deployment keeps the plugin on.
- Detection rules are a Sigma-style subset in YAML, mapped to MITRE ATT&CK; the format is close enough to
  Sigma that real rules can be converted in.
