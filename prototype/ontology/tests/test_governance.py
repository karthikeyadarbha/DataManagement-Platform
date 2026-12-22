import copy
import sys
import unittest
from pathlib import Path

from rdflib import Graph

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import build_governance as bg


class GovernanceOntologyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = bg.load_inputs()
        cls.files, cls.results = bg.outputs(cls.data)

    def test_inputs_have_no_broken_references(self):
        self.assertEqual(bg.input_errors(self.data), [])

    def test_restriction_from_an_unknown_rule_is_reported(self):
        data = copy.deepcopy(self.data)
        data["concepts"]["rules"][0]["from"] = ["NOPE-99"]
        self.assertIn("NOPE-99", " ".join(bg.input_errors(data)))

    def test_field_with_a_tag_outside_the_five_is_reported(self):
        data = copy.deepcopy(self.data)
        data["contract"]["schema"][0]["properties"][0]["classification"] = "SECRET"
        self.assertIn("SECRET", " ".join(bg.input_errors(data)))

    def test_rule_without_an_owner_is_reported(self):
        data = copy.deepcopy(self.data)
        del data["owners"]["owners"]["rule:STD-01"]
        self.assertIn("rule STD-01: no owner", " ".join(bg.input_errors(data)))

    def test_turtle_files_parse(self):
        for name, content in self.files.items():
            if name.endswith(".ttl"):
                self.assertGreater(len(Graph().parse(data=content, format="turtle")), 0)

    def test_every_rule_of_both_registers_is_in_the_graph(self):
        ids = {r["id"] for r, *_ in bg.all_rules(self.data)}
        self.assertEqual(len(ids), len(self.data["bcbs"]["rules"]) + len(self.data["standards"]["rules"]))
        graph = Graph().parse(data=self.files["ownership-graph.ttl"], format="turtle")
        self.assertEqual(
            len(set(graph.subjects(None, bg.Namespace(
                self.data["concepts"]["namespace"]).QualityRule))), len(ids))

    def test_fields_without_a_term_match_the_glossary(self):
        bound = {name for t in self.data["glossary"]["terms"]
                 for name in t.get("fields", [])}
        published = {f"{t['name']}.{f['name']}" for t in self.data["contract"]["schema"]
                     for f in t["properties"]}
        self.assertEqual(len(self.results["no_term"]), len(published - bound))

    def test_five_tags_are_listed_even_when_unused(self):
        self.assertEqual(len(self.results["by_tag"]), 5)

    def test_every_feed_is_a_flow_and_every_column_a_mapping(self):
        feeds = self.data["sources"]["feeds"]
        self.assertEqual(len(self.results["flows"]), len(feeds))
        self.assertEqual(sum(int(r[1]) for r in self.results["uses"]),
                         sum(len(f["columns"]) for f in feeds))

    def test_fields_without_lineage_are_the_published_fields_nothing_feeds(self):
        fed = {c["into"] for f in self.data["sources"]["feeds"] for c in f["columns"]}
        published = {f"{t['name']}.{f['name']}" for t in self.data["contract"]["schema"]
                     for f in t["properties"]}
        self.assertEqual(len(self.results["no_lineage"]), len(published - fed))

    def test_a_dimension_outside_the_six_is_shown(self):
        extra = [r for r in self.results["dimensions"] if r[1] == "false"]
        self.assertEqual([r[0] for r in extra], ["Conformity"])
        self.assertEqual(len([r for r in self.results["dimensions"] if r[1] == "true"]), 6)

    def test_every_program_check_is_a_check_with_no_dimension(self):
        self.assertEqual(len(self.results["checks_no_dimension"]),
                         len(self.data["program_checks"]))

    def test_a_flow_into_an_unknown_field_is_reported(self):
        data = copy.deepcopy(self.data)
        data["sources"]["feeds"][0]["columns"][0]["into"] = "nowhere.nothing"
        self.assertIn("nowhere.nothing", " ".join(bg.input_errors(data)))

    def test_a_domain_serving_no_business_line_is_reported(self):
        data = copy.deepcopy(self.data)
        del data["concepts"]["domain_lines"]["lending"]
        self.assertIn("domain lending: serves no business line",
                      " ".join(bg.input_errors(data)))

    def test_concepts_with_no_instances_are_the_ones_nothing_records(self):
        held = bg.held_concepts(bg.build_graphs(self.data)[1],
                                self.data["concepts"]["namespace"])
        empty = {c["id"] for c in self.data["concepts"]["concepts"]} - held
        self.assertEqual(empty, {"DQIncident", "PolicyException", "Consumer", "LoadRun", "ApprovalDecision"})

    def test_every_mapping_starts_at_a_source_column_of_its_sending_system(self):
        columns = sum(len(f["columns"]) for f in self.data["sources"]["feeds"])
        graph = Graph().parse(data=self.files["lineage-graph.ttl"], format="turtle")
        G = bg.Namespace(self.data["concepts"]["namespace"])
        self.assertEqual(len(set(graph.subjects(G.fromColumn, None))), columns)

    def test_coverage_names_only_real_rules(self):
        data = copy.deepcopy(self.data)
        data["concepts"]["coverage"][0]["rules"] = ["LIN-99"]
        self.assertIn("LIN-99", " ".join(bg.input_errors(data)))

    def test_each_area_is_its_own_graph(self):
        for area in ("ownership", "metadata", "lineage", "quality"):
            for kind in ("ontology.ttl", "graph.ttl", "html"):
                self.assertIn(f"{area}-{kind}" if kind != "html" else f"{area}.html",
                              self.files)

    def test_lineage_graph_holds_no_glossary_terms_and_ownership_holds_no_flows(self):
        G = bg.Namespace(self.data["concepts"]["namespace"])
        lineage = Graph().parse(data=self.files["lineage-graph.ttl"], format="turtle")
        ownership = Graph().parse(data=self.files["ownership-graph.ttl"], format="turtle")
        self.assertEqual(list(lineage.subjects(bg.RDF.type, G.BusinessTerm)), [])
        self.assertEqual(list(ownership.subjects(bg.RDF.type, G.DataFlow)), [])
        self.assertGreater(len(list(lineage.subjects(bg.RDF.type, G.DataFlow))), 0)

    def test_the_four_graphs_together_hold_every_rule(self):
        G = bg.Namespace(self.data["concepts"]["namespace"])
        ownership = Graph().parse(data=self.files["ownership-graph.ttl"], format="turtle")
        ids = {r["id"] for r, *_ in bg.all_rules(self.data)}
        self.assertEqual(len(set(ownership.subjects(bg.RDF.type, G.QualityRule))), len(ids))

    def test_every_table_and_field_of_the_contract_is_technical_metadata(self):
        tables = self.data["contract"]["schema"]
        self.assertEqual(len(self.results["tables"]), len(tables))
        self.assertEqual(sum(int(r[2]) for r in self.results["tables"]),
                         sum(len(t["properties"]) for t in tables))

    def test_the_metadata_graph_holds_business_technical_and_operational_kinds(self):
        kinds = {c["kind"] for c in self.data["concepts"]["concepts"]
                 if "metadata" in c["positions"] and c.get("kind")}
        self.assertEqual(kinds, {"business", "technical", "operational"})

    def test_a_service_level_comes_from_the_contract(self):
        sla = self.data["contract"]["slaProperties"]
        self.assertEqual(len(self.results["service_levels"]), len(sla))

    def test_trace_of_a_fed_field_names_its_source_and_owners(self):
        ontology, facts = bg.build_graphs(self.data)
        found, consumers = bg.traces(ontology + facts, self.data["concepts"]["namespace"])
        trace = found["client_360.exposure_total"]
        self.assertEqual(len(trace["mappings"]), 1)
        mapping = trace["mappings"][0]
        self.assertEqual(mapping[0], "lending.exposure_amount")
        self.assertEqual(mapping[1], "calculated")
        self.assertEqual(mapping[6], "Head of Commercial Lending")
        self.assertEqual(consumers, 0)
        rows = dict((v[0], v[1]) for v in bg.verdicts(trace, consumers))
        self.assertTrue(rows["Flow evidence"].startswith("declared"))
        self.assertEqual(rows["Sending and receiving systems have an owner role"], "yes")

    def test_trace_of_an_unfed_field_says_there_is_no_lineage(self):
        ontology, facts = bg.build_graphs(self.data)
        found, consumers = bg.traces(ontology + facts, self.data["concepts"]["namespace"])
        trace = found["client_360.load_id"]
        self.assertEqual(trace["mappings"], [])
        self.assertIn("NO", bg.verdicts(trace, consumers)[0][1])

    def test_every_published_field_has_a_trace_card(self):
        published = [f"{t['name']}.{f['name']}" for t in self.data["contract"]["schema"]
                     for f in t["properties"]]
        page = self.files["lineage-trace.html"]
        for name in published:
            self.assertIn(f'data-field="{name}"', page)

    def matrix_cell(self, field, dimension):
        row = next(r for r in self.results["matrix"]["rows"] if r["field"] == field)
        return row["dims"][dimension]

    def test_every_published_attribute_is_a_row_of_the_quality_matrix(self):
        published = [f"{t['name']}.{f['name']}" for t in self.data["contract"]["schema"]
                     for f in t["properties"]]
        rows = [r["field"] for r in self.results["matrix"]["rows"]]
        self.assertEqual(rows, published)
        self.assertEqual(self.results["matrix"]["dimensions"],
                         [d.lower() for d in self.data["concepts"]["dimensions"]])

    def test_a_register_cde_is_asked_for_completeness_by_art_01_and_sop_21(self):
        cell = self.matrix_cell("golden_client.lei", "completeness")
        self.assertEqual(cell["rules"], {"SOP-21": "P1"})
        cell = self.matrix_cell("golden_client.golden_id", "completeness")
        self.assertEqual(cell["rules"], {"ART-01": "BLOCKER", "SOP-21": "P1"})

    def test_an_expectation_with_a_check_on_that_attribute_is_tested(self):
        cell = self.matrix_cell("golden_client.tax_id", "completeness")
        self.assertEqual(cell["state"], "tested")
        self.assertIn("CUS-CMP-01", cell["tests"])
        self.assertIn("B239-09 (program)", cell["tests"])

    def test_a_table_level_check_does_not_count_as_testing_an_attribute(self):
        cell = self.matrix_cell("golden_client.status", "validity")
        self.assertEqual(cell["state"], "asked")
        self.assertEqual(cell["tests"], [])
        self.assertEqual(cell["table"], ["CUS-VAL-01"])

    def test_a_check_no_document_asks_for_is_shown_as_tested_not_asked(self):
        self.assertEqual(self.matrix_cell("golden_client.country", "consistency")["state"], "extra")

    def test_the_whole_product_rule_is_not_counted_against_an_attribute(self):
        self.assertIn("ART-02", [r[0] for r in self.results["matrix"]["product"]])
        for row in self.results["matrix"]["rows"]:
            for cell in row["dims"].values():
                self.assertNotIn("ART-02", cell["rules"])

    def test_scope_resolution_follows_the_keys(self):
        facts = bg.field_facts(self.data["contract"])
        cde = bg.resolve_scope({"cde": "register"}, facts)
        self.assertIn("golden_client.lei", cde)
        self.assertNotIn("golden_client.status", cde)
        self.assertEqual(bg.resolve_scope({"fields": ["golden_client.lei"]}, facts),
                         ["golden_client.lei"])
        self.assertTrue(all(n.endswith(".load_time")
                            for n in bg.resolve_scope({"suffix": [".load_time"]}, facts)))

    def test_a_quality_scope_naming_no_attribute_is_reported(self):
        data = copy.deepcopy(self.data)
        rule = next(r for r in data["standards"]["rules"] if r["id"] == "ART-04")
        rule["quality"]["scope"] = {"fields": ["golden_client.nope"]}
        self.assertIn("golden_client.nope", " ".join(bg.input_errors(data)))

    def test_a_quality_dimension_outside_the_six_is_reported(self):
        data = copy.deepcopy(self.data)
        rule = next(r for r in data["standards"]["rules"] if r["id"] == "ART-04")
        rule["quality"]["dimension"] = "conformity"
        self.assertIn("not one of the six", " ".join(bg.input_errors(data)))

    def test_the_graph_and_the_portal_module_agree_on_every_cell(self):
        import quality_coverage as q
        self.assertEqual(self.data["concepts"]["dimension_aliases"], q.DIMENSION_ALIASES)
        found = q.build(self.data["contract"], q.read_rules(bg.RULES),
                        self.data["program_checks"], q.DIMENSION_ALIASES)
        theirs = {r["field"]: r["cells"] for t in found["tables"] for r in t["rows"]}
        for row in self.results["matrix"]["rows"]:
            for dim, cell in row["dims"].items():
                other = theirs[row["field"]][dim]
                self.assertEqual((cell["state"], cell["rules"], cell["tests"], cell["table"]),
                                 (other["state"], other["rules"], other["tests"], other["table"]),
                                 (row["field"], dim))

    def test_every_trace_card_has_a_quality_section(self):
        page = self.files["lineage-trace.html"]
        self.assertEqual(page.count("Quality expected of this attribute"),
                         len(self.results["matrix"]["rows"]))

    def test_generated_files_are_current(self):
        for name, content in self.files.items():
            path = bg.OUT / name
            self.assertTrue(path.exists(), name)
            self.assertEqual(path.read_text(encoding="utf-8"), content, name)


if __name__ == "__main__":
    unittest.main()
