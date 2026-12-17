# 0003. Claude writes the first-line triage, with a template fallback

Date: 2026-12-17. Status: accepted.

## Decision
When an alert becomes a case, the SOAR asks Claude (the Anthropic Messages API, `claude-opus-5-5`, adaptive
thinking) for a short tier-1 triage summary: what happened, the ATT&CK read, a severity call, and the next
analyst action beyond the automated response. The summary is stored on the case and shown in the dashboard.

## Why a fallback
The platform must run without external credentials. With no `ANTHROPIC_API_KEY`, or if the API call fails,
the SOAR writes a deterministic template summary from the alert fields and records that the source was the
template, not the model. So the pipeline is never blocked on the LLM, and the case always has a summary.

## Boundaries
The model sees only the alert fields (host, user, source IP, command line, ATT&CK mapping). It never takes
an action: the response playbook is deterministic and runs whether or not the triage succeeds.
