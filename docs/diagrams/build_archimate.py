#!/usr/bin/env python3
"""Write the three platform figures as Sketchdraw diagram code, in ArchiMate 3 notation.

Each output file is diagram code: one element or connector per line, the text that the
Sketchdraw code panel and its `sketchdraw_apply_code` tool accept. Render the files with the
Sketchdraw export (see README.md in this folder).

Usage:
    python3 build_archimate.py <output directory>
"""

import json
import sys
from pathlib import Path

# Layer colours follow the ArchiMate 3 convention: business yellow, application cyan, technology green.
LAYER = {
    "business": ("#FFFFB5", "#B3A100"),
    "application": ("#B5FFFF", "#0E9AA7"),
    "technology": ("#C9E7B7", "#4E8A3A"),
    "note": ("#F3F4F6", "#9CA3AF"),
}

# ArchiMate relationship notation mapped to Sketchdraw connector markers.
RELATION = {
    "serving": {"endMarker": "line-arrow", "dash": "solid"},  # solid line, open arrow
    "realization": {"endMarker": "triangle", "dash": "dashed"},  # dashed line, hollow triangle
    "flow": {"endMarker": "solid-arrow", "dash": "dashed"},  # dashed line, filled arrow
    "triggering": {"endMarker": "solid-arrow", "dash": "solid"},  # solid line, filled arrow
    "access": {"endMarker": "line-arrow", "dash": "dotted"},  # dotted line, open arrow
    "influence": {"endMarker": "line-arrow", "dash": "dashed"},  # dashed line, open arrow
    "aggregation": {"startMarker": "diamond", "endMarker": "none", "dash": "solid"},  # hollow diamond at the whole
    "assignment": {"startMarker": "solid-circle", "endMarker": "solid-arrow", "dash": "solid"},
}


class Diagram:
    def __init__(self, doc_id: str, title: str, page_name: str):
        self.doc_id = doc_id
        self.title = title
        self.page_name = page_name
        self.containers: list[str] = []
        self.elements: list[str] = []
        self.connectors: list[str] = []
        self.geometry: dict[str, tuple[float, float, float, float]] = {}

    @staticmethod
    def _line(keyword: str, ident: str, obj: dict) -> str:
        return f'{keyword} "{ident}" ' + json.dumps(obj, ensure_ascii=False, separators=(",", ":"))

    def container(self, ident: str, label: str, x: float, y: float, w: float, h: float, parent: str | None = None, align: str = "left"):
        obj = {
            "x": x,
            "y": y,
            "width": w,
            "height": h,
            "text": label,
            "style": {
                "fill": "#FFFFFF",
                "stroke": "#6B7280",
                "strokeWidth": 1.2,
                "fontSize": 15,
                "textAlign": align,
                "verticalAlign": "top",
                "textColor": "#374151",
            },
        }
        if parent:
            obj["parentId"] = parent
        self.geometry[ident] = (x, y, w, h)
        self.containers.append(self._line("container", ident, obj))

    def box(
        self,
        ident: str,
        kind: str,
        label: str,
        layer: str,
        x: float,
        y: float,
        w: float,
        h: float,
        *,
        rounded: bool = False,
        parent: str | None = None,
        dashed: bool = False,
    ):
        fill, stroke = LAYER[layer]
        style = {
            "fill": fill,
            "stroke": stroke,
            "strokeWidth": 1.5,
            "fontSize": 13,
            "textAlign": "center",
            "verticalAlign": "middle",
            "textColor": "#111827",
        }
        if dashed:
            style.update({"strokeDash": "dashed", "fill": "#F3F4F6", "stroke": "#6B7280", "textColor": "#4B5563"})
        obj = {"x": x, "y": y, "width": w, "height": h, "text": f"«{kind}»\n{label}", "style": style}
        if rounded:
            obj["shapeVariant"] = "rounded"
            style["cornerRadius"] = 18
        if parent:
            obj["parentId"] = parent
        self.geometry[ident] = (x, y, w, h)
        self.elements.append(self._line("rectangle", ident, obj))

    def note(self, ident: str, text: str, x: float, y: float, w: float, h: float):
        obj = {
            "x": x,
            "y": y,
            "width": w,
            "height": h,
            "text": text,
            "style": {"fontSize": 12, "textAlign": "left", "verticalAlign": "top", "textColor": "#6B7280"},
        }
        self.geometry[ident] = (x, y, w, h)
        self.elements.append(self._line("text", ident, obj))

    # Anchors are relative (0 to 1) positions on an element's bounds. Helpers take an absolute x
    # when the connector must meet the element at a given place; otherwise the middle of the side.
    def _rel_x(self, ident: str, x: float | None) -> float:
        ex, _, ew, _ = self.geometry[ident]
        return 0.5 if x is None else (x - ex) / ew

    def top(self, ident: str, x: float | None = None):
        return (self._rel_x(ident, x), 0.0)

    def bottom(self, ident: str, x: float | None = None):
        return (self._rel_x(ident, x), 1.0)

    @staticmethod
    def left(_ident: str):
        return (0.0, 0.5)

    @staticmethod
    def right(_ident: str):
        return (1.0, 0.5)

    def relate(self, kind: str, src: str, dst: str, a: tuple[float, float], b: tuple[float, float], label: str | None = None):
        """Connector from src (anchor a) to dst (anchor b), drawn as a straight line."""
        sx, sy, sw, sh = self.geometry[src]
        dx, dy, dw, dh = self.geometry[dst]
        p1 = (sx + a[0] * sw, sy + a[1] * sh)
        p2 = (dx + b[0] * dw, dy + b[1] * dh)
        x, y = min(p1[0], p2[0]), min(p1[1], p2[1])
        w, h = abs(p2[0] - p1[0]), abs(p2[1] - p1[1])
        rel = RELATION[kind]
        obj = {
            "x": x,
            "y": y,
            "width": w,
            "height": h,
            "points": [{"x": p1[0] - x, "y": p1[1] - y}, {"x": p2[0] - x, "y": p2[1] - y}],
            "from": {"elementId": src, "anchor": {"x": a[0], "y": a[1]}},
            "to": {"elementId": dst, "anchor": {"x": b[0], "y": b[1]}},
            "style": {"stroke": "#374151", "strokeWidth": 1.5, "strokeDash": rel["dash"], "fontSize": 12, "textColor": "#374151"},
        }
        for marker in ("startMarker", "endMarker"):
            if marker in rel:
                obj[marker] = rel[marker]
        self.connectors.append(self._line("connector", f"{kind}:{src}.to.{dst}", obj))
        if label:
            # Connectors carry no label field, so the label is a small text element at the midpoint.
            mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
            # Left-aligned just right of the line, so the line never runs through the text.
            lbl = {
                "x": mx + 8,
                "y": my - 9,
                "width": 180,
                "height": 18,
                "text": label,
                "style": {"fill": "#FFFFFF", "fontSize": 11, "textAlign": "left", "verticalAlign": "middle", "textColor": "#374151"},
            }
            self.elements.append(self._line("text", f"label:{kind}:{src}.to.{dst}", lbl))

    def render(self) -> str:
        head = [
            "sketchdraw 2",
            "document " + json.dumps({"id": self.doc_id, "title": self.title}, ensure_ascii=False, separators=(",", ":")),
            self._line("page", "page:1", {"name": self.page_name}),
        ]
        return "\n".join(head + self.containers + self.elements + self.connectors) + "\n"


def big_picture() -> Diagram:
    d = Diagram("doc-cdmp-big-picture", "Commercial Data Management Platform: big picture (ArchiMate)", "Big picture")
    # Five columns, each 230 wide, shared by every row so that the connectors run straight.
    c1, c2, c3, c4, c5 = 60, 330, 600, 870, 1140
    w = 230

    d.container("layer:business", "Business layer", 40, 40, 1350, 220)
    d.container("layer:application", "Application layer", 40, 290, 1350, 540)
    d.container("cp", "Control plane", 60, 405, 1310, 215, parent="layer:application")
    d.container("layer:technology", "Technology layer", 40, 850, 1350, 125)

    # Business layer. Top row: who decides and who builds. Second row: who reads.
    d.box("bu:council", "Business Role", "Governance council", "business", c1, 85, w, 60, parent="layer:business")
    d.box("bu:workflow", "Business Process", "Rule approval workflow", "business", c2, 85, w, 60, parent="layer:business")
    d.box("bu:squads", "Business Role", "Product squads: build and run products", "business", c3, 85, w, 60, parent="layer:business")
    d.box("bu:bankers", "Business Actor", "Bankers and relationship managers", "business", c2, 185, w, 60, parent="layer:business")
    d.box("bu:executives", "Business Actor", "Business executives", "business", c3, 185, w, 60, parent="layer:business")
    d.box("bu:risk", "Business Actor", "Risk, audit and compliance", "business", c4, 185, w, 60, parent="layer:business")
    d.box("bu:stewards", "Business Role", "Data owners and stewards", "business", c5, 185, w, 60, parent="layer:business")

    # Application services that the business reads.
    d.box("svc:client360", "Application Service", "Client 360: labels, owners, freshness", "application", c2, 330, w, 60, rounded=True, parent="layer:application")
    d.box("svc:kpis", "Application Service", "KPIs with trust scores", "application", c3, 330, w, 60, rounded=True, parent="layer:application")
    d.box("svc:audit", "Application Service", "Lineage and access audit trail", "application", c4, 330, w, 60, rounded=True, parent="layer:application")
    d.box("svc:alerts", "Application Service", "Quality alerts and SLA escalation", "application", c5, 330, w, 60, rounded=True, parent="layer:application")

    # Control plane: the six parts in the design, plus the KPI layer, which is not yet designed.
    d.box("cp:gate", "Application Component", "Policy and AI gate: access and masking", "application", c1, 445, w, 65, parent="cp")
    d.box("cp:storefront", "Application Component", "Storefront: labels, freshness, owners", "application", c2, 445, w, 65, parent="cp")
    d.box("cp:kpi", "Application Component", "KPI layer: not yet designed", "application", c3, 445, w, 65, dashed=True, parent="cp")
    d.box("cp:catalog", "Application Component", "Catalog and lineage (OpenMetadata in trial)", "application", c4, 445, w, 65, parent="cp")
    d.box("cp:dq", "Application Component", "Data quality hub", "application", c5, 445, w, 65, parent="cp")
    d.box("cp:registry", "Application Component", "Product registry: checks each contract and load before CERTIFIED", "application", 80, 545, 1000, 60, parent="cp")
    d.box("cp:master", "Application Component", "Master data hub: golden customer ID", "application", c5, 545, w, 60, parent="cp")

    # Product plane: squads build and run the products. The Customer product is the first one.
    d.box("pr:customer", "Application Component", "Customer product (trial)", "application", c1, 690, w, 66, parent="layer:application")
    d.box("pr:lending", "Application Component", "Lending product (squad-owned)", "application", c2, 690, w, 66, parent="layer:application")
    d.box("pr:deposits", "Application Component", "Deposits product (squad-owned)", "application", c3, 690, w, 66, parent="layer:application")
    d.box("pr:treasury", "Application Component", "Treasury product (squad-owned)", "application", c4, 690, w, 66, parent="layer:application")
    d.box("pr:later", "Application Component", "Further products (after the trial)", "application", c5, 690, w, 66, dashed=True, parent="layer:application")

    # Technology layer: the source systems and the trial hosting.
    d.box("tech:core", "Node", "Core systems on the mainframe: lending, deposits, trade", "technology", 60, 900, 1000, 56, parent="layer:technology")
    d.box("tech:gcp", "Node", "Google Cloud (trial): PostgreSQL serving copy", "technology", c5, 900, w, 56, parent="layer:technology")

    # Relationships
    d.relate("realization", "cp:storefront", "svc:client360", d.top("cp:storefront"), d.bottom("svc:client360"))
    d.relate("realization", "cp:kpi", "svc:kpis", d.top("cp:kpi"), d.bottom("svc:kpis"))
    d.relate("realization", "cp:catalog", "svc:audit", d.top("cp:catalog"), d.bottom("svc:audit"))
    d.relate("realization", "cp:dq", "svc:alerts", d.top("cp:dq"), d.bottom("svc:alerts"))

    d.relate("serving", "svc:client360", "bu:bankers", d.top("svc:client360"), d.bottom("bu:bankers"))
    d.relate("serving", "svc:kpis", "bu:executives", d.top("svc:kpis"), d.bottom("bu:executives"))
    d.relate("serving", "svc:audit", "bu:risk", d.top("svc:audit"), d.bottom("bu:risk"))
    d.relate("serving", "svc:alerts", "bu:stewards", d.top("svc:alerts"), d.bottom("bu:stewards"))

    d.relate("influence", "cp:gate", "cp:storefront", d.right("cp:gate"), d.left("cp:storefront"))
    d.relate("serving", "cp:registry", "cp:storefront", d.top("cp:registry", 445), d.bottom("cp:storefront"))

    d.relate("flow", "pr:customer", "cp:registry", d.top("pr:customer", 175), d.bottom("cp:registry", 175))
    d.relate("flow", "pr:lending", "cp:registry", d.top("pr:lending", 445), d.bottom("cp:registry", 445))
    d.relate("flow", "pr:deposits", "cp:registry", d.top("pr:deposits", 715), d.bottom("cp:registry", 715))
    d.relate("flow", "pr:treasury", "cp:registry", d.top("pr:treasury", 985), d.bottom("cp:registry", 985))

    d.relate("flow", "tech:core", "pr:customer", d.top("tech:core", 175), d.bottom("pr:customer", 175))
    d.relate("flow", "tech:core", "pr:lending", d.top("tech:core", 445), d.bottom("pr:lending", 445))
    d.relate("flow", "tech:core", "pr:deposits", d.top("tech:core", 715), d.bottom("pr:deposits", 715))
    d.relate("flow", "tech:core", "pr:treasury", d.top("tech:core", 985), d.bottom("pr:treasury", 985))

    d.relate("assignment", "bu:council", "bu:workflow", d.right("bu:council"), d.left("bu:workflow"))

    d.note("note:legend", "Simplified ArchiMate 3 notation: colour shows the layer and each box names its element type. The control plane checks and labels products and never runs them. Dashed boxes are planned or not yet designed. Dashed arrows carry contracts, lineage and quality signals to the registry. Trial products: decision 4 in Annex J.", 40, 985, 1350, 44)
    return d


def customer_architecture() -> Diagram:
    d = Diagram("doc-cdmp-customer-architecture", "Customer product: architecture (ArchiMate)", "Customer architecture")
    d.container("layer:application", "Application layer: Customer product", 40, 40, 1320, 400)
    d.container("layer:technology", "Technology layer (cloud-agnostic prototype; GCP is the next step)", 40, 470, 1320, 180)

    # Sources and pipeline
    d.box("src:lending", "Application Component", "Lending system (loans, balances)", "application", 60, 100, 200, 70, parent="layer:application")
    d.box("src:deposits", "Application Component", "Deposit system (accounts, balances)", "application", 300, 100, 200, 70, parent="layer:application")
    d.box("src:trade", "Application Component", "Trade system (trade records)", "application", 540, 100, 200, 70, parent="layer:application")
    d.box("src:reference", "Application Component", "Reference extract (legal name, LEI)", "application", 780, 100, 200, 70, parent="layer:application")

    d.box("fn:land", "Application Process", "Landing: raw files stamped on arrival", "application", 60, 230, 200, 70, parent="layer:application")
    d.box("fn:standardise", "Application Process", "Standardise: types, codes, names", "application", 300, 230, 200, 70, parent="layer:application")
    d.box("fn:match", "Application Process", "Match clients: rules first", "application", 540, 230, 200, 70, parent="layer:application")
    d.box("fn:publish", "Application Process", "Publish: Customer 360 table", "application", 780, 230, 200, 70, parent="layer:application")

    d.box("data:raw", "Data Object", "Raw files (unchanged)", "application", 60, 360, 200, 60, parent="layer:application")
    d.box("fn:quality", "Application Function", "Quality checks, run on each load", "application", 300, 360, 200, 60, parent="layer:application")
    d.box("cmp:catalog", "Application Component", "Catalog and lineage (OpenMetadata)", "application", 540, 360, 200, 60, parent="layer:application")
    d.box("data:c360", "Data Object", "Customer 360 table", "application", 780, 360, 200, 60, parent="layer:application")

    # Access and consumers
    d.box("svc:access", "Application Service", "Access layer: roles, masking, AI gate", "application", 1040, 230, 240, 70, rounded=True, parent="layer:application")
    d.box("cmp:ai-reader", "Application Component", "AI reader: certified products only", "application", 1040, 100, 240, 70, parent="layer:application")
    d.box("cmp:storefront", "Application Component", "Storefront: labels, freshness, owner", "application", 1040, 360, 240, 60, parent="layer:application")

    # Technology
    d.box("tech:vm", "Node", "Virtual machine (any cloud or on premises)", "technology", 60, 510, 200, 70, parent="layer:technology")
    d.box("tech:airflow", "System Software", "Airflow orchestrator", "technology", 300, 510, 200, 70, parent="layer:technology")
    d.box("tech:postgres", "System Software", "PostgreSQL (serving copy)", "technology", 540, 510, 200, 70, parent="layer:technology")

    # Flows from sources into the pipeline
    d.relate("flow", "src:lending", "fn:land", d.bottom("src:lending"), d.top("fn:land"))
    d.relate("flow", "src:deposits", "fn:land", d.bottom("src:deposits", 330), d.top("fn:land", 200))
    d.relate("flow", "src:trade", "fn:land", d.bottom("src:trade", 580), d.top("fn:land", 240))
    d.relate("flow", "src:reference", "fn:land", d.bottom("src:reference", 800), d.top("fn:land", 260))

    d.relate("triggering", "fn:land", "fn:standardise", d.right("fn:land"), d.left("fn:standardise"))
    d.relate("triggering", "fn:standardise", "fn:match", d.right("fn:standardise"), d.left("fn:match"))
    d.relate("triggering", "fn:match", "fn:publish", d.right("fn:match"), d.left("fn:publish"))

    d.relate("access", "fn:land", "data:raw", d.bottom("fn:land"), d.top("data:raw"))
    d.relate("access", "fn:publish", "data:c360", d.bottom("fn:publish", 880), d.top("data:c360", 880))
    d.relate("flow", "fn:standardise", "fn:quality", d.bottom("fn:standardise", 400), d.top("fn:quality", 400))
    d.relate("flow", "fn:match", "cmp:catalog", d.bottom("fn:match", 640), d.top("cmp:catalog", 640), "OpenLineage events")
    d.relate("flow", "fn:quality", "cmp:catalog", d.right("fn:quality"), d.left("cmp:catalog"))

    d.relate("flow", "fn:publish", "svc:access", d.right("fn:publish"), d.left("svc:access"))
    d.relate("serving", "svc:access", "cmp:ai-reader", d.top("svc:access"), d.bottom("cmp:ai-reader"))
    d.relate("serving", "svc:access", "cmp:storefront", d.bottom("svc:access"), d.top("cmp:storefront"))

    d.relate("serving", "tech:postgres", "cmp:catalog", d.top("tech:postgres"), d.bottom("cmp:catalog"))
    d.relate("assignment", "tech:vm", "tech:airflow", d.right("tech:vm"), d.left("tech:airflow"))

    d.note("note:legend", "Simplified ArchiMate 3 notation. Flows are dashed; the lineage events go to the catalog.", 40, 670, 1100, 30)
    return d


def domain_map() -> Diagram:
    d = Diagram("doc-cdmp-domain-map", "Customer product: data domains feeding Client 360 (ArchiMate)", "Domain map")
    d.container("layer:business", "Business layer: data domains feeding Client 360", 40, 40, 1320, 750)

    domains = [
        ("dom:identity", "Client identity: one ID and legal identity", 100),
        ("dom:relationships", "Client relationships: groups and RM coverage", 180),
        ("dom:lending", "Lending and credit: balances, limits, arrears", 260),
        ("dom:deposits", "Deposits: balances and accounts", 340),
        ("dom:trade", "Trade and counterparties: exposure links", 420),
        ("dom:reference", "Reference and classification: codes, currencies, FX rates", 500),
    ]
    for ident, label, y in domains:
        d.box(ident, "Business Object", label, "business", 60, y, 280, 60, parent="layer:business")

    d.box("obj:client360", "Business Object", "Client 360: one profile per client (figures, labels, owners)", "business", 800, 240, 320, 110, parent="layer:business")
    d.box("obj:governance", "Business Object", "Governance metadata: certification, freshness, quality", "business", 800, 430, 320, 70, parent="layer:business")

    d.box("left:collateral", "Not in scope", "Collateral and guarantors (premature: enters at Stage 3)", "note", 60, 620, 280, 60, dashed=True, parent="layer:business")
    d.box("left:treasury", "Not in scope", "Treasury (not needed for this product)", "note", 60, 700, 280, 62, dashed=True, parent="layer:business")

    for ident, _, _ in domains:
        d.relate("aggregation", "obj:client360", ident, d.left("obj:client360"), d.right(ident))
    d.relate("influence", "obj:governance", "obj:client360", d.top("obj:governance"), d.bottom("obj:client360"), "certifies")

    d.note("note:legend", "Simplified ArchiMate 3 notation. A diamond marks the whole (Client 360) that holds its parts.", 40, 810, 1100, 30)
    return d


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("diagrams")
    out.mkdir(parents=True, exist_ok=True)
    figures = {
        "01-big-picture-archimate.code.txt": big_picture(),
        "02-customer-architecture-archimate.code.txt": customer_architecture(),
        "03-domain-map-archimate.code.txt": domain_map(),
    }
    for name, diagram in figures.items():
        (out / name).write_text(diagram.render(), encoding="utf-8")
        print(f"wrote {out / name}")


if __name__ == "__main__":
    main()
