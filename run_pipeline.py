import argparse
import json
import shutil
import sys
from pathlib import Path

# ── Resolve repo root from THIS file's location ──────────────────────────────
BASE_DIR = Path(__file__).resolve().parent          # D:\clara-ai-pipeline
SCRIPTS_DIR = BASE_DIR / "scripts"
OUTPUTS_DIR = BASE_DIR / "outputs" / "accounts"
DATASET_DIR = BASE_DIR / "dataset"

# Delete stale __pycache__ so Windows never loads an old .pyc
pycache = SCRIPTS_DIR / "__pycache__"
if pycache.exists():
    shutil.rmtree(pycache)

sys.path.insert(0, str(SCRIPTS_DIR))
from scripts.extractor import process_demo_call, process_onboarding_call

# ── Account manifest ──────────────────────────────────────────────────────────
ACCOUNT_MANIFEST = {
    "acct001": {"company": "Greenfield HVAC Services",      "demo": "demo_acct001.txt",  "onboarding": "onboard_acct001.txt"},
    "acct002": {"company": "BlueSky Plumbing & Drain",      "demo": "demo_acct002.txt",  "onboarding": "onboard_acct002.txt"},
    "acct003": {"company": "Apex Electrical Contractors",   "demo": "demo_acct003.txt",  "onboarding": "onboard_acct003.txt"},
    "acct004": {"company": "Reliable Roofing Solutions",    "demo": "demo_acct004.txt",  "onboarding": "onboard_acct004.txt"},
    "acct005": {"company": "ClearFlow Drain & Sewer",       "demo": "demo_acct005.txt",  "onboarding": "onboard_acct005.txt"},
}


def run_pipeline_a(accounts):
    print("\n" + "="*60)
    print("PIPELINE A: Demo Calls → Preliminary Agent (v1)")
    print("="*60)
    errors = []
    for account_id in accounts:
        manifest = ACCOUNT_MANIFEST[account_id]
        demo_path = DATASET_DIR / "demo" / manifest["demo"]
        if not demo_path.exists():
            print(f"  ⚠ Demo file not found: {demo_path}")
            errors.append(f"{account_id}: demo file missing")
            continue
        print(f"\n→ {account_id} ({manifest['company']})")
        try:
            process_demo_call(demo_path, account_id, BASE_DIR)
        except Exception as e:
            print(f"  ✗ Error: {e}")
            errors.append(f"{account_id}: {e}")
    ok = len(accounts) - len(errors)
    print(f"\n✓ Pipeline A complete. {ok}/{len(accounts)} succeeded.")
    for e in errors:
        print(f"  - {e}")


def run_pipeline_b(accounts):
    print("\n" + "="*60)
    print("PIPELINE B: Onboarding → Updated Agent (v2)")
    print("="*60)
    errors = []
    for account_id in accounts:
        manifest = ACCOUNT_MANIFEST[account_id]
        onboard_path = DATASET_DIR / "onboarding" / manifest["onboarding"]
        if not onboard_path.exists():
            print(f"  ⚠ Onboarding file not found: {onboard_path}")
            errors.append(f"{account_id}: onboarding file missing")
            continue
        v1_path = OUTPUTS_DIR / account_id / "v1" / "account_memo.json"
        if not v1_path.exists():
            print(f"  ⚠ v1 not found for {account_id}. Run Pipeline A first.")
            errors.append(f"{account_id}: v1 missing")
            continue
        print(f"\n→ {account_id} ({manifest['company']})")
        try:
            process_onboarding_call(onboard_path, account_id, BASE_DIR)
        except Exception as e:
            print(f"  ✗ Error: {e}")
            errors.append(f"{account_id}: {e}")
    ok = len(accounts) - len(errors)
    print(f"\n✓ Pipeline B complete. {ok}/{len(accounts)} succeeded.")
    for e in errors:
        print(f"  - {e}")


def generate_summary_report():
    print("\n" + "="*60)
    print("SUMMARY REPORT")
    print("="*60)
    summary = []
    for account_id, manifest in ACCOUNT_MANIFEST.items():
        v1 = OUTPUTS_DIR / account_id / "v1" / "account_memo.json"
        v2 = OUTPUTS_DIR / account_id / "v2" / "account_memo.json"
        cl = BASE_DIR / "changelog" / f"{account_id}_changelog.json"
        entry = {
            "account_id": account_id,
            "company": manifest["company"],
            "v1_generated": v1.exists(),
            "v2_generated": v2.exists(),
            "changelog_generated": cl.exists(),
        }
        if v1.exists():
            with open(v1) as f:
                data = json.load(f)
            entry["timezone"] = data.get("business_hours", {}).get("timezone", "unknown")
        summary.append(entry)
        status = ("✓ v1" + (" + v2" if entry["v2_generated"] else "") +
                  (" + changelog" if entry["changelog_generated"] else ""))
        print(f"  {account_id} | {manifest['company']:<35} | {status}")

    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    summary_path = OUTPUTS_DIR / "summary.json"
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"\n  Summary saved to: {summary_path}")


def main():
    parser = argparse.ArgumentParser(description="Clara AI Pipeline Runner")
    parser.add_argument("--pipeline", choices=["A", "B", "both"], default="both")
    parser.add_argument("--account", type=str, default=None)
    args = parser.parse_args()

    accounts = [args.account] if args.account else list(ACCOUNT_MANIFEST.keys())
    for acct in accounts:
        if acct not in ACCOUNT_MANIFEST:
            print(f"Unknown account: {acct}")
            sys.exit(1)

    print("\n🤖 Clara AI Pipeline Starting")
    print(f"   Root:     {BASE_DIR}")
    print(f"   Dataset:  {DATASET_DIR}")
    print(f"   Outputs:  {OUTPUTS_DIR}")
    print(f"   Accounts: {accounts}")
    print(f"   Pipeline: {args.pipeline}")

    if args.pipeline in ("A", "both"):
        run_pipeline_a(accounts)
    if args.pipeline in ("B", "both"):
        run_pipeline_b(accounts)

    generate_summary_report()
    print("\n✅ All done! Outputs in: outputs/accounts/")


if __name__ == "__main__":
    main()