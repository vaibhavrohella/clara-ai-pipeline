#!/usr/bin/env python3
"""
Setup script - run this first to verify your folder structure is correct.
Usage: python setup.py
"""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
print(f"✓ Repo root: {BASE_DIR}\n")

REQUIRED_DIRS = [
    "dataset/demo",
    "dataset/onboarding",
    "outputs/accounts",
    "changelog",
    "scripts",
    "workflows",
    "dashboard",
]

REQUIRED_FILES = [
    "scripts/extractor.py",
    "run_pipeline.py",
    ("dataset/demo/demo_acct001.txt", "dataset/demo/demo_acct002.txt",
     "dataset/demo/demo_acct003.txt", "dataset/demo/demo_acct004.txt",
     "dataset/demo/demo_acct005.txt"),
    ("dataset/onboarding/onboard_acct001.txt", "dataset/onboarding/onboard_acct002.txt",
     "dataset/onboarding/onboard_acct003.txt", "dataset/onboarding/onboard_acct004.txt",
     "dataset/onboarding/onboard_acct005.txt"),
]

print("Checking / creating directories...")
for d in REQUIRED_DIRS:
    p = BASE_DIR / d
    p.mkdir(parents=True, exist_ok=True)
    print(f"  ✓ {p}")

print("\nChecking dataset files...")
missing = []
for entry in [
    "dataset/demo/demo_acct001.txt",
    "dataset/demo/demo_acct002.txt",
    "dataset/demo/demo_acct003.txt",
    "dataset/demo/demo_acct004.txt",
    "dataset/demo/demo_acct005.txt",
    "dataset/onboarding/onboard_acct001.txt",
    "dataset/onboarding/onboard_acct002.txt",
    "dataset/onboarding/onboard_acct003.txt",
    "dataset/onboarding/onboard_acct004.txt",
    "dataset/onboarding/onboard_acct005.txt",
]:
    p = BASE_DIR / entry
    if p.exists():
        print(f"  ✓ {entry}")
    else:
        print(f"  ✗ MISSING: {entry}")
        missing.append(entry)

print("\nChecking API key...")
key = os.environ.get("ANTHROPIC_API_KEY", "")
if key.startswith("sk-ant"):
    print(f"  ✓ ANTHROPIC_API_KEY is set (LLM mode active)")
else:
    print(f"  ℹ ANTHROPIC_API_KEY not set → will use rule-based extraction (still works)")

if missing:
    print(f"\n⚠ {len(missing)} dataset files are missing.")
    print("  Copy your transcript .txt files into the dataset/ folders shown above.")
    print("  The sample transcripts that came with this repo should already be there.")
    print("  If you downloaded the files separately, make sure they are in the right folder.")
else:
    print("\n✅ Everything looks good! Run: python run_pipeline.py")