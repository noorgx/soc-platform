"""Mock enforcement points the SOAR acts on: an EDR (isolate a host), a firewall (block an IP), and an
identity provider (disable a user). Each records the action and the current state, so a demo can show that
a detected attack was actually contained. In production these would be real APIs (CrowdStrike/Defender,
the firewall, Entra ID); the SOAR playbook contract is the same."""

from __future__ import annotations

import datetime as dt

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()
state: dict[str, dict] = {"isolated_hosts": {}, "blocked_ips": {}, "disabled_users": {}}
actions: list[dict] = []


class EdrReq(BaseModel):
    host: str
    reason: str | None = None
    case: str | None = None


class FwReq(BaseModel):
    ip: str
    reason: str | None = None
    case: str | None = None


class IdpReq(BaseModel):
    user: str
    reason: str | None = None
    case: str | None = None


def record(kind: str, target: str, bucket: str, body: BaseModel) -> dict:
    now = dt.datetime.now(dt.UTC).isoformat()
    entry = {"at": now, "reason": body.reason, "case": body.case}
    state[bucket][target] = entry
    actions.append({"kind": kind, "target": target, **entry})
    return {"status": "ok", kind: target, "at": now}


@app.post("/edr/isolate")
def isolate(req: EdrReq) -> dict:
    return record("isolate_host", req.host, "isolated_hosts", req)


@app.post("/firewall/block")
def block(req: FwReq) -> dict:
    return record("block_ip", req.ip, "blocked_ips", req)


@app.post("/idp/disable")
def disable(req: IdpReq) -> dict:
    return record("disable_user", req.user, "disabled_users", req)


@app.get("/state")
def get_state() -> dict:
    return {
        "isolated_hosts": list(state["isolated_hosts"]),
        "blocked_ips": list(state["blocked_ips"]),
        "disabled_users": list(state["disabled_users"]),
        "action_count": len(actions),
    }


@app.get("/actions")
def get_actions() -> list[dict]:
    return actions


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
