#!/usr/bin/env python3
"""Write the plain-language summary picture for the design paper as Sketchdraw diagram code.

The picture sits in the paper's "What the platform is" section, so it is drawn for bankers and
non-technical readers: names and one plain line of explanation per box, no ArchiMate types.

The platform is the governance plane over the data node. It holds the metadata, lineage, quality,
policy and governance routines, and it never designs, builds or runs the products. The product
teams build and run their own products on the data node. The picture is 760 units wide, the width
the paper's text column shows at a readable size.

Usage:
    python3 build_summary_picture.py <output file>
"""

import json
import sys
from pathlib import Path

BAND = {
    "people": ("#E8F0FE", "#3B6FD1"),
    "governance": ("#E6F7EF", "#2E8B57"),
    "datanode": ("#FFF1E0", "#C77700"),
    "source": ("#F1F1F1", "#6B7280"),
}

RELATION = {
    "serving": {"endMarker": "line-arrow", "dash": "solid"},  # reads from
    "flow": {"endMarker": "solid-arrow", "dash": "dashed"},  # data moves to
    "influence": {"endMarker": "line-arrow", "dash": "dashed"},  # applies to
}

COL = [106, 268, 430, 592]  # four columns, 148 wide, after a left margin for the band names
COL_W = 148
CENTRE = [180, 342, 504, 666]


class Picture:
    def __init__(self):
        self.geo: dict[str, tuple[float, float, float, float]] = {}
        self.containers: list[str] = []
        self.elements: list[str] = []
        self.connectors: list[str] = []

    @staticmethod
    def _line(keyword: str, ident: str, obj: dict) -> str:
        return f'{keyword} "{ident}" ' + json.dumps(obj, ensure_ascii=False, separators=(",", ":"))

    def container(self, ident: str, label: str, x: float, y: float, w: float, h: float):
        obj = {
            "x": x,
            "y": y,
            "width": w,
            "height": h,
            "text": label,
            "style": {"fill": "#FFFFFF", "stroke": "#9CA3AF", "strokeWidth": 1.2, "fontSize": 13,
                      "textAlign": "left", "verticalAlign": "top", "textColor": "#374151"},
        }
        self.geo[ident] = (x, y, w, h)
        self.containers.append(self._line("container", ident, obj))

    def box(self, ident: str, text: str, band: str, x: float, y: float, w: float, h: float, dashed: bool = False):
        fill, stroke = BAND[band]
        style = {"fill": fill, "stroke": stroke, "strokeWidth": 1.5, "fontSize": 12,
                 "textAlign": "center", "verticalAlign": "middle", "textColor": "#111827"}
        if dashed:
            style.update({"fill": "#F3F4F6", "stroke": "#6B7280", "strokeDash": "dashed", "textColor": "#4B5563"})
        obj = {"x": x, "y": y, "width": w, "height": h, "text": text, "style": style}
        self.geo[ident] = (x, y, w, h)
        self.elements.append(self._line("rectangle", ident, obj))

    def note(self, ident: str, text: str, x: float, y: float, w: float, h: float, size: float = 11.5, bold: bool = False):
        style = {"fontSize": size, "textAlign": "left", "verticalAlign": "top", "textColor": "#6B7280"}
        if bold:
            style.update({"fontSize": size, "fontWeight": "bold", "textColor": "#111827"})
        obj = {"x": x, "y": y, "width": w, "height": h, "text": text, "style": style}
        self.geo[ident] = (x, y, w, h)
        self.elements.append(self._line("text", ident, obj))

    def _rel_x(self, ident: str, x: float | None) -> float:
        ex, _, ew, _ = self.geo[ident]
        return 0.5 if x is None else (x - ex) / ew

    def top(self, ident: str, x: float | None = None):
        return (self._rel_x(ident, x), 0.0)

    def bottom(self, ident: str, x: float | None = None):
        return (self._rel_x(ident, x), 1.0)

    def relate(self, kind: str, src: str, dst: str, a, b):
        sx, sy, sw, sh = self.geo[src]
        dx, dy, dw, dh = self.geo[dst]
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
            "endMarker": rel["endMarker"],
        }
        self.connectors.append(self._line("connector", f"{kind}:{src}.to.{dst}", obj))

    def render(self, title: str) -> str:
        head = [
            "sketchdraw 2",
            "document " + json.dumps({"id": "doc-cdmp-summary-picture", "title": title}, ensure_ascii=False, separators=(",", ":")),
            self._line("page", "page:1", {"name": "Summary"}),
        ]
        return "\n".join(head + self.containers + self.elements + self.connectors) + "\n"


def summary_picture() -> Picture:
    p = Picture()
    w, cw = 634, COL_W
    p.note("title", "The governance plane watches over the data node; people rely on certified data", 16, 10, 740, 26, size=15, bold=True)

    # Band names sit in the left margin, clear of the connectors.
    p.container("c:people", "", 96, 52, 652, 134)
    p.container("c:governance", "", 96, 198, 652, 222)
    p.container("c:datanode", "", 96, 432, 652, 136)
    p.container("c:sources", "", 96, 580, 652, 148)
    p.note("band:people", "Who relies on it", 12, 92, 80, 60, size=12, bold=True)
    p.note("band:governance", "Governance plane", 12, 250, 80, 60, size=12, bold=True)
    p.note("band:datanode", "Data node", 12, 466, 80, 60, size=12, bold=True)
    p.note("band:sources", "Sources and hosting", 12, 600, 80, 60, size=12, bold=True)

    # Who relies on it
    p.box("pl:bankers", "Bankers and relationship managers\nOne Client 360 page, with an owner and a freshness label", "people", COL[0], 64, cw, 112)
    p.box("pl:executives", "Business executives\nKPIs from one agreed definition, with a trust score", "people", COL[1], 64, cw, 112)
    p.box("pl:ai", "AI tools\nRead certified data only, through the policy gate", "people", COL[2], 64, cw, 112)
    p.box("pl:risk", "Risk, audit and compliance\nA lineage trail for each figure, and who accessed it", "people", COL[3], 64, cw, 112)

    # Governance plane: metadata, lineage, policy and routines. It never builds or runs products.
    p.box("gp:catalog", "Metadata catalogue\nOwners, meaning of each field, freshness and glossary; OpenMetadata in the trial", "governance", COL[0], 210, cw, 112)
    p.box("gp:kpi", "KPI definitions (not yet designed)\nDecision 26: who approves them", "governance", COL[1], 210, cw, 112, dashed=True)
    p.box("gp:gate", "Access policy and AI gate\nWho may see what. Sensitive fields are masked.", "governance", COL[2], 210, cw, 112)
    p.box("gp:lineage", "Lineage\nThe trail from source to report, for each figure", "governance", COL[3], 210, cw, 112)
    p.box("gp:registry", "Quality, certification and governance routines\nChecks each contract and each data load. Only a product that passes is marked CERTIFIED. Stewards propose terms, approvers sign them off, and a log records each change.", "governance", COL[0], 338, w, 76)

    # Data node: the products, built and run by their owners
    p.box("dn:customer", "Customer product (trial)\nBuilt and run by its owners. Publishes a data contract.", "datanode", COL[0], 444, cw, 112)
    p.box("dn:lending", "Lending product\nSquad-owned. Publishes a data contract.", "datanode", COL[1], 444, cw, 112)
    p.box("dn:deposits", "Deposits product\nSquad-owned. Publishes a data contract.", "datanode", COL[2], 444, cw, 112)
    p.box("dn:treasury", "Treasury product\nSquad-owned. Publishes a data contract.", "datanode", COL[3], 444, cw, 112)

    # Sources and hosting
    p.box("src:core", "Core systems and legacy products\nLending, deposits and trade systems, and existing data assets. The data node reads them; it does not replace them.", "source", COL[0], 592, w, 60)
    p.box("host:gcp", "Trial hosting on Google Cloud\nHolds the shared store of certified data (PostgreSQL). Production moves to bank premises after the trial.", "source", COL[0], 660, w, 56)

    p.note("note:legend", "The governance plane sets rules and checks products; it never builds or runs them. Product teams build and run their own products. Dashed box: not yet designed. Which products join the trial is decision 4 in Annex J. The architecture view, with the master data hub, is in the ArchiMate figure.", 16, 744, 740, 52)

    # Relationships
    p.relate("serving", "gp:catalog", "pl:bankers", p.top("gp:catalog"), p.bottom("pl:bankers"))
    p.relate("influence", "gp:kpi", "pl:executives", p.top("gp:kpi"), p.bottom("pl:executives"))
    p.relate("serving", "gp:gate", "pl:ai", p.top("gp:gate"), p.bottom("pl:ai"))
    p.relate("serving", "gp:lineage", "pl:risk", p.top("gp:lineage"), p.bottom("pl:risk"))

    for i, pr in enumerate(["dn:customer", "dn:lending", "dn:deposits", "dn:treasury"]):
        p.relate("flow", pr, "gp:registry", p.top(pr, CENTRE[i]), p.bottom("gp:registry", CENTRE[i]))
        p.relate("flow", "src:core", pr, p.top("src:core", CENTRE[i]), p.bottom(pr, CENTRE[i]))

    p.relate("serving", "gp:registry", "gp:catalog", p.top("gp:registry", CENTRE[0]), p.bottom("gp:catalog"))
    return p


def main() -> None:
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    picture = summary_picture()
    Path(sys.argv[1]).write_text(picture.render("Commercial Data Management Platform: summary picture"), encoding="utf-8")
    print(f"wrote {sys.argv[1]}")


if __name__ == "__main__":
    main()
