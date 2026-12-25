"""Synthetic source generator for the local spike.

All data is synthetic: names, Tax IDs and other identifiers are invented.
The default parameters are placeholders until trial volumes are decided.
Linking a personal loan to its commercial client by Tax ID is a placeholder
assumption (decision D17) that the data owners still have to confirm.

The same seed and parameters give byte-identical files. The order of the
random draws is part of the dataset: changing it makes a new dataset.
"""

import argparse
import csv
import json
import random
from pathlib import Path

COUNTRIES = ["GB", "US", "DE", "FR", "NL"]
CURRENCIES = ["GBP", "USD", "EUR"]
DIGITS = "0123456789"
ALPHANUMERIC = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

# Invented name parts.
NAME_STARTS = [
    "Al", "Bel", "Cor", "Dan", "El", "Far", "Gal", "Hal", "Ist", "Jor",
    "Kel", "Lum", "Mar", "Nor", "Or", "Pel", "Quor", "Ros", "Tor", "Vel",
]
NAME_MIDDLES = ["a", "e", "i", "o", "u", "an", "en", "in", "on", "ar"]
NAME_ENDS = [
    "bry", "dale", "dex", "field", "gate", "holm", "lan", "mark", "mere", "mont",
    "nex", "port", "rick", "stead", "stone", "tek", "vale", "ven", "wick", "worth",
]
TRADES = [
    "Agriculture", "Capital", "Components", "Energy", "Engineering", "Foods",
    "Holdings", "Logistics", "Marine", "Materials", "Partners", "Systems",
    "Textiles", "Trading",
]
# Short legal form to long form, used to make name variants.
SUFFIXES = {
    "Ltd": "Limited",
    "Inc": "Incorporated",
    "Corp": "Corporation",
    "Co": "Company",
}

REFERENCE_HEADER = [
    "reference_id", "legal_name", "country", "lei", "registration_number", "tax_id",
]
LENDING_HEADER = [
    "lending_id", "borrower_name", "tax_id", "country", "exposure_amount",
    "currency", "product_type", "person_id",
]
DEPOSITS_HEADER = [
    "account_id", "account_name", "tax_id", "country", "balance_amount", "currency",
]
TRADE_HEADER = ["trade_id", "counterparty_name", "country"]


def _random_text(rng, alphabet, length):
    return "".join(rng.choice(alphabet) for _ in range(length))


def _unique(used, make):
    """Draw from make() until the value is new, then remember it."""
    value = make()
    while value in used:
        value = make()
    used.add(value)
    return value


def with_lei_check_digits(body):
    """An 18-character body plus the two ISO 17442 check digits (ISO 7064 mod 97-10)."""
    digits = "".join(str(int(character, 36)) for character in body + "00")
    return body + f"{98 - int(digits) % 97:02d}"


def is_valid_lei(lei):
    return (len(lei) == 20 and lei.isalnum() and lei == lei.upper()
            and int("".join(str(int(c, 36)) for c in lei)) % 97 == 1)


# Every fifth client holds no LEI: the contract says "where the client holds one".
NO_LEI_EVERY = 5


def _record_id(prefix, number):
    return f"{prefix}-{number:05d}"


def _add_record(client, source, record_id):
    client["records"].append({"source": source, "record_id": record_id})


def _company_name(rng):
    def word():
        return (
            rng.choice(NAME_STARTS)
            + rng.choice(NAME_MIDDLES)
            + rng.choice(NAME_ENDS)
        )

    if rng.random() < 0.3:
        body = f"{word()} & {word()}"
    else:
        body = f"{word()} {rng.choice(TRADES)}"
    return f"{body}, {rng.choice(list(SUFFIXES))}"


def _name_variant(rng, name):
    """Return the same company written differently."""
    body, suffix = name.rsplit(", ", 1)
    variants = [f"{body} {suffix}", f"{body}, {SUFFIXES[suffix]}"]
    if " & " in body:
        variants.append(f"{body.replace(' & ', ' and ')}, {suffix}")
    return rng.choice(variants)


def make_clients(rng, count):
    used_names = set()
    used_tax_ids = set()
    clients = []
    for number in range(1, count + 1):
        clients.append(
            {
                "true_client_id": _record_id("C", number),
                "canonical_name": _unique(used_names, lambda: _company_name(rng)),
                "country": rng.choice(COUNTRIES),
                "tax_id": _unique(
                    used_tax_ids, lambda: _random_text(rng, DIGITS, 9)
                ),
                "records": [],
            }
        )
    return clients


def plant_trap(rng, clients):
    """Give two clients one name. Their Tax IDs and countries stay different."""
    first, second = rng.sample(clients, 2)
    second["canonical_name"] = first["canonical_name"]
    if second["country"] == first["country"]:
        second["country"] = rng.choice(
            [c for c in COUNTRIES if c != first["country"]]
        )
    return {
        "true_client_ids": [first["true_client_id"], second["true_client_id"]],
        "shared_name": first["canonical_name"],
    }


def make_reference(rng, clients):
    used_leis = set()
    used_numbers = set()
    rows = []
    for number, client in enumerate(clients, 1):
        record_id = _record_id("R", number)
        drawn = _unique(used_leis, lambda: _random_text(rng, ALPHANUMERIC, 20))  # always drawn
        rows.append(
            {
                "reference_id": record_id,
                "legal_name": client["canonical_name"],
                "country": client["country"],
                # 20 characters are drawn as before, so every later draw is unchanged;
                # the last two become the check digits
                "lei": "" if number % NO_LEI_EVERY == 0 else with_lei_check_digits(drawn[:18]),
                "registration_number": _unique(
                    used_numbers, lambda: _random_text(rng, DIGITS, 8)
                ),
                "tax_id": client["tax_id"],
            }
        )
        _add_record(client, "reference", record_id)
    return rows


def _lending_row(rng, record_id, client, tax_id, product_type, person_id):
    return {
        "lending_id": record_id,
        "borrower_name": client["canonical_name"],
        "tax_id": tax_id,
        "country": client["country"],
        "exposure_amount": rng.randint(1_000_000, 500_000_000),
        "currency": rng.choice(CURRENCIES),
        "product_type": product_type,
        "person_id": person_id,
    }


def make_lending(rng, clients, blank_tax_rate):
    """Commercial loans, one per client. Returns (rows, blank Tax ID records)."""
    count = round(blank_tax_rate * len(clients))
    blank = set(rng.sample(range(len(clients)), count))
    rows = []
    planted = []
    for index, client in enumerate(clients):
        record_id = _record_id("L", index + 1)
        tax_id = "" if index in blank else client["tax_id"]
        rows.append(
            _lending_row(rng, record_id, client, tax_id, "commercial", "")
        )
        _add_record(client, "lending", record_id)
        if index in blank:
            planted.append({"source": "lending", "record_id": record_id})
    return rows, planted


def make_personal_loans(rng, clients, personal_share):
    """Extra personal loans for some clients. Returns (rows, planted records).

    Record IDs continue after the commercial rows. The client's Tax ID is the
    placeholder link.
    """
    count = round(personal_share * len(clients))
    chosen = sorted(rng.sample(range(len(clients)), count))
    used_person_ids = set()
    rows = []
    planted = []
    for number, index in enumerate(chosen, len(clients) + 1):
        client = clients[index]
        record_id = _record_id("L", number)
        person_id = _unique(
            used_person_ids, lambda: _random_text(rng, DIGITS, 10)
        )
        rows.append(
            _lending_row(
                rng, record_id, client, client["tax_id"], "personal", person_id
            )
        )
        _add_record(client, "lending", record_id)
        planted.append(
            {
                "true_client_id": client["true_client_id"],
                "source": "lending",
                "record_id": record_id,
            }
        )
    return rows, planted


def make_deposits(rng, clients, duplicate_share, conflict_rate):
    """One account per client.

    Returns (rows, duplicate name records, conflicting country records).
    """
    indexes = range(len(clients))
    duplicates = set(rng.sample(indexes, round(duplicate_share * len(clients))))
    conflicts = set(rng.sample(indexes, round(conflict_rate * len(clients))))
    rows = []
    duplicate_records = []
    conflict_records = []
    for index, client in enumerate(clients):
        record_id = _record_id("A", index + 1)
        planted = {
            "true_client_id": client["true_client_id"],
            "source": "deposits",
            "record_id": record_id,
        }
        name = client["canonical_name"]
        if index in duplicates:
            name = _name_variant(rng, name)
            duplicate_records.append(dict(planted))
        country = client["country"]
        if index in conflicts:
            country = rng.choice([c for c in COUNTRIES if c != country])
            conflict_records.append(dict(planted))
        rows.append(
            {
                "account_id": record_id,
                "account_name": name,
                "tax_id": client["tax_id"],
                "country": country,
                "balance_amount": rng.randint(100_000, 100_000_000),
                "currency": rng.choice(CURRENCIES),
            }
        )
        _add_record(client, "deposits", record_id)
    return rows, duplicate_records, conflict_records


def make_trade(rng, clients):
    rows = []
    for number, client in enumerate(clients, 1):
        record_id = _record_id("T", number)
        rows.append(
            {
                "trade_id": record_id,
                "counterparty_name": _name_variant(rng, client["canonical_name"]),
                "country": client["country"],
            }
        )
        _add_record(client, "trade", record_id)
    return rows


def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=header, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_manifest(path, manifest):
    text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    Path(path).write_bytes(text.encode("utf-8"))


def _share(text):
    value = float(text)
    if not 0 <= value <= 1:
        raise argparse.ArgumentTypeError("must be between 0 and 1")
    return value


def _client_count(text):
    value = int(text)
    if value < 2:
        raise argparse.ArgumentTypeError("must be at least 2 (the trap needs two)")
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description="Write synthetic source files.")
    parser.add_argument("--out", required=True, type=Path, help="output folder")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--clients", type=_client_count, default=200)
    parser.add_argument("--blank-tax-rate", type=_share, default=0.03)
    parser.add_argument("--duplicate-share", type=_share, default=0.20)
    parser.add_argument("--conflict-rate", type=_share, default=0.02)
    parser.add_argument("--personal-share", type=_share, default=0.10)
    args = parser.parse_args(argv)

    rng = random.Random(args.seed)
    clients = make_clients(rng, args.clients)
    trap = plant_trap(rng, clients)
    reference = make_reference(rng, clients)
    commercial, blanks = make_lending(rng, clients, args.blank_tax_rate)
    personal, personal_records = make_personal_loans(
        rng, clients, args.personal_share
    )
    deposits, duplicates, conflicts = make_deposits(
        rng, clients, args.duplicate_share, args.conflict_rate
    )
    trade = make_trade(rng, clients)

    manifest = {
        "seed": args.seed,
        "parameters": {
            "clients": args.clients,
            "blank_tax_rate": args.blank_tax_rate,
            "duplicate_share": args.duplicate_share,
            "conflict_rate": args.conflict_rate,
            "personal_share": args.personal_share,
        },
        "personal_link_assumption": "tax_id",
        "true_clients": clients,
        "planted": {
            "blank_tax_ids": blanks,
            "duplicate_names": duplicates,
            "conflicting_countries": conflicts,
            "personal_loans": personal_records,
            "false_merge_trap": trap,
        },
    }

    args.out.mkdir(parents=True, exist_ok=True)
    files = [
        ("reference.csv", REFERENCE_HEADER, reference),
        ("lending.csv", LENDING_HEADER, commercial + personal),
        ("deposits.csv", DEPOSITS_HEADER, deposits),
        ("trade.csv", TRADE_HEADER, trade),
    ]
    for name, header, rows in files:
        write_csv(args.out / name, header, rows)
        print(f"{name}: {len(rows)} rows")
    write_manifest(args.out / "manifest.json", manifest)
    print(f"manifest.json: {len(clients)} true clients")


if __name__ == "__main__":
    main()
