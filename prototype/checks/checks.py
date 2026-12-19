"""Checks for the BCBS 239 rules that a program can pass or fail.

Each check is a pure function of what was read, and returns (outcome, detail).
Outcomes are "pass", "fail" or "not run". A check never passes on something it
could not test. Details hold counts and totals, never client rows.

written_for is the fingerprint of the rule wording the check was written
against. If the approved wording changes, the check does not count until
someone has looked at it again and updated the fingerprint.
"""

import hashlib

ID_COLUMNS = {"reference": "reference_id", "lending": "lending_id",
              "deposits": "account_id", "trade": "trade_id"}
NO_SOURCES = ("not run", "The source files of this load were not found, so there"
                         " is nothing to compare with.")
OTHER_LOAD = ("not run", "The source files are not the ones this load was made"
                         " from.")


def fingerprint(wording):
    return hashlib.sha256(wording.encode("utf-8")).hexdigest()[:12]


def _money(minor_units):
    return f"{minor_units // 100:,}.{minor_units % 100:02d}"


def _many(number, word):
    return f"{number} {word}" + ("" if number == 1 else "s")


def _published(contract):
    return {f"{table['name']}.{field['name']}": field
            for table in contract["schema"] for field in table["properties"]}


def _terms_by_field(terms):
    found = {}
    for term in terms:
        for field in term["fields"]:
            found.setdefault(field, []).append(term)
    return found


def _records(sources):
    return {(source, row[column]): row
            for source, column in ID_COLUMNS.items() for row in sources[source]}


def _crosswalk(inputs):
    return {(r["source"], r["record_id"]): r for r in inputs["crosswalk"]}


# --- the checks ----------------------------------------------------------

def terms_approved(inputs):
    fields = _published(inputs["contract"])
    linked = _terms_by_field(inputs["terms"])
    none = [f for f in fields if f not in linked]
    several = [f for f in fields if len(linked.get(f, [])) > 1]
    unapproved = [f for f in fields
                  if len(linked.get(f, [])) == 1
                  and linked[f][0]["status"] != "approved"]
    good = len(fields) - len(none) - len(several) - len(unapproved)
    detail = (f"{good} of {len(fields)} published fields link to one approved"
              f" term. {len(none)} have no term, {len(unapproved)} link to a term"
              f" that is not approved, {len(several)} link to more than one.")
    return ("pass" if good == len(fields) else "fail"), detail


def exposure_reconciles(inputs):
    if inputs["sources"] is None:
        return NO_SOURCES
    crosswalk = _crosswalk(inputs)
    records = _records(inputs["sources"])
    if set(crosswalk) - set(records):
        return OTHER_LOAD
    source, published, listed, count = {}, {}, {}, {}
    for row in inputs["sources"]["lending"]:
        currency, amount = row["currency"], int(row["exposure_amount"])
        source[currency] = source.get(currency, 0) + amount
        link = crosswalk.get(("lending", row["lending_id"]))
        # listed as unmatched only if the record is there and says why
        if link and link["golden_id"] is None and link["match_reason"]:
            listed[currency] = listed.get(currency, 0) + amount
            count[currency] = count.get(currency, 0) + 1
    for row in inputs["client_360"]:
        published[row["currency"]] = (published.get(row["currency"], 0)
                                      + row["exposure_total"])
    parts, unexplained = [], False
    for currency in sorted(set(source) | set(published)):
        gap = (source.get(currency, 0) - published.get(currency, 0)
               - listed.get(currency, 0))
        unexplained = unexplained or gap != 0
        parts.append(
            f"{currency}: source {_money(source.get(currency, 0))}, published"
            f" {_money(published.get(currency, 0))}, listed as unmatched"
            f" {_money(listed.get(currency, 0))}"
            f" ({_many(count.get(currency, 0), 'record')}), unexplained"
            f" {'-' if gap < 0 else ''}{_money(abs(gap))}")
    return ("fail" if unexplained else "pass"), "; ".join(parts) + "."


def unmatched_recorded(inputs):
    if inputs["sources"] is None:
        return NO_SOURCES
    crosswalk = _crosswalk(inputs)
    records = _records(inputs["sources"])
    if set(crosswalk) - set(records):
        return OTHER_LOAD
    parts, bad = [], False
    for source in ID_COLUMNS:
        keys = [k for k in records if k[0] == source]
        dropped = sum(1 for k in keys if k not in crosswalk)
        unmatched = [crosswalk[k] for k in keys
                     if k in crosswalk and crosswalk[k]["golden_id"] is None]
        reasons = {}
        for row in unmatched:
            reason = row["match_reason"] or "no reason"
            reasons[reason] = reasons.get(reason, 0) + 1
        bad = bad or dropped or "no reason" in reasons
        text = f"{source}: {len(unmatched)} of {len(keys)} unmatched"
        if reasons:
            text += " (" + ", ".join(f"{k} {v}" for k, v in sorted(reasons.items())) + ")"
        if dropped:
            text += f", {dropped} missing from the load with no record"
        parts.append(text)
    return ("fail" if bad else "pass"), "; ".join(parts) + "."


def as_of_date_shown(inputs):
    if "exposure_as_of_date" not in inputs["tables"].get("client_360", []):
        return "fail", ("client_360 has no exposure_as_of_date column, so no total"
                        " shows its as-of date.")
    undated = sum(1 for r in inputs["client_360"] if not r["exposure_as_of_date"])
    if undated:
        return "fail", f"{_many(undated, 'total')} without an as-of date."
    return "not run", ("Every total has an as-of date, but arrival times are not"
                       " recorded, so lateness cannot be tested.")


def exposure_by_country_and_industry(inputs):
    tables = inputs["tables"]
    needed = [("golden_client", "country"), ("golden_client", "industry_code"),
              ("client_360", "exposure_as_of_date")]
    missing = [f"{t}.{c}" for t, c in needed if c not in tables.get(t, [])]
    if missing:
        return "fail", "The published data lacks " + ", ".join(missing) + "."
    unplaced = sum(1 for r in inputs["golden"]
                   if not r["country"] or not r["industry_code"])
    return (("fail", f"{_many(unplaced, 'client')} without a country or industry.")
            if unplaced else
            ("pass", f"All {len(inputs['golden'])} clients have both."))


def manual_matches_recorded(inputs):
    columns = inputs["tables"].get("match_decision")
    if columns is None:
        return "not run", ("The database has no match_decision table, so no manual"
                           " match is recorded or can be tested.")
    needed = ["decided_by", "decided_at", "rule_used", "reason"]
    missing = [c for c in needed if c not in columns]
    if missing:
        return "fail", "match_decision has no column for " + ", ".join(missing) + "."
    if not inputs["matches"]:
        return "not run", "No manual match has been made."
    short = sum(1 for r in inputs["matches"] if not all(r[c] for c in needed))
    return (("fail" if short else "pass"),
            f"{short} of {len(inputs['matches'])} decisions miss who, when, the"
            " criteria or the reason.")


def fields_classified(inputs):
    published = _published(inputs["contract"])
    linked = _terms_by_field(inputs["terms"])
    fields = [f"{e['name']}.{a['name']}"
              for e in inputs["model"]["entities"] for a in e["attributes"]]
    unclassified = [f for f in fields
                    if not published.get(f, {}).get("classification")]
    no_term = [f for f in fields if f not in linked]
    copies = [f for f in unclassified
              if any(published.get(other, {}).get("classification")
                     for term in linked.get(f, []) for other in term["fields"])]
    detail = (f"Of {len(fields)} fields, {len(unclassified)} have no"
              f" classification and {len(no_term)} have no term. {len(copies)} of"
              " the unclassified copy a classified field.")
    return ("fail" if unclassified or no_term else "pass"), detail


def tax_id_masked(inputs):
    return "not run", ("There is no masked view and no steward or audit role to"
                       " test with. The Tax ID is stored and readable in full.")


# rule ID: (function, written_for, what it tests, what it does not test)
CHECKS = {
    "B239-03": (terms_approved, "bba1be06fd14",
                "Each published field in the contract has one glossary term, and"
                " the portal shows it approved.",
                "Whether technical columns such as load_id should need a term."),
    "B239-05": (exposure_reconciles, "83bbd8552340",
                "Per currency, source lending equals published exposure plus the"
                " records listed as unmatched with a reason.",
                "Anything against accounting data. Whether an explained"
                " difference is acceptable."),
    "B239-09": (unmatched_recorded, "5eee292ab565",
                "Every source record is in the load, and every unmatched one has"
                " a reason, counted by source.",
                "Any limit. Amounts left out. Blank values in published fields."),
    "B239-12": (as_of_date_shown, "39946246bbeb",
                "Each published total carries an as-of date.",
                "Whether the files arrived by the agreed time."),
    "B239-13": (exposure_by_country_and_industry, "f1ecacb49363",
                "The columns needed to total exposure by country and industry at"
                " a date exist, and each client has both.",
                "Which industry code list is right."),
    "B239-14": (manual_matches_recorded, "d6477fb1f622",
                "Each manual match has who, when, the criteria and a reason.",
                "Whether the reason is a good one."),
    "B239-18": (fields_classified, "65395a8084f5",
                "Every field in the information model, published or not, has a"
                " classification and a glossary term.",
                "Whether each classification is the right one."),
    "B239-21": (tax_id_masked, "53f0f4d6272b",
                "Nothing yet.",
                "Masking of Tax ID and RESTRICTED-PRIVATE-VIP fields."),
}
