#!/usr/bin/env bash
# Import the SOC dashboard, its visualizations and index patterns into OpenSearch Dashboards.
set -euo pipefail
DASH=${DASH:-http://localhost:5601}
curl -sf -X POST "$DASH/api/saved_objects/_import?overwrite=true" -H "osd-xsrf: true" \
  --form file=@dashboards/soc-objects.ndjson | python -c "import json,sys; r=json.load(sys.stdin); print('imported', r.get('successCount'), 'errors', r.get('errors', []))"
