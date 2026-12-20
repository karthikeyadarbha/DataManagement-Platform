"""Governance MCP server: read-only tools over governance artefacts and documents."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

import portal_status
from governance import Governance
from library import DocumentSearch, FolderLibrary, ollama_embedder

PORT = 8765
HOSTS = [f"mcp:{PORT}", f"127.0.0.1:{PORT}", f"localhost:{PORT}"]
INSTRUCTIONS = (
    "Governance information about the bank's Customer data product: glossary"
    " terms, data fields, business concepts, open questions, and policy,"
    " standards, procedures, regulatory, legal and risk documents, and the data"
    " lineage between systems. Every item has a"
    " status; always tell the user the status, in the tool's words. Answer only"
    " from tool results. If a tool finds nothing, say the governance records do"
    " not have it, and add nothing from your own knowledge."
)


def build(governance, log_path, documents):
    server = MCPServer("governance", instructions=INSTRUCTIONS)

    def logged(tool, arguments, result):
        entry = {
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "tool": tool,
            "arguments": arguments,
            "found": result.get("found"),
        }
        with Path(log_path).open("a", encoding="utf-8") as log:
            log.write(json.dumps(entry) + "\n")
        return result

    @server.tool()
    def find_term(query: str) -> dict[str, Any]:
        """Look up a business term in the glossary: its definition, owner role
        and approval status. Use for 'what is X', 'is X approved' or 'who owns X'.
        query: the term's name, for example 'Exposure' or 'Legal name'."""
        return logged("find_term", {"query": query}, governance.find_term(query))

    @server.tool()
    def describe_field(field: str) -> dict[str, Any]:
        """Describe a database field: its business term, sensitivity
        classification and quality rule IDs.
        field: copy it exactly as the user wrote it, as table.column or a column
        name."""
        return logged("describe_field", {"field": field},
                      governance.describe_field(field))

    @server.tool()
    def get_concept(name: str) -> dict[str, Any]:
        """Show how a business concept relates to others: what kind of thing it
        is, its relations, its rules and whether it counts towards exposure.
        name: for example 'Personal loan', 'Holding' or 'Commercial client'."""
        return logged("get_concept", {"name": name}, governance.get_concept(name))

    @server.tool()
    def get_quality_rules(about: str = "") -> dict[str, Any]:
        """Show data quality and risk data rules drafted from BCBS 239, with
        each rule's approval status and owner role. Use for 'what rules apply
        to X' or 'is rule B239-05 approved'.
        about: a rule ID such as 'B239-05', a field such as
        'golden_client.tax_id', or empty for all rules."""
        return logged("get_quality_rules", {"about": about},
                      governance.get_quality_rules(about))

    @server.tool()
    def get_check_results(about: str = "") -> dict[str, Any]:
        """Show the last results of the data quality checks: which rules passed,
        failed or could not run. It runs nothing.
        about: 'failed', 'passed', a rule ID such as 'B239-05', or empty for
        all results."""
        return logged("get_check_results", {"about": about},
                      governance.get_check_results(about))

    @server.tool()
    def get_element_sources(element: str = "") -> dict[str, Any]:
        """Show which source systems hold a critical data element, and where
        there are gaps. Use for 'which systems hold X' or 'what has no source'.
        element: a name or ID such as 'Tax ID' or 'CDE-004', or empty for the
        whole gap report."""
        return logged("get_element_sources", {"element": element},
                      governance.get_element_sources(element))

    @server.tool()
    def get_lineage(about: str = "") -> dict[str, Any]:
        """Show data lineage: where data comes from and where it goes between
        systems, and whether each flow is approved. Use for 'what feeds X',
        'where does X come from', 'where does column Y go' or 'which systems
        send data to Z'.
        about: a published field such as 'client_360.exposure_total', a business
        term such as 'Exposure', a system such as 'Lending' or 'Client 360', a
        source column, or empty for all flows."""
        return logged("get_lineage", {"about": about}, governance.get_lineage(about))

    @server.tool()
    def what_is_affected(term: str) -> dict[str, Any]:
        """List the fields, quality rules, terms and concepts to check if the
        definition of a business term changes.
        term: the term's name, for example 'Exposure'."""
        return logged("what_is_affected", {"term": term},
                      governance.what_is_affected(term))

    @server.tool()
    def list_open_questions() -> dict[str, Any]:
        """List the questions not yet decided, who decides each, and which
        terms are waiting on them."""
        return logged("list_open_questions", {}, governance.list_open_questions())

    @server.tool()
    def search_documents(query: str) -> dict[str, Any]:
        """Search the policy, standards, procedures, regulatory, legal and risk documents and
        return passages. Use for what a document, regulation or policy says or
        requires.
        query: what to look for, in a few words."""
        return logged("search_documents", {"query": query}, documents.search(query))

    @server.tool()
    def list_documents() -> dict[str, Any]:
        """List the documents that can be searched, with version and status."""
        return logged("list_documents", {}, documents.listing())

    return server


def main():
    governance = Governance(portal_status.load, items=portal_status.load_items,
                            checks=portal_status.load_checks,
                            sources=portal_status.load_sources,
                            flows=portal_status.load_flows)
    documents = DocumentSearch(
        FolderLibrary(os.environ.get("DOCUMENTS_DIR", "/app/sharepoint")),
        ollama_embedder(os.environ.get("OLLAMA_URL", "http://host.docker.internal:11434"),
                        "nomic-embed-text"),
        os.environ.get("INDEX_DIR", "/index"))
    server = build(governance, os.environ.get("CALL_LOG", "/logs/calls.jsonl"), documents)
    server.run(
        "streamable-http",
        host="0.0.0.0",  # inside the container; published on 127.0.0.1 only
        port=PORT,
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            allowed_hosts=HOSTS,
            allowed_origins=[f"http://{host}" for host in HOSTS],
        ),
    )


if __name__ == "__main__":
    main()
