"""Builds dashboards/soc-objects.ndjson: index patterns, visualizations, a case search and the SOC overview
dashboard, as OpenSearch Dashboards saved objects. Every visualization points at its index pattern through
`references`, so an import into an empty Dashboards works (the hand-made version failed with "Trying to
initialize aggs without index pattern").

Run: python dashboards/build_saved_objects.py   then   bash scripts/load-dashboards.sh
"""

import json
import pathlib

OUT = pathlib.Path(__file__).with_name("soc-objects.ndjson")
REF = "kibanaSavedObjectMeta.searchSourceJSON.index"


def source(query: str = "") -> dict:
    return {"searchSourceJSON": json.dumps({"indexRefName": REF, "query": {"query": query, "language": "kuery"},
                                            "filter": []})}


def vis(vid, title, index, vtype, aggs, params, query=""):
    return {"id": vid, "type": "visualization",
            "attributes": {"title": title, "visState": json.dumps({"title": title, "type": vtype, "aggs": aggs,
                                                                   "params": params}),
                           "uiStateJSON": "{}", "description": "", "version": 1,
                           "kibanaSavedObjectMeta": source(query)},
            "references": [{"name": REF, "type": "index-pattern", "id": index}]}


def metric_params(label):
    return {"addTooltip": True, "addLegend": False, "type": "metric",
            "metric": {"percentageMode": False, "useRanges": False, "colorSchema": "Green to Red",
                       "metricColorMode": "None", "colorsRange": [{"from": 0, "to": 10000}],
                       "labels": {"show": True}, "invertColors": False,
                       "style": {"bgFill": "#000", "bgColor": False, "labelColor": False, "subText": label,
                                 "fontSize": 48}}}


def count(i="1"):
    return {"id": i, "enabled": True, "type": "count", "schema": "metric", "params": {}}


def terms(i, field, schema="bucket", size=10, label=None):
    p = {"field": field, "size": size, "order": "desc", "orderBy": "1", "otherBucket": False, "missingBucket": False}
    if label:
        p["customLabel"] = label
    return {"id": i, "enabled": True, "type": "terms", "schema": schema, "params": p}


table_params = {"perPage": 10, "showPartialRows": False, "showMetricsAtAllLevels": False, "showTotal": False,
                "totalFunc": "sum", "percentageCol": ""}

objects = [
    {"id": "soc-alerts", "type": "index-pattern",
     "attributes": {"title": "soc-alerts", "timeFieldName": "@timestamp"}, "references": []},
    {"id": "soc-cases", "type": "index-pattern",
     "attributes": {"title": "soc-cases", "timeFieldName": "@timestamp"}, "references": []},
    vis("v-alerts", "Alerts", "soc-alerts", "metric", [count()], metric_params("alerts raised")),
    vis("v-contained", "Cases contained", "soc-cases", "metric", [count()], metric_params("cases contained"),
        query="contained:true"),
    vis("v-response", "Mean response time (s)", "soc-cases", "metric",
        [{"id": "1", "enabled": True, "type": "avg", "schema": "metric", "params": {"field": "response_seconds"}}],
        metric_params("seconds, alert to action")),
    vis("v-tactic", "Alerts by ATT&CK tactic", "soc-alerts", "pie", [count(), terms("2", "tactic", "segment")],
        {"type": "pie", "addTooltip": True, "addLegend": True, "legendPosition": "right", "isDonut": True,
         "labels": {"show": True, "values": True, "last_level": True, "truncate": 100}}),
    vis("v-technique", "Alerts by ATT&CK technique", "soc-alerts", "table",
        [count(), terms("2", "technique", label="Technique"), terms("3", "title.keyword", label="Detection"),
         terms("4", "response.keyword", label="Playbook")], table_params),
    vis("v-cases", "Cases by host and status", "soc-cases", "table",
        [count(), terms("2", "host.keyword", label="Host"), terms("3", "status.keyword", label="Status"),
         terms("4", "level.keyword", label="Level")], table_params),
    {"id": "s-cases", "type": "search",
     "attributes": {"title": "Cases with triage", "columns": ["title", "level", "host", "triage"],
                    "sort": [["@timestamp", "desc"]], "description": "", "version": 1,
                    "kibanaSavedObjectMeta": source()},
     "references": [{"name": REF, "type": "index-pattern", "id": "soc-cases"}]},
]

layout = [  # (id, x, y, w, h, type)
    ("v-alerts", 0, 0, 16, 8, "visualization"), ("v-contained", 16, 0, 16, 8, "visualization"),
    ("v-response", 32, 0, 16, 8, "visualization"), ("v-tactic", 0, 8, 18, 15, "visualization"),
    ("v-technique", 18, 8, 30, 15, "visualization"), ("v-cases", 0, 23, 18, 15, "visualization"),
    ("s-cases", 18, 23, 30, 15, "search"),
]
panels, refs = [], []
for i, (oid, x, y, w, h, otype) in enumerate(layout):
    panels.append({"version": "3.0.0", "gridData": {"x": x, "y": y, "w": w, "h": h, "i": str(i)},
                   "panelIndex": str(i), "embeddableConfig": {}, "panelRefName": f"panel_{i}"})
    refs.append({"name": f"panel_{i}", "type": otype, "id": oid})
objects.append({"id": "soc-overview", "type": "dashboard",
                "attributes": {"title": "SOC overview", "panelsJSON": json.dumps(panels),
                               "optionsJSON": json.dumps({"useMargins": True, "hidePanelTitles": False}),
                               "timeRestore": False, "description": "Alerts, containment and triage", "version": 1,
                               "kibanaSavedObjectMeta": {"searchSourceJSON": json.dumps(
                                   {"query": {"query": "", "language": "kuery"}, "filter": []})}},
                "references": refs})

OUT.write_text("\n".join(json.dumps(o) for o in objects) + "\n", encoding="utf-8")
print(f"{OUT}: {len(objects)} objects")
