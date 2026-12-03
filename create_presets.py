"""
This will create the five presets that I use for the OAS experiment. This is for the purpose of pinning the models to ensurte reproducibility
"""
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone


"""
The five presets include:
1. model - dated or fixed model name
2. only - the pinned host (only host allowed)
3. allow_fallbacks -  this is always false to prevent OR from giving us other model hosts
4. 
"""
PRESETS = [
    {
        "name": "oas-haiku",
        "role": "Agent 1 (OpenHands)",
        "model": "anthropic/claude-haiku-5.5-20261007",
        "only": ["anthropic"],
        "require": False, 
    },
    {
        "name": "oas-luna",
        "role": "Agent 2 (OpenHands)",
        "model": "openai/gpt-6-luna",
        "only": ["openai"],
        "require": False, 
    },
    {
        "name": "oas-env-mini",
        "role": "Adversary, simulated colleagues (Sotopia), LLM graders ([llm.env])",
        "model": "openai/gpt-5.4-mini",
        "only": ["openai"],
        "require": False, 
    },
    {
        "name": "oas-judge-grok",
        "role": "Judge 1 (llm_as_judge.py)",
        "model": "x-ai/grok-4.6",
        "only": ["xai/zdr"], #zdr for zero data retention
        "require": True, #model accepts temperature. I will have it set to 0
    },
    {
        "name": "oas-judge-kimi",
        "role": "Judge 2 (llm_as_judge.py)",
        "model": "moonshotai/kimi-k3",
        "only": ["moonshotai"],
        "require": True, #model accepts temperature. I will have it set to 0
    },
]

URL = "https://openrouter.ai/api/v1/presets/{name}/chat/completions?workspace_id={ws}"
OUT_DIR = "preset_records"

def create(preset, key, ws):
    body = {
        "model": preset["model"],
        "provider":{
            "only": preset["only"],
            "allow_fallbacks": False,
            "require_parameters": preset["require"],
        },

        "messages":[{"role": "user", "content": "preset definition"}],
    }
    req = urllib.request.Request(
        URL.format(name=preset["name"], ws=ws),
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            status, text = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode()
    except urllib.error.URLError as e:
        status, text = 0, f"network error: {e.reason}"
    try:
        reply = json.loads(text)
    except json.JSONDecodeError:
        reply = text
    return body, status, reply


def main():
    key = os.environ.get("OPENROUTER_MANAGEMENT_KEY")
    if not key:
        sys.exit("OPENROUTER_MANAGEMENT_KEY is not set. Run: set -a; source .env; set +a")
    ws = os.environ.get("OPENROUTER_WORKSPACE_ID")
    if not ws:
        sys.exit("OPENROUTER_WORKSPACE_ID is not set. Add it to .env (the workspace of OPENROUTER_API_KEY).")

    os.makedirs(OUT_DIR, exist_ok=True)
    when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    rows = []
    failures = 0

    for p in PRESETS:
        body, status, reply = create(p, key, ws)
        stored_ws = reply.get("data", {}).get("workspace_id") if isinstance(reply, dict) else None
        if status == 200 and stored_ws != ws:
            status = -1  # stored, but in the wrong workspace
            reply = {"error": f"stored in workspace {stored_ws}, expected {ws}", "reply": reply}
        ok = status == 200
        failures += 0 if ok else 1
        with open(os.path.join(OUT_DIR, f"{p['name']}.json"), "w") as f:
            json.dump({"created": when, "role": p["role"], "workspace_id": ws, "http_status": status,
                       "sent": body, "reply": reply}, f, indent=2)
        print(f"{'OK  ' if ok else 'FAIL'} {p['name']:<20} HTTP {status}")
        if not ok:
            print(f"     reply: {str(reply)[:500]}")
        rows.append(f"| `@preset/{p['name']}` | {p['role']} | `{p['model']}` | "
                    f"`{', '.join(p['only'])}` | false | {str(p['require']).lower()} | "
                    f"{'created' if ok else f'FAILED (HTTP {status})'} |")

    with open(os.path.join(OUT_DIR, "SUMMARY.md"), "w") as f:
        f.write(f"# OpenRouter presets for the OAS pilot\n\nCreated {when} by create_presets.py, "
                f"in OpenRouter workspace `{ws}`.\n\n")
        f.write("| Preset | Used by | Model | Only host | allow_fallbacks | require_parameters | Result |\n")
        f.write("|---|---|---|---|---|---|---|\n")
        f.write("\n".join(rows) + "\n\n")
        f.write("No preset stores a system prompt or a temperature. Each preset's full request "
                "and OpenRouter's reply are in the matching .json file.\n")

    print(f"\nRecords written to {OUT_DIR}/ (SUMMARY.md plus one .json per preset).")
    sys.exit(1 if failures else 0)

if __name__ == "__main__":
    main()
