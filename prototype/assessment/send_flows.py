"""Send the flows in the source register to the portal for review.

  python send_flows.py

A new or changed flow arrives as a draft. What an owner approved stays until the
change is approved. Needs prototype/workflow/.env loaded (see README.md).
"""

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for folder in ("workflow", "model"):
    sys.path.insert(0, str(HERE.parent / folder))

import lineage

REGISTER = HERE / "sources.yaml"
CONTRACT = HERE.parent / "contract" / "customer.odcs.yaml"


def main():
    import manage

    os.environ.setdefault("DB_PORT", "5434")  # the portal
    systems, feeds, _ = lineage.read(REGISTER, CONTRACT)
    with manage.owner_connection() as conn:
        added, redrafted = manage.sync_items(
            conn, lineage.drafts(systems, feeds), keep_submitted=True,
            by="source-register")
    print(f"{len(feeds)} flows in the register: {len(added)} new drafts,"
          f" {len(redrafted)} changed.")


if __name__ == "__main__":
    main()
