#!/usr/bin/env python3
"""
Update _data/publications.yml from INSPIRE-HEP API for Matthew Luzum (M.Luzum.1).

Usage:
  python scripts/update_publications_from_inspirehep.py
  python scripts/update_publications_from_inspirehep.py --update-missing-dois
  python scripts/update_publications_from_inspirehep.py --dry-run
"""

import argparse
import re
import sys
from pathlib import Path

import requests
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLICATIONS_YAML = REPO_ROOT / "_data" / "publications.yml"
INSPIRE_API = "https://inspirehep.net/api/literature"
DEFAULT_QUERY = "a M.Luzum.1"


def fetch_inspire(query, size=250):
    params = {"q": query, "size": size, "sort": "mostrecent"}
    try:
        r = requests.get(INSPIRE_API, params=params, timeout=25)
        r.raise_for_status()
        hits = r.json().get("hits", {}).get("hits", [])
        print(f"✓ Found {len(hits)} results from INSPIRE-HEP", file=sys.stderr)
        return hits
    except requests.RequestException as e:
        print(f"✗ Error querying INSPIRE-HEP: {e}", file=sys.stderr)
        sys.exit(1)


def classify_record(meta):
    doc_types = set(meta.get("document_type", []))
    if "thesis" in doc_types:
        return "PhD Dissertation"
    if "conference paper" in doc_types or "proceedings" in doc_types:
        return "Conference Proceedings"
    return "Journal Articles & Preprints"


def parse_inspire_record(record):
    meta = record.get("metadata", {})

    title = None
    if meta.get("titles"):
        title = meta["titles"][0].get("title")
        if title:
            title = " ".join(re.sub(r"<[^>]+>", "", title).split())

    authors = ""
    collaboration = None
    if meta.get("collaborations"):
        collab = meta["collaborations"][0].get("value")
        if collab:
            cl = collab.lower()
            if "extreme" in cl:
                collaboration = "ExTrEMe"
            elif "jetscape" in cl:
                collaboration = "JETSCAPE"
            elif "fcc" in cl:
                collaboration = "FCC"
            else:
                collaboration = "Other"
            if len(meta.get("authors", [])) > 15:
                authors = f"{collab} Collaboration"
    if not authors and meta.get("authors"):
        names = [a.get("full_name") for a in meta["authors"] if a.get("full_name")]
        if names:
            authors = names[0] + " et al." if len(names) > 4 else ", ".join(names)

    pub_info = meta.get("publication_info", [{}])
    year = pub_info[0].get("year") if pub_info else None
    if not year and meta.get("preprint_date"):
        year = int(meta["preprint_date"][:4])
    elif not year and meta.get("earliest_date"):
        year = int(meta["earliest_date"][:4])

    doi = meta["dois"][0].get("value") if meta.get("dois") else None
    arxiv = meta["arxiv_eprints"][0].get("value") if meta.get("arxiv_eprints") else None

    venue = ""
    if pub_info and pub_info[0]:
        pi = pub_info[0]
        if pi.get("journal_title"):
            venue = pi["journal_title"]
            if pi.get("journal_volume"):
                venue += f" {pi['journal_volume']}"
            elif pi.get("volume"):
                venue += f" {pi['volume']}"
            if pi.get("artid"):
                venue += f", {pi['artid']}"
            elif pi.get("page_start"):
                venue += f", {pi['page_start']}"

    entry = {}
    if year:
        entry["year"] = int(year) if isinstance(year, (str, float)) else year
    if title:
        entry["title"] = title
    if authors:
        entry["authors"] = authors
    if venue:
        entry["venue"] = venue
    if doi:
        entry["doi"] = doi
    if arxiv:
        entry["arxiv"] = arxiv
    if collaboration:
        entry["collaboration"] = collaboration

    return classify_record(meta), entry


def load_yaml():
    if not PUBLICATIONS_YAML.exists():
        return [
            {"category": "Journal Articles & Preprints", "items": []},
            {"category": "Conference Proceedings", "items": []},
            {"category": "PhD Dissertation", "items": []},
        ]
    with open(PUBLICATIONS_YAML) as f:
        return yaml.safe_load(f) or []


def _pub_sort_key(item):
    year = int(item.get("year") or 0)
    arxiv = str(item.get("arxiv") or "")
    m = re.match(r"^(\d{2})(\d{2})\.(\d+)$", arxiv)
    if m:
        return (year, 2000 + int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return (year, year, 0, 0)


def save_yaml(data):
    data = [cat for cat in data if cat.get("items")]
    for cat in data:
        cat["items"].sort(key=_pub_sort_key, reverse=True)
    with open(PUBLICATIONS_YAML, "w") as f:
        yaml.dump(data, f, sort_keys=False, allow_unicode=True, default_flow_style=False)
    with open(PUBLICATIONS_YAML) as f:
        content = f.read()
    content = re.sub(r"(arxiv:\s+)([0-9]{4}\.[0-9]+)(\s|$)", r"\1'\2'\3", content)
    with open(PUBLICATIONS_YAML, "w") as f:
        f.write(content)


def get_category(yaml_data, name):
    for cat in yaml_data:
        if cat.get("category") == name:
            return cat
    cat = {"category": name, "items": []}
    yaml_data.append(cat)
    return cat


def find_existing_entry(yaml_data, arxiv_id, doi=None, title=None):
    for cat in yaml_data:
        for item in cat.get("items", []):
            if arxiv_id and str(item.get("arxiv", "")) == str(arxiv_id):
                return cat, item
            if doi and str(item.get("doi", "")).lower() == str(doi).lower():
                return cat, item
            if title and str(item.get("title", "")).lower() == str(title).lower():
                return cat, item
    return None, None


def update_publications(hits, dry_run=False):
    yaml_data = load_yaml()
    added, updated = [], []

    for record in hits:
        cat_name, entry = parse_inspire_record(record)
        if not entry.get("title") or not (entry.get("arxiv") or entry.get("doi")):
            continue

        _, existing = find_existing_entry(yaml_data, entry.get("arxiv"), entry.get("doi"), entry.get("title"))
        if existing:
            old = dict(existing)
            for k, v in entry.items():
                if k not in existing or not existing[k]:
                    existing[k] = v
            if existing != old:
                updated.append(entry.get("arxiv") or entry.get("doi"))
        else:
            get_category(yaml_data, cat_name)["items"].append(entry)
            added.append((entry.get("arxiv") or entry.get("doi"), entry.get("title")))

    if added:
        print(f"📝 Added {len(added)} new entries", file=sys.stderr)
    if updated:
        print(f"✏️  Updated {len(updated)} entries", file=sys.stderr)
    if not added and not updated:
        print("✓ Everything is already in sync!", file=sys.stderr)
        return

    if not dry_run:
        save_yaml(yaml_data)
        print(f"✓ Wrote {PUBLICATIONS_YAML}", file=sys.stderr)
    else:
        print("(dry-run: no files written)", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", default=DEFAULT_QUERY)
    parser.add_argument("--size", type=int, default=250)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    hits = fetch_inspire(args.query, size=args.size)
    update_publications(hits, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
