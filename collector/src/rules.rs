//! Detection rules and their evaluation. A rule matches an enriched event by field equality and/or
//! substring checks, optionally gated by a sliding-window threshold (brute force, large transfers) or by a
//! recent related alert (login after brute force). Pure and unit-tested so detection logic is pinned.
use std::collections::HashMap;

use serde::Deserialize;
use serde_json::Value;

#[derive(Deserialize, Clone, Debug)]
pub struct Rule {
    pub id: String,
    pub title: String,
    pub technique: String,
    pub tactic: String,
    pub level: String,
    #[serde(default)]
    pub match_: Option<HashMap<String, Value>>,
    #[serde(default)]
    pub match_any: Option<MatchAny>,
    #[serde(default)]
    pub threshold: Option<Threshold>,
    #[serde(default)]
    pub flag_if_recent_alert: Option<RecentAlert>,
    #[serde(default)]
    pub response: Option<String>,
}

#[derive(Deserialize, Clone, Debug)]
pub struct MatchAny {
    #[serde(default)]
    pub command_line_contains: Vec<String>,
}

#[derive(Deserialize, Clone, Debug)]
pub struct Threshold {
    pub key: String,
    pub count: u32,
    pub window_secs: i64,
    #[serde(default)]
    pub min_bytes: Option<u64>,
}

#[derive(Deserialize, Clone, Debug)]
pub struct RecentAlert {
    pub alert: String,
    pub key: String,
    pub window_secs: i64,
}

/// serde can't use `match` as a field name; accept the YAML key `match`.
pub fn load(yaml: &str) -> anyhow::Result<Vec<Rule>> {
    let raw: Vec<Value> = serde_yaml::from_str(yaml)?;
    let mut out = Vec::new();
    for mut v in raw {
        if let Some(m) = v.as_object_mut().and_then(|o| o.remove("match")) {
            v.as_object_mut().unwrap().insert("match_".into(), m);
        }
        out.push(serde_json::from_value(v)?);
    }
    Ok(out)
}

/// Does the event satisfy the rule's field conditions (before threshold/recent-alert gating)?
pub fn fields_match(rule: &Rule, event: &Value) -> bool {
    if let Some(m) = &rule.match_ {
        for (k, want) in m {
            if event.get(k) != Some(want) {
                return false;
            }
        }
    }
    if let Some(any) = &rule.match_any {
        let cmd = event
            .get("command_line")
            .and_then(Value::as_str)
            .unwrap_or("")
            .to_lowercase();
        if any.command_line_contains.is_empty() {
            return true;
        }
        return any
            .command_line_contains
            .iter()
            .any(|needle| cmd.contains(&needle.to_lowercase()));
    }
    true
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    const YAML: &str = r#"
- { id: ssh-bruteforce, title: SSH brute force, technique: T1110, tactic: Credential Access, level: high,
    match: { event_type: auth_failure, service: ssh }, threshold: { key: source_ip, count: 8, window_secs: 60 }, response: block_ip }
- { id: credential-dumping, title: Cred dump, technique: T1003, tactic: Credential Access, level: critical,
    match_any: { command_line_contains: ["sekurlsa", "mimikatz"] }, response: isolate_host }
"#;

    #[test]
    fn loads_and_matches() {
        let rules = load(YAML).unwrap();
        assert_eq!(rules.len(), 2);
        let bf = &rules[0];
        assert_eq!(bf.technique, "T1110");
        assert_eq!(bf.threshold.as_ref().unwrap().count, 8);
        assert!(fields_match(
            bf,
            &json!({"event_type": "auth_failure", "service": "ssh", "source_ip": "1.2.3.4"})
        ));
        assert!(!fields_match(
            bf,
            &json!({"event_type": "auth_success", "service": "ssh"})
        ));
        let cd = &rules[1];
        assert!(fields_match(
            cd,
            &json!({"command_line": "invoke-mimikatz sekurlsa::logonpasswords"})
        ));
        assert!(!fields_match(cd, &json!({"command_line": "whoami"})));
    }
}
