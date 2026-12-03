"""Build the CPV hierarchy in Aura: (child:CPV)-[:CHILD_OF]->(parent:CPV).

Dry run (reads only):   python3 scripts/load_cpv_hierarchy.py data/cpv_codes_en_pt.csv
Write to Aura:          python3 scripts/load_cpv_hierarchy.py data/cpv_codes_en_pt.csv --write

Needs: pip install neo4j
Credentials: NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD in scripts/.env (git-ignored).
"""
import argparse, csv, os, pathlib


def read_env():
    """Load KEY=VALUE lines from scripts/.env without overriding real environment variables."""
    env = pathlib.Path(__file__).with_name(".env")
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def read_list(path):
    """Return {8 digits: row}. In this file the English column is headed GA."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {r["CODE"][:8]: {"id": r["CODE"].strip(), "en": r["GA"].strip(), "pt": r["PT"].strip()}
                for r in csv.DictReader(f)}


def parent_of(code, listed):
    """Nearest listed ancestor of an 8-digit code, or None for a division (XX000000)."""
    significant = max(len(code.rstrip("0")), 2)
    for length in range(significant - 1, 1, -1):
        candidate = code[:length].ljust(8, "0")
        if candidate != code and candidate in listed:
            return candidate
    return None


def plan(graph_ids, listed):
    """From the codes in the graph, collect all nodes and parent links up to each division."""
    nodes, links, unknown = {}, set(), []
    for cpv_id in graph_ids:
        code = cpv_id[:8]
        # Exact match on the full code, check digit included
        if code not in listed or listed[code]["id"] != cpv_id:
            unknown.append(cpv_id)
            continue
        while code:
            nodes[code] = listed[code]
            parent = parent_of(code, listed)
            if parent:
                links.add((listed[code]["id"], listed[parent]["id"]))
            code = parent
    return list(nodes.values()), [{"child": c, "parent": p} for c, p in sorted(links)], unknown


def main():
    from neo4j import GraphDatabase  # imported here so the logic can be tested without it

    args = argparse.ArgumentParser()
    args.add_argument("cpv_list")
    args.add_argument("--write", action="store_true", help="change Aura (default: dry run)")
    args = args.parse_args()
    read_env()
    listed = read_list(args.cpv_list)

    auth = (os.environ["NEO4J_USERNAME"], os.environ["NEO4J_PASSWORD"])
    with GraphDatabase.driver(os.environ["NEO4J_URI"], auth=auth) as driver:
        records, _, _ = driver.execute_query("MATCH (c:CPV) RETURN c.cpvID AS id")
        graph_ids = [r["id"] for r in records]
        nodes, links, unknown = plan(graph_ids, listed)
        new = [n for n in nodes if n["id"] not in set(graph_ids)]
        print(f"CPV nodes now: {len(graph_ids)} | to create: {len(new)} | CHILD_OF links: {len(links)}")
        print(f"Codes not found in the list: {len(unknown)} {unknown[:10]}")
        if not args.write:
            print("Dry run: nothing written.")
            return

        # New nodes get the official Portuguese name; existing names are kept.
        # Every matched node also gets the English name.
        driver.execute_query(
            """UNWIND $rows AS row
               MERGE (c:CPV {cpvID: row.id})
               ON CREATE SET c.cpvdescricao = row.pt, c.cpvOrigem = 'CPV list'
               SET c.cpvdescricaoEN = row.en""", rows=nodes)
        driver.execute_query(
            """UNWIND $rows AS row
               MATCH (child:CPV {cpvID: row.child}), (parent:CPV {cpvID: row.parent})
               MERGE (child)-[:CHILD_OF]->(parent)""", rows=links)
        print("Written. Now run the verification query.")


if __name__ == "__main__":
    main()
