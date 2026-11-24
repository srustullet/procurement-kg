#!/usr/bin/env python3
"""
create_schema.py
Creates the EMPTY schema (uniqueness constraints) of the procurement
knowledge graph in Neo4j Aura. No data is loaded here.

Why constraints first?
- A uniqueness constraint says "only one node with this label and key".
- It also creates an index, so MERGE during loading is fast.
- It prevents duplicate nodes (e.g. the same contract twice).

The script is idempotent: every command uses IF NOT EXISTS, so running it
twice changes nothing and raises no error.

Setup (once):
    pip install neo4j python-dotenv

Credentials: a file named .env in the same folder as this script, with
    NEO4J_URI=neo4j+s://<your-instance>.databases.neo4j.io
    NEO4J_USERNAME=<username>
    NEO4J_PASSWORD=<password>
    NEO4J_DATABASE=<database>
.env must be in .gitignore. NEVER commit it.

Run:
    python create_schema.py
"""

import os
import sys

from dotenv import load_dotenv      # reads the .env file into environment variables
from neo4j import GraphDatabase     # official Neo4j Python driver

# One entry per node label: (constraint name, label, key property, comment).
# Keys come from the Portal BASE columns (see docs/column-profile.md).
CONSTRAINTS = [
    ("contract_id", "Contract", "idcontrato",
     "idcontrato is unique in the full file (217,517 rows)"),
    ("procedure_id", "Procedure", "idprocedimento",
     "166,328 distinct procedures; about 1.3 contracts per procedure"),
    ("cpv_id", "CPV", "cpvID",
     "CPV code such as 72210000-0, extracted from the packed CPV column"),
    ("organisation_key", "Organisation", "key",
     "tax number, or a placeholder built from the name when there is none "
     "(placeholder rule decided at load time)"),
    ("announcement_id", "Announcement", "IDAnuncio",
     "optional; 84.1% of contracts have no announcement"),
    ("framework_agreement_num", "FrameworkAgreement", "numAcordoQuadro",
     "optional; 83% of contracts have no framework agreement"),
]


def main() -> int:
    # Load credentials from .env (next to this script or in the current folder).
    load_dotenv()
    uri = os.getenv("NEO4J_URI")
    user = os.getenv("NEO4J_USERNAME")
    password = os.getenv("NEO4J_PASSWORD")
    database = os.getenv("NEO4J_DATABASE")

    # Stop early with a clear message if something is missing.
    missing = [n for n, v in [("NEO4J_URI", uri), ("NEO4J_USERNAME", user),
                              ("NEO4J_PASSWORD", password),
                              ("NEO4J_DATABASE", database)] if not v]
    if missing:
        print("Missing in .env: " + ", ".join(missing))
        return 1

    # The driver manages the connection; the 'with' block closes it at the end.
    with GraphDatabase.driver(uri, auth=(user, password)) as driver:
        driver.verify_connectivity()  # fails fast if URI or password is wrong
        print("Connected to " + uri)

        with driver.session(database=database) as session:
            for name, label, prop, comment in CONSTRAINTS:
                # Labels and property names cannot be passed as query
                # parameters in Cypher, so they go into the string.
                # They come from the fixed list above, not from user input.
                query = (
                    f"CREATE CONSTRAINT {name} IF NOT EXISTS "
                    f"FOR (n:{label}) REQUIRE n.{prop} IS UNIQUE"
                )
                session.run(query).consume()
                print(f"OK  {name:<26} {label}.{prop}  ({comment})")

            # Verify: list the constraints that exist now.
            print("\nConstraints now in the database:")
            result = session.run(
                "SHOW CONSTRAINTS YIELD name, labelsOrTypes, properties "
                "RETURN name, labelsOrTypes, properties ORDER BY name"
            )
            rows = list(result)
            for r in rows:
                print(f"  {r['name']:<26} {r['labelsOrTypes']} {r['properties']}")
            print(f"\nTotal: {len(rows)} constraints (expected {len(CONSTRAINTS)})")

    return 0


if __name__ == "__main__":
    sys.exit(main())
