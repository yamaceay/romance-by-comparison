"""Build the comparison page: one HTML file that opens without a server.

Usage: python scripts/build_app.py [OUT.html]   (default: dist/index.html)

Reads data/*.csv, never changes them. Run it again after any data change.
Standard library only.
"""
import csv, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANGS = ["es", "pt-BR", "fr", "it"]
STATUSES = {"seed", "agreed", "conflict", "draft", "reviewed", "verified"}

# Remarks about how a word was checked; they say nothing about the language.
CHECKING = re.compile(r"checked against|correct in the sentence|by accident|matched|reviewed earlier|no entry|^correct;"
                      r"|was dropped|reflexive lost|verb became|written as digits|^feminine ")


def read(name):
    with open(ROOT / "data" / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def split(s):
    return [x for x in s.split(";") if x]


def load():
    concepts = {}
    for c in read("concepts.csv"):
        concepts[c["id"]] = {"id": c["id"], "en": c["meaning_en"], "kind": c["kind"], "pos": c["part_of_speech"],
                             "units": [int(u) for u in split(c["unit"])], "cats": split(c["category"]), "forms": {}}
    feminine = {(f["concept_id"], f["lang"], f["text"]): f["feminine"] for f in read("feminine_forms.csv")}
    for f in read("forms.csv"):
        where = f"forms.csv: {f['concept_id']} {f['lang']}"
        if f["concept_id"] not in concepts:
            sys.exit(f"{where}: no such concept")
        if f["lang"] not in LANGS or f["status"] not in STATUSES or not f["text"]:
            sys.exit(f"{where}: bad language, status or empty text")
        if f["status"] == "conflict":  # not settled yet, so it stays off the page
            continue
        fem = feminine.pop((f["concept_id"], f["lang"], f["text"]), "")
        form = {"t": f["text"], "f": fem, "g": f["gender"], "n": "" if CHECKING.search(f["note"]) else f["note"]}
        concepts[f["concept_id"]]["forms"].setdefault(f["lang"], []).append({k: v for k, v in form.items() if v})
    if feminine:  # the masculine word was changed, so its feminine needs a look too
        print(f"Warning: {len(feminine)} feminine forms belong to no current word, such as {next(iter(feminine))}")
    if bare := [i for i, c in concepts.items() if "es" not in c["forms"]]:
        sys.exit(f"Concepts without a Spanish form: {bare[:5]}")
    friends = read("false_friends.csv")
    if bad := [f for f in friends if f["lang"] not in LANGS[1:]]:
        sys.exit(f"false_friends.csv: bad language in {bad}")
    relations = [[r["es"], r["relation"], r["related_es"]] for r in read("word_relations_es.csv")]
    return {"concepts": list(concepts.values()), "friends": friends, "relations": relations}


def build(out):
    # "<" is escaped so that no text in the data can end the script element.
    data = json.dumps(load(), ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    page = (ROOT / "app" / "template.html").read_text(encoding="utf-8")
    assert page.count("/*DATA*/null") == 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page.replace("/*DATA*/null", data), encoding="utf-8")
    print(f"{out}: {out.stat().st_size / 1e3:.0f} kB")


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist" / "index.html")
