# Commercial Data Management Platform: design record

These files are Markdown copies of the design documents kept in Claude Docs, exported on 17 December 2026. The live Docs stay the working copy. When a Doc changes, export it again and replace the matching file here.

| File | Document | Revision | Live link |
| --- | --- | --- | --- |
| `01-commercial-data-management-platform-design.md` | Commercial Data Management Platform: design for discussion | rev 47 (governance plane; summary first, detail in annexes) | https://claude.ai/artifact/RWyeVyojAhEVfTdPW7VNj3 |
| `02-customer-product-technical-design.md` | Customer product: what data management and governance needs from it | rev 24 | https://claude.ai/artifact/PTeogYJf3fFcmceEFMhioo |
| `03-customer-product-domains-and-cdes.md` | Customer product: data domains and critical data elements | rev 23 | https://claude.ai/artifact/Jr1pd5MVhiZHENhvd4FHvp |
| `04-solution-architecture.md` | Solution architecture: prototype trial, components, interfaces, decisions | draft 1, for review (not frozen) | not yet in Claude Docs |
| `05-information-and-semantic-model-tasks.md` | Information and semantic model tasks IM-1 to IM-5 and SM-1 to SM-6, rebuilt from documents 01 to 04 | draft 1, proposed (not frozen) | not yet in Claude Docs |
| `06-customer-information-model.md` | Customer product information model: entities, keys, source fields and open decisions | draft 1, proposed (not frozen) | https://claude.ai/artifact/N4JL1YKP6XenBXazBd2ZyZ |

## Figures

The Markdown exports do not carry the interactive diagrams, so the PNG files in `figures/` stand in for them.

- `figures/01-big-picture.png`: the governance plane over the data node (document 01, section 1).
- `figures/02-customer-architecture.png`: the Customer product data path in four steps (land, standardise, match, publish), checked by the governance plane. Redrawn in sketchdraw.io from `diagrams/build_customer_architecture.py`; document 02 does not embed it.
- `figures/03-customer-domain-map.png`: the six domains that feed Client 360 (document 03).

ArchiMate versions of the same three figures are in `figures/*-archimate.png`, with the diagram source in `diagrams/`. The plain versions are for business readers; the ArchiMate versions are for the architecture review. See `diagrams/README.md` for the notation, its limits and how to re-render.

## Status

Everything here is for discussion. The Stage 1 design freeze is open: 26 decisions are listed in the freeze checklist (Annex J) in document 01, and items 8 and 9 are confirmed. Verdicts on Collibra and Auto Ontology are as of 17 December 2026. Collibra's roadmap, licence and the Protect support for PostgreSQL are not yet confirmed.
