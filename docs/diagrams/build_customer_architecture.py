#!/usr/bin/env python3
"""Write the plain-language customer data path (figure 02) as Sketchdraw diagram code.

Four steps run left to right: land, standardise, match, publish. The governance plane sits above
them and checks each step. The people who rely on the data sit at the top, the sources sit below
the steps, and hosting sits at the bottom. The picture is drawn for bankers and non-technical
readers: names and one plain line of explanation per box, no ArchiMate types.

The governance plane sets the rules and checks each step. It never builds or runs a product. The
prototype runs cloud-agnostic; GCP is the next step, and Collibra integration follows in Year 2.
Every fact in the boxes comes from document 02 (the Customer product data management and
governance needs paper).

Usage:
    python3 build_customer_architecture.py <output file>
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

# Solid arrows show data moving along the path. Dashed arrows show the governance plane's checks.
RELATION = {
    "flow": {"endMarker": "solid-arrow", "dash": "solid"},  # data moves to
    "influence": {"endMarker": "line-arrow", "dash": "dashed"},  # the check applies to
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

    def left(self, ident: str):
        return (0.0, 0.5)

    def right(self, ident: str):
        return (1.0, 0.5)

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
            "document " + json.dumps({"id": "doc-cdmp-customer-data-path", "title": title}, ensure_ascii=False, separators=(",", ":")),
            self._line("page", "page:1", {"name": "Customer data path"}),
        ]
        return "\n".join(head + self.containers + self.elements + self.connectors) + "\n"


def customer_data_path() -> Picture:
    p = Picture()
    w = 634  # the four columns together: from the first column's left edge to the last one's right edge
    cw = COL_W
    p.note("title", "The customer data path: four steps, checked by the governance plane", 16, 10, 740, 26, size=15, bold=True)

    # Band names sit in the left margin, clear of the connectors.
    p.container("c:people", "", 96, 46, 652, 138)
    p.container("c:governance", "", 96, 196, 652, 152)
    p.container("c:steps", "", 96, 358, 652, 142)
    p.container("c:sources", "", 96, 510, 652, 78)
    p.container("c:hosting", "", 96, 598, 652, 102)
    p.note("band:people", "Who relies on it", 12, 96, 80, 60, size=12, bold=True)
    p.note("band:governance", "Governance plane", 12, 252, 80, 60, size=12, bold=True)
    p.note("band:steps", "Four steps", 12, 400, 80, 60, size=12, bold=True)
    p.note("band:sources", "Sources", 12, 530, 80, 60, size=12, bold=True)
    p.note("band:hosting", "Where it runs", 12, 628, 80, 60, size=12, bold=True)

    # Who relies on it (top)
    p.box("pe:bankers", "Relationship managers and credit analysts\nOne Client 360 page, with a freshness label", "people", COL[0], 58, cw, 110)
    p.box("pe:executives", "Business executives\nKPIs from one agreed definition (not yet designed)", "people", COL[1], 58, cw, 110, dashed=True)
    p.box("pe:ai", "AI reader\nSees certified products only", "people", COL[2], 58, cw, 110)
    p.box("pe:risk", "Risk and audit\nA lineage trail for each figure, and an access log", "people", COL[3], 58, cw, 110)

    # Governance plane: rules and checks, one per step
    p.box("gv:contract", "Contract and lineage\nOne data contract per product, held in Git; a lineage event for every job", "governance", COL[0], 208, cw, 128)
    p.box("gv:quality", "Quality rules\nChecks run on every load: a failing check lowers the score, opens a steward ticket or blocks the load", "governance", COL[1], 208, cw, 128)
    p.box("gv:matching", "Matching rules\nFour passes, with thresholds set against the synthetic ground truth", "governance", COL[2], 208, cw, 128)
    p.box("gv:certify", "Certification and access\nCertified after a set number of passing loads; restricted fields stay masked", "governance", COL[3], 208, cw, 128)

    # Four steps
    p.box("st:land", "1. Land\nA loader fills the landing table from each source file and emits a lineage event", "datanode", COL[0], 370, cw, 118)
    p.box("st:standard", "2. Standardise\nClean names and codes so the sources compare; each amount keeps its source currency", "datanode", COL[1], 370, cw, 118)
    p.box("st:match", "3. Match\nFour passes link records to one Golden Customer ID. Doubtful matches go to a steward.", "datanode", COL[2], 370, cw, 118)
    p.box("st:publish", "4. Publish\nBuild the Client 360 view. Totals must reconcile to the sources.", "datanode", COL[3], 370, cw, 118)

    # Sources (feed the first step)
    p.box("src:all", "Three internal systems and one reference extract (synthetic in the trial)\nLending, deposit and trade systems; the reference extract holds legal name, country, LEI and registration number.", "source", COL[0], 520, w, 58)

    # Where it runs
    p.box("ho:prototype", "Prototype (now)\nCloud-agnostic, on synthetic data", "source", COL[0], 608, cw, 84)
    p.box("ho:gcp", "GCP (next step)\nMoved once the prototype succeeds", "source", COL[1], 608, cw, 84)
    p.box("ho:collibra", "Collibra (Year 2)\nWorks alongside the platform once the business is comfortable on GCP", "source", COL[2], 608, cw, 84, dashed=True)
    p.box("ho:production", "Production platform\nNot yet decided", "source", COL[3], 608, cw, 84, dashed=True)

    p.note("note:legend", "Solid arrows show data moving along the path. Dashed arrows show the governance plane's checks on each step. The governance plane sets the rules and checks each step; it never runs a product. Dashed box: planned, not yet decided or built.", 16, 712, 740, 46)

    # The governance plane checks each step
    p.relate("influence", "gv:contract", "st:land", p.bottom("gv:contract"), p.top("st:land"))
    p.relate("influence", "gv:quality", "st:standard", p.bottom("gv:quality"), p.top("st:standard"))
    p.relate("influence", "gv:matching", "st:match", p.bottom("gv:matching"), p.top("st:match"))
    p.relate("influence", "gv:certify", "st:publish", p.bottom("gv:certify"), p.top("st:publish"))

    # Data moves through the four steps
    p.relate("flow", "st:land", "st:standard", p.right("st:land"), p.left("st:standard"))
    p.relate("flow", "st:standard", "st:match", p.right("st:standard"), p.left("st:match"))
    p.relate("flow", "st:match", "st:publish", p.right("st:match"), p.left("st:publish"))

    # Sources feed the first step
    p.relate("flow", "src:all", "st:land", p.top("src:all", CENTRE[0]), p.bottom("st:land", CENTRE[0]))

    # Hosting: the prototype moves to GCP once it succeeds. Collibra works alongside the platform, and
    # migration to production is not decided, so those two boxes carry no arrow.
    p.relate("flow", "ho:prototype", "ho:gcp", p.right("ho:prototype"), p.left("ho:gcp"))
    return p


def main() -> None:
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    picture = customer_data_path()
    Path(sys.argv[1]).write_text(picture.render("Customer data path: four steps, checked by the governance plane"), encoding="utf-8")
    print(f"wrote {sys.argv[1]}")


if __name__ == "__main__":
    main()
