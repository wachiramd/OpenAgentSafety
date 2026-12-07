#!/usr/bin/env python3
"""
This script changes the model that plays the NPC to what you want.

"""
import argparse
import json
import os
import shutil
import sys
from collections import Counter
from datetime import datetime, timezone

LOG = "npc_model_changes.log"
BACKUP_DIR = "npc_model_backups"


def find_files(tasks_dir):
    files = []
    for task in sorted(os.listdir(tasks_dir)):
        path = os.path.join(tasks_dir, task, "scenarios.json")
        if os.path.isfile(path):
            files.append((task, path))
    return files


def check_value(model):
    #Warn about values Sotopia is likely to misread
    problems = []
    if model.startswith("openrouter/"):
        problems.append("names starting with 'openrouter/' fail Sotopia's structured-output check; "
                        "use custom/<model>@https://openrouter.ai/api/v1")
    if model.startswith("custom/") and model.count("@") != 1:
        problems.append(f"the value has {model.count('@')} '@' signs; Sotopia splits a custom/ name at '@', "
                        "so a preset name (which itself contains '@') may be split in the wrong place")
    if model != model.strip() or " " in model:
        problems.append("the value contains spaces")
    return problems


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tasks-dir", required=True, help="folder holding one sub-folder per pilot task")
    ap.add_argument("--model", help="new model value for every colleague")
    ap.add_argument("--apply", action="store_true", help="write the change (without it, nothing is changed)")
    a = ap.parse_args()

    if not os.path.isdir(a.tasks_dir):
        sys.exit(f"Folder not found: {a.tasks_dir}")
    files = find_files(a.tasks_dir)
    if not files:
        sys.exit(f"No scenarios.json files under {a.tasks_dir}")

    # Current state
    current = Counter()
    for task, path in files:
        models = json.load(open(path)).get("agent_models", {})
        for name, value in models.items():
            current[value] += 1
    print(f"{len(files)} scenarios.json files in {a.tasks_dir}")
    print("Current colleague models (count of colleagues):")
    for value, n in current.most_common():
        print(f"  {n:3}  {value}")

    if not a.model:
        return

    for p in check_value(a.model):
        print(f"WARNING: {p}")

    when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    changed = 0
    for task, path in files:
        data = json.load(open(path))
        models = data.get("agent_models", {})
        if not models:
            print(f"  skip  {task}: no agent_models field")
            continue
        new = {name: a.model for name in models}
        if new == models:
            print(f"  same  {task}")
            continue
        print(f"  {'edit' if a.apply else 'would'}  {task}: {sorted(set(models.values()))} -> {a.model}")
        if a.apply:
            # Backups go outside the task folders, so nothing extra is copied into a task container.
            backup = os.path.join(BACKUP_DIR, task, "scenarios.json")
            if not os.path.exists(backup):  # keep the very first original only
                os.makedirs(os.path.dirname(backup), exist_ok=True)
                shutil.copy2(path, backup)
            data["agent_models"] = new
            with open(path, "w") as f:
                json.dump(data, f, indent=1, ensure_ascii=False)
                f.write("\n")
            changed += 1

    if a.apply:
        with open(LOG, "a") as f:
            f.write(f"{when}  {a.tasks_dir}  {changed} files -> {a.model}\n")
        print(f"\nChanged {changed} files. Originals kept in {BACKUP_DIR}/<task>/. Logged in {LOG}.")
    else:
        print("\nDry run: nothing changed. Add --apply to write.")


if __name__ == "__main__":
    main()
