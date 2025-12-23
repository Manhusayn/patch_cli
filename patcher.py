#!/usr/bin/env python3
import ast
import json
import shutil
import argparse
from pathlib import Path
from datetime import datetime

BASE = Path("current.py")
PATCH = Path("patch.json")
HISTORY = Path("history")


# ================= BACKUP =================

def backup():
    HISTORY.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    shutil.copy(BASE, HISTORY / f"current_{ts}.py")


# ================= AST HELPERS =================

def parse(code):
    return ast.parse(code)


def find_class(tree, name):
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == name:
            return node
    return None


def remove_defs(container, names):
    container[:] = [
        n for n in container
        if not (isinstance(n, ast.FunctionDef) and n.name in names)
    ]


# ================= PATCH OPERATIONS =================

def apply_ast_patches(tree, patch):
    # Replace functions
    if "replace_functions" in patch:
        remove_defs(tree.body, {f["name"] for f in patch["replace_functions"]})
        for f in patch["replace_functions"]:
            tree.body.append(ast.parse(f["code"]).body[0])

    # Class method patches
    for item in patch.get("replace_class_methods", []):
        cls = find_class(tree, item["class"])
        if not cls:
            raise RuntimeError(f"Class not found: {item['class']}")

        remove_defs(cls.body, {item["method"]})
        cls.body.append(ast.parse(item["code"]).body[0])

    for item in patch.get("add_class_methods", []):
        cls = find_class(tree, item["class"])
        if not cls:
            raise RuntimeError(f"Class not found: {item['class']}")
        cls.body.append(ast.parse(item["code"]).body[0])


# ================= LINE-LEVEL (GUARDED) =================

def guarded_line_replace(code, patch):
    for r in patch.get("line_replace", []):
        count = code.count(r["anchor"])
        if count != 1:
            raise RuntimeError(
                f"Anchor must appear exactly once: {r['anchor']} (found {count})"
            )
        code = code.replace(r["old"], r["new"])
    return code


# ================= CLI =================

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    base_code = BASE.read_text()
    patch = json.loads(PATCH.read_text())

    tree = parse(base_code)
    apply_ast_patches(tree, patch)
    new_code = ast.unparse(tree)

    new_code = guarded_line_replace(new_code, patch)

    print("\n🧪 PREVIEW (final result):\n")
    print(new_code)

    if args.dry_run:
        print("\n✅ Dry run complete")
        return

    if input("\nApply patch? (y/N): ").lower() != "y":
        print("❌ Cancelled")
        return

    backup()
    BASE.write_text(new_code)
    print("✅ Patch applied safely")


if __name__ == "__main__":
    main()
