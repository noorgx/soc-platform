"""Writes docs/diagrams/architecture.drawio (9 pages). Run: python scripts/generate_diagrams.py
Export: draw.io -x -f png -p <page, from 1> -o docs/diagrams/<n>.png docs/diagrams/architecture.drawio
"""

import pathlib
from xml.sax.saxutils import escape

OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "diagrams" / "architecture.drawio"

# One color meaning on every page
OURS = "#1971C2"  # built in this repo
EXT = "#E8590C"  # outside systems and people's tools
DATA = "#2B8A3E"  # data stores, queues, caches
INFRA = "#495057"  # hosting, CI, network
RED = "#C92A2A"  # failure path
GREY = "#868E96"
FILL = {OURS: "#E7F5FF", EXT: "#FFF4E6", DATA: "#EBFBEE", INFRA: "#F1F3F5", RED: "#FFF5F5"}

# AWS architecture icon colors (official categories)
AWS_COMPUTE = "#ED7100"
AWS_DB = "#C925D1"
AWS_STORAGE = "#7AA116"
AWS_NET = "#8C4FFF"
AWS_SEC = "#DD344C"
AWS_MGMT = "#E7157B"
AWS_APP = "#E7157B"


class Page:
    def __init__(self, key, name, w=1500, h=900):
        self.key, self.name, self.w, self.h = key, name, w, h
        self.cells, self.n = [], 1

    def id(self):
        self.n += 1
        return f"{self.key}{self.n}"

    def add(self, style, value="", x=0, y=0, w=120, h=60, parent="1", edge=False, src=None, tgt=None, points=None):
        cid = self.id()
        a = f'id="{cid}" value="{escape(value, {chr(34): "&quot;"})}" style="{style}" parent="{parent}"'
        if edge:
            a += ' edge="1"' + (f' source="{src}"' if src else "") + (f' target="{tgt}"' if tgt else "")
            pts = ""
            if points:
                pts = '<Array as="points">' + "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in points) + "</Array>"
            geo = f'<mxGeometry relative="1" as="geometry">{pts}</mxGeometry>'
        else:
            a += ' vertex="1"'
            geo = f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/>'
        self.cells.append(f"<mxCell {a}>{geo}</mxCell>")
        return cid

    def title(self, text, sub=""):
        self.add("text;html=1;fontSize=20;fontStyle=1;align=left;verticalAlign=middle;", text, 40, 16, 1000, 32)
        if sub:
            self.add(
                "text;html=1;fontSize=12;fontColor=#495057;align=left;verticalAlign=middle;", sub, 40, 46, 1300, 22
            )

    def box(self, label, x, y, w, h, color, bold=False, size=12):
        return self.add(
            f"rounded=1;arcSize=8;html=1;whiteSpace=wrap;fillColor={FILL.get(color, '#FFFFFF')};strokeColor={color};"
            f"strokeWidth=1.5;fontSize={size};{'fontStyle=1;' if bold else ''}",
            label,
            x,
            y,
            w,
            h,
        )

    def db(self, label, x, y, w=120, h=74, color=DATA):
        return self.add(
            f"shape=cylinder3;boundedLbl=1;backgroundOutline=1;size=10;html=1;whiteSpace=wrap;fillColor={FILL[color]};"
            f"strokeColor={color};strokeWidth=1.5;fontSize=11;",
            label,
            x,
            y,
            w,
            h,
        )

    def queue(self, label, x, y, w=150, h=48):
        return self.add(
            f"shape=mxgraph.basic.layered_rect;dx=8;html=1;whiteSpace=wrap;fillColor={FILL[DATA]};strokeColor={DATA};"
            "strokeWidth=1.5;fontSize=11;",
            label,
            x,
            y,
            w,
            h,
        )

    def redis(self, label, x, y, size=54):
        # Official Redis logo shape from the draw.io "mscae" / "cisco" set is not stable; use the AWS ElastiCache icon.
        return self.aws("elasticache_for_redis", label, x, y, AWS_DB, size)

    def group(self, label, x, y, w, h, color, dashed=True):
        return self.add(
            f"rounded=1;arcSize=3;html=1;fillColor=none;{'dashed=1;' if dashed else ''}strokeColor={color};strokeWidth=2;"
            f"verticalAlign=top;align=left;spacingLeft=10;spacingTop=4;fontStyle=1;fontColor={color};fontSize=12;",
            label,
            x,
            y,
            w,
            h,
        )

    def aws_group(self, kind, label, x, y, w, h, stroke, dashed=False):
        icons = {
            "cloud": "group_aws_cloud_alt",
            "region": "group_region",
            "vpc": "group_vpc2",
            "public": "group_security_group",
            "private": "group_security_group",
            "az": None,
        }
        icon = icons.get(kind)
        style = (
            f"points=[];outlineConnect=0;html=1;whiteSpace=wrap;fontSize=12;fontStyle=1;container=1;collapsible=0;"
            f"recursiveResize=0;shape=mxgraph.aws4.group;grIcon=mxgraph.aws4.{icon};strokeColor={stroke};fillColor=none;"
            f"verticalAlign=top;align=left;spacingLeft=30;fontColor={stroke};{'dashed=1;' if dashed else 'dashed=0;'}"
            if icon
            else f"rounded=0;html=1;fillColor=none;dashed=1;strokeColor={stroke};verticalAlign=top;align=center;fontColor={stroke};fontSize=12;fontStyle=1;"
        )
        return self.add(style, label, x, y, w, h)

    def aws(self, res, label, x, y, color, size=54):
        return self.add(
            f"sketch=0;outlineConnect=0;fontColor=#232F3E;gradientColor=none;fillColor={color};strokeColor=#ffffff;dashed=0;"
            f"verticalLabelPosition=bottom;verticalAlign=top;align=center;html=1;fontSize=11;fontStyle=0;aspect=fixed;"
            f"shape=mxgraph.aws4.resourceIcon;resIcon=mxgraph.aws4.{res};labelBackgroundColor=#FFFFFF;",
            label,
            x,
            y,
            size,
            size,
        )

    def person(self, label, x, y):
        return self.add(
            "shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;outlineConnect=0;fontSize=12;"
            "strokeColor=#343A40;fillColor=#FFFFFF;",
            label,
            x,
            y,
            30,
            56,
        )

    def arrow(self, s, t, label="", color=GREY, dashed=False, points=None, both=False):
        return self.add(
            f"edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;endFill=1;strokeColor={color};strokeWidth=1.5;"
            f"fontSize=10;labelBackgroundColor=#FFFFFF;{'dashed=1;' if dashed else ''}{'startArrow=block;startFill=1;' if both else ''}",
            label,
            edge=True,
            src=s,
            tgt=t,
            points=points,
        )

    def line(self, s, t, label=""):
        return self.add(
            f"endArrow=none;html=1;strokeColor={GREY};fontSize=10;labelBackgroundColor=#FFFFFF;",
            label,
            edge=True,
            src=s,
            tgt=t,
        )

    def text(self, label, x, y, w=300, h=24, size=11, bold=False, color="#212529", align="left"):
        return self.add(
            f"text;html=1;whiteSpace=wrap;align={align};verticalAlign=middle;fontSize={size};fontColor={color};"
            f"{'fontStyle=1;' if bold else ''}",
            label,
            x,
            y,
            w,
            h,
        )

    def legend(self, x, y):
        self.text("Legend", x, y, 120, 20, 12, True)
        for i, (c, t) in enumerate(
            [
                (OURS, "Built in this repo"),
                (EXT, "Outside system / user tool"),
                (DATA, "Data store / queue / cache"),
                (INFRA, "Hosting / CI / network"),
                (RED, "Failure path"),
            ]
        ):
            self.add(
                f"rounded=1;html=1;fillColor={FILL[c]};strokeColor={c};strokeWidth=1.5;", "", x, y + 26 + i * 22, 16, 14
            )
            self.text(t, x + 24, y + 21 + i * 22, 190, 22, 11)

    def table(self, title, fields, x, y, color=DATA, w=240):
        h = 26 + 16 * len(fields)
        cid = self.add(
            f"swimlane;fontStyle=1;startSize=26;fillColor={FILL.get(color, '#fff')};strokeColor={color};html=1;fontSize=12;",
            title,
            x,
            y,
            w,
            h,
        )
        self.add(
            "text;html=1;align=left;verticalAlign=top;spacingLeft=6;fontSize=10;whiteSpace=wrap;",
            "<br>".join(fields),
            0,
            26,
            w,
            h - 26,
            parent=cid,
        )
        return cid

    def az(self, path, label, x, y, size=50):
        return self.add(
            f"image;aspect=fixed;html=1;points=[];align=center;fontSize=11;image=img/lib/azure2/{path}.svg;"
            "verticalLabelPosition=bottom;verticalAlign=top;labelBackgroundColor=#FFFFFF;",
            label,
            x,
            y,
            size,
            size,
        )

    def phone(self, label, x, y, color=OURS):
        return self.add(
            f"shape=mxgraph.android.phone2;strokeWidth=2;html=1;fillColor={FILL[color]};strokeColor={color};"
            "verticalLabelPosition=bottom;verticalAlign=top;fontSize=11;whiteSpace=wrap;",
            label,
            x,
            y,
            50,
            90,
        )

    def state(self, label, x, y, color=OURS, w=150, h=50):
        return self.add(
            f"rounded=1;arcSize=30;html=1;whiteSpace=wrap;fillColor={FILL[color]};strokeColor={color};fontSize=11;",
            label,
            x,
            y,
            w,
            h,
        )

    def dot(self, x, y):
        return self.add("ellipse;html=1;fillColor=#212529;strokeColor=none;", "", x, y, 20, 20)

    def xml(self):
        edges = [c for c in self.cells if 'edge="1"' in c]
        others = [c for c in self.cells if 'edge="1"' not in c]
        body = '<mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(edges + others)
        return (
            f'<diagram id="{self.key}" name="{escape(self.name)}"><mxGraphModel dx="{self.w}" dy="{self.h}" grid="1" gridSize="10" '
            f'guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{self.w}" '
            f'pageHeight="{self.h}" math="0" shadow="0"><root>{body}</root></mxGraphModel></diagram>'
        )


pages = []


def msg(p, xs, a, b, label, y, color="#212529"):
    p.add(
        f"endArrow=block;endFill=1;html=1;strokeColor={color};fontSize=10;labelBackgroundColor=#FFFFFF;verticalAlign=bottom;fontColor={color};",
        label,
        edge=True,
    )
    p.cells[-1] = p.cells[-1].replace(
        '<mxGeometry relative="1" as="geometry"></mxGeometry>',
        f'<mxGeometry relative="1" as="geometry"><mxPoint x="{xs[a]}" y="{y}" as="sourcePoint"/><mxPoint x="{xs[b]}" y="{y}" as="targetPoint"/></mxGeometry>'
        if a != b
        # A call to itself: a short loop to the right of the lifeline.
        else f'<mxGeometry relative="1" as="geometry"><mxPoint x="{xs[a]}" y="{y - 8}" as="sourcePoint"/><mxPoint x="{xs[a]}" y="{y + 8}" as="targetPoint"/>'
        f'<Array as="points"><mxPoint x="{xs[a] + 40}" y="{y - 8}"/><mxPoint x="{xs[a] + 40}" y="{y + 8}"/></Array></mxGeometry>',
    )


def lifelines(p, cols, top=90, gap=270, x0=60, height=780):
    xs = []
    for i, (n, c) in enumerate(cols):
        x = x0 + i * gap
        xs.append(x + 90)
        p.box(f"<b>{n}</b>", x, top, 180, 40, c)
        p.add(
            f"line;strokeWidth=1;direction=south;html=1;dashed=1;strokeColor={GREY};", "", x + 89, top + 40, 2, height
        )
    return xs



# 1 Context
p = Page("ctx", "1 System context", 1500, 640)
p.title("System context", "Collect logs, detect attacks (ATT&CK), contain them automatically, triage with AI")
analyst = p.person("SOC analyst", 80, 130)
attacker = p.person("Attacker", 80, 400)
sys_ = p.box("<b>SOC platform</b><br>SIEM + SOAR,<br>detect and contain", 560, 240, 260, 100, OURS, size=13)
estate = p.box("Monitored estate<br>(servers, laptops, network)", 1100, 130, 240, 70, EXT)
claude = p.box("Claude<br>(alert triage)", 1120, 280, 180, 60, EXT)
attack = p.box("MITRE ATT&CK", 1120, 410, 180, 50, GREY)
p.arrow(analyst, sys_, "read alerts, cases")
p.arrow(attacker, estate, "intrusion", color=RED)
p.arrow(estate, sys_, "logs")
p.arrow(sys_, estate, "contain (isolate, block, disable)", color=RED, points=[(690, 220)])
p.arrow(sys_, claude, "alert -> triage")
p.arrow(attack, sys_, "technique mapping", dashed=True)
pages.append(p)

# 2 Containers
p = Page("cont", "2 Containers", 1800, 820)
p.title("Containers", "Rust detection in front of OpenSearch; Python SOAR drives response; every rule proven")
agents = p.box("Agents / sensors<br>(syslog, Sysmon, netflow)", 60, 140, 220, 70, EXT)
col = p.box("<b>collector</b> (Rust)<br>enrich (zone, ATT&CK tag),<br>index, real-time detection", 60, 320, 240, 100, OURS)
os_ = p.db("<b>OpenSearch</b><br>events, alerts, cases", 540, 300, 180, 110)
dash = p.box("<b>Dashboards</b><br>SIEM UI", 540, 560, 180, 70, INFRA)
soar = p.box("<b>soar</b> (Python)<br>cases, triage, playbooks", 980, 300, 230, 90, OURS)
enforce = p.box("<b>enforce</b><br>EDR / firewall / IdP (mock)", 980, 500, 230, 70, OURS)
claude = p.box("Claude", 1320, 180, 140, 60, EXT)
sim = p.box("<b>simulate</b><br>attacker (ATT&CK)", 60, 560, 220, 70, GREY)
p.arrow(agents, col, "events")
p.arrow(col, os_, "index events + alerts")
p.arrow(os_, dash, "", dashed=True)
p.arrow(col, soar, "alert", color=RED, points=[(320, 310)])
p.arrow(soar, enforce, "run playbook", color=RED)
p.arrow(soar, os_, "write case", points=[(1000, 420), (730, 420)])
p.arrow(soar, claude, "triage", dashed=True)
p.arrow(sim, col, "attack events", color=RED, points=[(290, 595), (180, 595), (180, 430)])
pages.append(p)

# 3 Deployment
p = Page("dep", "3 Deployment", 1500, 640)
p.title("Deployment", "Docker Compose (shown) or Kubernetes; provisioned with Ansible; agents on every host")
p.group("SOC host / cluster", 40, 110, 900, 440, INFRA)
for i, (t, c) in enumerate([("OpenSearch", INFRA), ("Dashboards", INFRA), ("collector", OURS), ("soar", OURS), ("enforce", OURS)]):
    p.box(t, 80 + (i % 3) * 270, 180 + (i // 3) * 140, 220, 70, c)
p.box("Monitored hosts<br>(agents ship logs)", 1020, 180, 240, 70, EXT)
p.box("Real enforcement<br>EDR, firewall, Entra ID", 1020, 330, 240, 70, EXT)
pages.append(p)

# 4 Data flow
p = Page("df", "4 Data flow", 1800, 420)
p.title("Data flow: a log line to a contained attack")
prev = None
for i, (t, c) in enumerate([("agent log", EXT), ("collector:<br>enrich + tag", OURS), ("index to<br>OpenSearch", INFRA), ("rule match<br>(threshold/gate)", OURS),
                            ("alert (ATT&CK)", RED), ("SOAR: case<br>+ AI triage", OURS), ("playbook", OURS), ("host isolated /<br>IP blocked", RED)]):
    b = p.box(t, 20 + i * 220, 170, 190, 70, c)
    if prev:
        p.arrow(prev, b, "")
    prev = b
pages.append(p)

# 5 Sequence
p = Page("seq", "5 Sequence", 1800, 800)
p.title("Sequence: brute force detected and contained")
xs = lifelines(p, [("Attacker", EXT), ("collector", OURS), ("OpenSearch", INFRA), ("SOAR", OURS), ("enforce", OURS)], gap=320, height=680)
y = 160
for a, b, label in [(0, 1, "8+ SSH failures from one IP"), (1, 2, "index events"), (1, 1, "threshold rule fires (T1110)"),
                    (1, 2, "index alert"), (1, 3, "notify alert"), (3, 3, "AI triage"), (3, 4, "block_ip playbook"), (4, 3, "blocked"), (3, 2, "write case (contained)")]:
    msg(p, xs, a, b, label, y)
    y += 48
y += 10
p.text("<b>Then</b>", 60, y, 300, 24, color=RED)
for a, b, label in [(0, 1, "login from the same IP -> critical (T1110)"), (1, 3, "isolate_host"), (0, 1, "mimikatz, psexec, net admin... each detected + contained")]:
    y += 40
    msg(p, xs, a, b, label, y, RED)
pages.append(p)

# 6 Use cases
p = Page("uc", "6 Use cases", 1300, 600)
p.title("Use cases")
analyst = p.person("SOC analyst", 80, 150)
eng = p.person("Detection engineer", 80, 440)
p.group("SOC platform", 320, 90, 700, 480, OURS)
uc = {}
for i, (k, label) in enumerate([("triage", "Triage alerts"), ("cases", "Work cases"), ("hunt", "Search logs (SIEM)"),
                                ("rules", "Write detection rules"), ("simulate", "Run attack simulation"), ("respond", "Auto-contain attacks")]):
    uc[k] = p.add("ellipse;whiteSpace=wrap;html=1;fillColor=#E7F5FF;strokeColor=#1971C2;fontSize=12;", label, 380 + (i % 2) * 300, 130 + (i // 2) * 120, 240, 54)
for k in ("triage", "cases", "hunt"):
    p.line(analyst, uc[k])
for k in ("rules", "simulate", "respond"):
    p.line(eng, uc[k])
pages.append(p)

# 7 Modules
p = Page("mod", "7 Modules", 1400, 520)
p.title("Modules")
m = {}
for k, label, x, y, c in [("main", "collector/src/main.rs<br>ingest, detect, respond", 60, 120, OURS), ("rules", "collector/src/rules.rs<br>rule model + matching", 60, 300, OURS),
                          ("enr", "collector/src/enrich.rs<br>zone + ATT&CK tag", 420, 120, OURS), ("soar", "soar/app.py<br>cases, triage, playbooks", 420, 300, OURS),
                          ("enf", "enforce/app.py<br>EDR/fw/IdP mock", 780, 120, OURS), ("sim", "simulate/attack.py", 780, 300, GREY),
                          ("ry", "rules/rules.yml (Sigma subset)", 1120, 120, INFRA)]:
    m[k] = p.box(label, x, y, 280, 70, c)
for a_, b_ in [("main", "rules"), ("main", "enr"), ("main", "soar"), ("soar", "enf")]:
    p.arrow(m[a_], m[b_], "")
pages.append(p)

# 8 Data model
p = Page("erd", "8 Data model", 1400, 560)
p.title("Data model", "OpenSearch indices and the rule schema")
p.table("soc-events", ["@timestamp", "host, user, source_ip", "event_type, command_line", "source_zone, enrich.technique"], 60, 100)
p.table("soc-alerts", ["alert_id", "rule_id, title", "technique, tactic, level", "response, host, source_ip", "status"], 60, 320, color=RED)
p.table("soc-cases", ["case_id", "technique, tactic, level", "triage, triage_source", "response {action, target, ok}", "contained, response_seconds"], 500, 100, color=DATA)
p.table("rule (rules.yml)", ["id, title, technique, tactic, level", "match / match_any", "threshold {key, count, window}", "flag_if_recent_alert", "response"], 500, 360, color=GREY)
p.table("enforcement state", ["isolated_hosts", "blocked_ips", "disabled_users"], 940, 100, color=OURS)
pages.append(p)

# 9 State machines
p = Page("st", "9 State machines", 1400, 500)
p.title("State machines", "An alert to a contained case, and host containment")
d = p.dot(40, 165)
s1 = p.state("event", 90, 150)
s2 = p.state("alert (ATT&CK)", 320, 150, RED)
s3 = p.state("case + triage", 580, 150, DATA)
s4 = p.state("contained", 840, 150, DATA)
s5 = p.state("open (no action)", 840, 260)
p.arrow(d, s1, "ingested")
p.arrow(s1, s2, "rule matches")
p.arrow(s2, s3, "SOAR opens case")
p.arrow(s3, s4, "playbook ok")
p.arrow(s3, s5, "no response / failed", dashed=True)
h0 = p.dot(40, 390)
h1 = p.state("normal", 90, 375)
h2 = p.state("isolated", 360, 375, RED)
h3 = p.state("restored", 620, 375, DATA)
p.arrow(h0, h1, "")
p.arrow(h1, h2, "isolate_host")
p.arrow(h2, h3, "analyst clears", dashed=True)
pages.append(p)

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text('<mxfile host="generate_diagrams.py">' + "".join(pg.xml() for pg in pages) + "</mxfile>\n", encoding="utf-8")
print(f"{OUT}: {len(pages)} pages")
