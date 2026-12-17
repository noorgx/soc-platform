//! Enrichment: normalize an incoming log event and add context before it is indexed. Adds a received
//! timestamp, classifies source IPs as internal or external (RFC 1918), and tags a best-guess MITRE
//! technique from the command line, so analysts see ATT&CK context on raw events, not only on alerts.
use std::net::Ipv4Addr;

use serde_json::{Value, json};

/// True for RFC 1918 / loopback addresses (the "inside" of the monitored network).
pub fn is_internal(ip: &str) -> bool {
    match ip.parse::<Ipv4Addr>() {
        Ok(a) => a.is_private() || a.is_loopback(),
        Err(_) => false,
    }
}

/// A coarse ATT&CK technique guess from a command line, for enrichment (detection rules are separate).
pub fn tag_technique(command_line: &str) -> Option<&'static str> {
    let c = command_line.to_lowercase();
    let pairs = [
        ("mimikatz", "T1003"),
        ("sekurlsa", "T1003"),
        ("-enc ", "T1059.001"),
        ("downloadstring", "T1059.001"),
        ("psexec", "T1021.002"),
        ("net user", "T1136.001"),
        ("disablerealtimemonitoring", "T1562.001"),
        ("whoami", "T1033"),
        ("net group", "T1069"),
    ];
    pairs
        .iter()
        .find(|(needle, _)| c.contains(needle))
        .map(|(_, t)| *t)
}

/// Normalize and enrich an event in place. Fills `@timestamp`, `source_zone`, and `enrich.technique`.
pub fn enrich(mut event: Value, now: &str) -> Value {
    let obj = event.as_object_mut().expect("event is an object");
    obj.entry("@timestamp").or_insert_with(|| json!(now));
    if let Some(ip) = obj.get("source_ip").and_then(Value::as_str) {
        let zone = if is_internal(ip) {
            "internal"
        } else {
            "external"
        };
        obj.insert("source_zone".into(), json!(zone));
    }
    if let Some(cmd) = obj.get("command_line").and_then(Value::as_str)
        && let Some(t) = tag_technique(cmd)
    {
        obj.insert("enrich".into(), json!({ "technique": t }));
    }
    event
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn internal_vs_external() {
        assert!(is_internal("10.0.0.5") && is_internal("192.168.1.1") && is_internal("127.0.0.1"));
        assert!(!is_internal("8.8.8.8") && !is_internal("45.9.1.2"));
    }

    #[test]
    fn technique_tagging_and_enrich() {
        assert_eq!(tag_technique("Invoke-Mimikatz"), Some("T1003"));
        assert_eq!(tag_technique("powershell -enc ZQBj"), Some("T1059.001"));
        assert_eq!(tag_technique("ls -la"), None);
        let e = enrich(
            serde_json::json!({"source_ip": "203.0.113.9", "command_line": "psexec \\\\host"}),
            "2026-12-17T00:00:00Z",
        );
        assert_eq!(e["source_zone"], "external");
        assert_eq!(e["enrich"]["technique"], "T1021.002");
        assert_eq!(e["@timestamp"], "2026-12-17T00:00:00Z");
    }
}
