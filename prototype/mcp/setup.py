"""Prepare the governance MCP server. Safe to run again.

1. Writes .env with random passwords, if there is none.
2. Creates a database user in the approval portal that can only read the status
   of glossary terms, concepts, relations and rules,
   the flows between systems, the results of the quality checks and what the
   source scan counted.

The portal must be running (see ../workflow/README.md).
"""

import secrets
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV = HERE / ".env"
NAMES = ("MCP_DB_PASSWORD", "WEBUI_DB_PASSWORD", "WEBUI_SECRET_KEY",
         "WEBUI_ADMIN_PASSWORD")

GRANTS = """
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'gov_mcp') THEN
    CREATE ROLE gov_mcp LOGIN;
  END IF;
END $$;
ALTER ROLE gov_mcp PASSWORD '{password}';
ALTER ROLE gov_mcp SET default_transaction_read_only = on;
GRANT SELECT (id, name, definition, owner, status, open_question)
  ON terms TO gov_mcp;
GRANT SELECT (term_id, state) ON proposals TO gov_mcp;
GRANT SELECT (id, statement, approved, state, open_question, owner, element,
              approved_element, flow, approved_flow) ON items TO gov_mcp;
GRANT SELECT ON source_scans TO gov_mcp;
GRANT SELECT ON check_results TO gov_mcp;
"""


def read_env():
    if not ENV.exists():
        ENV.touch(mode=0o600)
        ENV.write_text("".join(f"{n}={secrets.token_hex(16)}\n" for n in NAMES))
        print("Wrote .env with new random passwords.")
    pairs = (line.split("=", 1) for line in ENV.read_text().splitlines() if "=" in line)
    return dict(pairs)


def main():
    env = read_env()
    # psql runs inside the portal's database container, so no owner password
    # is needed here. The SQL goes on standard input, not the command line.
    result = subprocess.run(
        ["docker", "compose", "-f", str(HERE.parent / "workflow" / "docker-compose.yml"),
         "exec", "-T", "db", "psql", "-q", "-v", "ON_ERROR_STOP=1",
         "-U", "workflow_owner", "-d", "workflow"],
        input=GRANTS.format(password=env["MCP_DB_PASSWORD"]),
        text=True, capture_output=True)
    if result.returncode:
        print("Could not create the read-only user. Is the portal running?")
        print(result.stderr.strip())
        return 1
    print("The portal has a read-only user for the MCP server.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
