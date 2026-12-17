//! Collector: the log shipper, enricher and real-time detection engine in front of OpenSearch.
//!
//! Agents (servers, laptops, network sensors) POST events to /ingest. Each event is normalized and
//! enriched (timestamp, internal/external zone, ATT&CK technique tag), indexed into OpenSearch, and
//! evaluated against the detection rules. A match raises an alert mapped to MITRE ATT&CK, indexes it, and
//! notifies the SOAR so it can open a case and run a response playbook.
mod enrich;
mod rules;

use std::collections::VecDeque;
use std::sync::Arc;

use anyhow::{Context, Result};
use axum::extract::State;
use axum::http::StatusCode;
use axum::response::IntoResponse;
use axum::routing::{get, post};
use axum::{Json, Router};
use chrono::Utc;
use rules::Rule;
use serde_json::{Value, json};
use tokio::sync::Mutex;
use uuid::Uuid;

struct App {
    rules: Vec<Rule>,
    opensearch: String,
    soar: Option<String>,
    http: reqwest::Client,
    /// Sliding-window event times per (rule, key) for threshold rules.
    windows: Mutex<std::collections::HashMap<String, VecDeque<(i64, u64)>>>,
    /// Recent alert times per (rule, key) for the "recent related alert" gate.
    recent_alerts: Mutex<std::collections::HashMap<String, VecDeque<i64>>>,
    stats: Mutex<Stats>,
}
#[derive(Default, serde::Serialize, Clone)]
struct Stats {
    events: u64,
    alerts: u64,
}
type S = State<Arc<App>>;

async fn index(app: &App, idx: &str, doc: &Value) -> Result<()> {
    app.http
        .post(format!("{}/{idx}/_doc?refresh=true", app.opensearch))
        .json(doc)
        .send()
        .await?
        .error_for_status()
        .context("index")?;
    Ok(())
}

/// Evaluate every rule against an enriched event; return the alerts that fire.
async fn detect(app: &App, event: &Value, now: i64) -> Vec<Value> {
    let mut alerts = Vec::new();
    for rule in &app.rules {
        if !rules::fields_match(rule, event) {
            continue;
        }
        // Threshold gate: count matching events per key within the window.
        if let Some(t) = &rule.threshold {
            let key = format!(
                "{}|{}",
                rule.id,
                event.get(&t.key).and_then(Value::as_str).unwrap_or("")
            );
            let bytes = event.get("bytes").and_then(Value::as_u64).unwrap_or(0);
            let mut w = app.windows.lock().await;
            let q = w.entry(key).or_default();
            q.push_back((now, bytes));
            while q.front().is_some_and(|(ts, _)| now - ts > t.window_secs) {
                q.pop_front();
            }
            let total_bytes: u64 = q.iter().map(|(_, b)| b).sum();
            let over_count = q.len() as u32 >= t.count;
            let over_bytes = t.min_bytes.is_none_or(|m| total_bytes >= m);
            if !(over_count && over_bytes) {
                continue;
            }
            q.clear(); // one alert per burst, not one per event over the line
        }
        // Recent-related-alert gate (e.g. a successful login from an IP that was just brute forcing).
        if let Some(r) = &rule.flag_if_recent_alert {
            let key = format!(
                "{}|{}",
                r.alert,
                event.get(&r.key).and_then(Value::as_str).unwrap_or("")
            );
            let ra = app.recent_alerts.lock().await;
            let recent = ra
                .get(&key)
                .is_some_and(|q| q.iter().any(|ts| now - ts <= r.window_secs));
            if !recent {
                continue;
            }
        }
        alerts.push(build_alert(rule, event));
        if rule.threshold.is_none() && rule.flag_if_recent_alert.is_none() {
            // simple rules fire once per matching event
        }
    }
    // Record raised alerts for later recent-alert gating.
    for a in &alerts {
        let rid = a["rule_id"].as_str().unwrap_or("");
        for key_field in ["source_ip", "host"] {
            if let Some(v) = event.get(key_field).and_then(Value::as_str) {
                let mut ra = app.recent_alerts.lock().await;
                ra.entry(format!("{rid}|{v}")).or_default().push_back(now);
            }
        }
    }
    alerts
}

fn build_alert(rule: &Rule, event: &Value) -> Value {
    json!({
        "alert_id": Uuid::new_v4().to_string(),
        "@timestamp": Utc::now().to_rfc3339(),
        "rule_id": rule.id,
        "title": rule.title,
        "technique": rule.technique,
        "tactic": rule.tactic,
        "level": rule.level,
        "response": rule.response,
        "host": event.get("host"),
        "user": event.get("user"),
        "source_ip": event.get("source_ip"),
        "command_line": event.get("command_line"),
        "event": event,
        "status": "new",
    })
}

async fn ingest(State(app): S, Json(raw): Json<Value>) -> impl IntoResponse {
    let now = Utc::now().timestamp();
    let event = enrich::enrich(raw, &Utc::now().to_rfc3339());
    if let Err(e) = index(&app, "soc-events", &event).await {
        tracing::error!(error = %e, "index event failed");
        return (StatusCode::SERVICE_UNAVAILABLE, "opensearch down").into_response();
    }
    app.stats.lock().await.events += 1;

    let alerts = detect(&app, &event, now).await;
    for alert in &alerts {
        let _ = index(&app, "soc-alerts", alert).await;
        app.stats.lock().await.alerts += 1;
        if let Some(soar) = &app.soar {
            // Fire-and-forget to the SOAR; the alert is already durable in OpenSearch.
            let soar = soar.clone();
            let http = app.http.clone();
            let body = alert.clone();
            tokio::spawn(async move {
                if let Err(e) = http.post(format!("{soar}/alert")).json(&body).send().await {
                    tracing::warn!(error = %e, "notify soar failed");
                }
            });
        }
        tracing::info!(rule = %alert["rule_id"], technique = %alert["technique"], "ALERT");
    }
    (
        StatusCode::ACCEPTED,
        Json(json!({ "alerts": alerts.len() })),
    )
        .into_response()
}

async fn health(State(app): S) -> impl IntoResponse {
    match app
        .http
        .get(format!("{}/_cluster/health", app.opensearch))
        .send()
        .await
    {
        Ok(r) if r.status().is_success() => (StatusCode::OK, "ok"),
        _ => (StatusCode::SERVICE_UNAVAILABLE, "opensearch down"),
    }
}
async fn stats(State(app): S) -> impl IntoResponse {
    Json(app.stats.lock().await.clone())
}

async fn ensure_indices(app: &App) {
    // ATT&CK fields as keywords so the dashboard can aggregate on them.
    let mapping = json!({"mappings": {"dynamic": true, "properties": {
        "technique": {"type": "keyword"}, "tactic": {"type": "keyword"}, "level": {"type": "keyword"},
        "rule_id": {"type": "keyword"}, "host": {"type": "keyword"}, "source_ip": {"type": "keyword"},
        "source_zone": {"type": "keyword"}, "status": {"type": "keyword"}, "@timestamp": {"type": "date"}
    }}});
    for idx in ["soc-events", "soc-alerts"] {
        let _ = app
            .http
            .put(format!("{}/{idx}", app.opensearch))
            .json(&mapping)
            .send()
            .await;
    }
}

#[tokio::main]
async fn main() -> Result<()> {
    tracing_subscriber::fmt()
        .with_env_filter(std::env::var("RUST_LOG").unwrap_or_else(|_| "info".into()))
        .init();
    let rules = rules::load(
        &tokio::fs::read_to_string(
            std::env::var("RULES").unwrap_or_else(|_| "/rules/rules.yml".into()),
        )
        .await?,
    )?;
    tracing::info!(rules = rules.len(), "loaded detection rules");
    let app = Arc::new(App {
        rules,
        opensearch: std::env::var("OPENSEARCH_URL")
            .unwrap_or_else(|_| "http://opensearch:9200".into()),
        soar: std::env::var("SOAR_URL").ok(),
        http: reqwest::Client::builder()
            .danger_accept_invalid_certs(true)
            .build()?,
        windows: Mutex::new(Default::default()),
        recent_alerts: Mutex::new(Default::default()),
        stats: Mutex::new(Stats::default()),
    });
    // Wait for OpenSearch, then create indices.
    for _ in 0..60 {
        if app
            .http
            .get(format!("{}/_cluster/health", app.opensearch))
            .send()
            .await
            .map(|r| r.status().is_success())
            .unwrap_or(false)
        {
            break;
        }
        tokio::time::sleep(std::time::Duration::from_secs(2)).await;
    }
    ensure_indices(&app).await;
    let router = Router::new()
        .route("/ingest", post(ingest))
        .route("/health", get(health))
        .route("/stats", get(stats))
        .with_state(app);
    let listener = tokio::net::TcpListener::bind("0.0.0.0:8080").await?;
    tracing::info!("collector listening on 8080");
    axum::serve(listener, router)
        .with_graceful_shutdown(async {
            tokio::signal::ctrl_c().await.ok();
        })
        .await?;
    Ok(())
}
