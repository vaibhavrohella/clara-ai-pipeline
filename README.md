# Video Link : https://drive.google.com/file/d/1IM_MF5VG9fo3Veo6ZR0OVwY3TfwLGAkk/view?usp=sharing

# Clara AI — Demo-to-Agent Automation Pipeline

> Zero-cost automation: Demo call → Retell agent draft → Onboarding updates → Agent v2

---

## Architecture & Data Flow

```
dataset/demo/demo_acctXXX.txt
         │
         ▼
  [Pipeline A: run_pipeline.py]
         │
         ├─ scripts/extractor.py
         │     ├─ Extraction: LLM (Claude Haiku via OpenRouter) OR rule-based fallback
         │     └─ Prompt generation: LLM OR template fallback
         │
         ├─ outputs/accounts/acctXXX/v1/account_memo.json
         └─ outputs/accounts/acctXXX/v1/agent_spec.json
                                │
dataset/onboarding/onboard_acctXXX.txt
                                │
                                ▼
                  [Pipeline B: run_pipeline.py]
                                │
                                ├─ Diff extraction vs v1
                                ├─ outputs/accounts/acctXXX/v2/account_memo.json
                                ├─ outputs/accounts/acctXXX/v2/agent_spec.json
                                └─ changelog/acctXXX_changelog.json
```

**LLM strategy (zero-cost):**
- Uses `anthropic/claude-haiku-4-5` routed via **OpenRouter** (free tier, no credit card needed)
- 5 demo + 5 onboarding = ~10 LLM calls, well within free limits
- **Full fallback**: if `OPENROUTER_API_KEY` is not set or credits run out, rule-based extraction + template generation runs automatically — pipeline never crashes, always produces output

**n8n workflow** (`workflows/clara_pipeline.n8n.json`) mirrors the Python pipeline and can be used as a production orchestrator.

---

## How to Run Locally

### Prerequisites

- Python 3.8+
- No pip installs required — uses Python stdlib only (`urllib`, `json`, `pathlib`, `re`)
- Windows, Mac, or Linux

### 1. Clone the repo

```bash
git clone https://github.com/YOUR_USERNAME/clara-ai-pipeline
cd clara-ai-pipeline
```

### 2. Get a free OpenRouter API key

Sign up at [openrouter.ai](https://openrouter.ai) — free, no credit card needed.
Copy your API key from the dashboard.

**Mac/Linux:**
```bash
export OPENROUTER_API_KEY=sk-or-...
```

**Windows PowerShell:**
```powershell
$env:OPENROUTER_API_KEY = "sk-or-..."
```

If you skip this step the pipeline runs in **rule-based mode** — outputs are still fully generated, just without LLM enrichment.

### 3. Verify setup

```bash
python setup.py
```

Checks all dataset files are present and the API key is configured.

### 4. Run the full pipeline

```bash
python run_pipeline.py
```

Runs Pipeline A (all 5 demo calls → v1) then Pipeline B (all 5 onboarding calls → v2).

### 5. Run options

```bash
# Only Pipeline A (demo → v1)
python run_pipeline.py --pipeline A

# Only Pipeline B (onboarding → v2)
python run_pipeline.py --pipeline B

# Single account, both pipelines
python run_pipeline.py --account acct001

# Single account, onboarding only
python run_pipeline.py --account acct003 --pipeline B
```

### 6. Clean run (for demos / fresh start)

**Windows PowerShell:**
```powershell
Remove-Item -Recurse -Force .\outputs\accounts\* -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force .\changelog\* -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force .\scripts\__pycache__ -ErrorAction SilentlyContinue
python run_pipeline.py
```

**Mac/Linux:**
```bash
rm -rf outputs/accounts/* changelog/* scripts/__pycache__
python run_pipeline.py
```

### 7. Plug in your own dataset

Drop transcript `.txt` files into:
- `dataset/demo/demo_acctXXX.txt`
- `dataset/onboarding/onboard_acctXXX.txt`

Add entries to `ACCOUNT_MANIFEST` in `run_pipeline.py`:

```python
ACCOUNT_MANIFEST = {
    "acct006": {
        "company": "Your Company Name",
        "demo": "demo_acct006.txt",
        "onboarding": "onboard_acct006.txt",
    },
}
```

Then run: `python run_pipeline.py --account acct006`

---

## Output File Structure

```
outputs/
└── accounts/
    ├── summary.json                      ← all accounts summary
    └── acctXXX/
        ├── v1/
        │   ├── account_memo.json         ← structured account data
        │   └── agent_spec.json           ← Retell agent draft
        └── v2/
            ├── account_memo.json         ← updated memo
            └── agent_spec.json           ← updated agent spec

changelog/
└── acctXXX_changelog.json                ← v1→v2 diff + change log
```

### account_memo.json fields

| Field | Description |
|---|---|
| `account_id` | Unique account identifier |
| `company_name` | Business name |
| `business_hours` | days, start, end, timezone |
| `office_address` | Physical address |
| `services_supported` | List of services offered |
| `emergency_definition` | List of emergency triggers |
| `emergency_routing_rules` | Ordered list: name, phone, timeout |
| `fallback_after_emergency_fails` | What to do/say if all contacts fail |
| `non_emergency_routing_rules` | After-hours non-emergency instructions |
| `call_transfer_rules` | Timeout, retries, failure message |
| `integration_constraints` | e.g. "only use ServiceTitan" |
| `special_routing_notes` | Special cases (insurance, EV, etc.) |
| `questions_or_unknowns` | Flagged gaps in data |
| `notes` | Short summary |
| `version` | v1 or v2 |

### agent_spec.json fields

| Field | Description |
|---|---|
| `agent_name` | Display name in Retell |
| `version` | v1 or v2 |
| `voice_style` | Tone descriptor |
| `voice_id` | Retell-compatible voice ID |
| `system_prompt` | Full generated agent prompt |
| `key_variables` | Timezone, hours, contacts, address |
| `tool_invocation_placeholders` | transfer_call, log_message |
| `call_transfer_protocol` | Timeout, retries, failure message |
| `fallback_protocol` | What to collect if all transfers fail |
| `retell_manual_import_instructions` | Step-by-step Retell UI import guide |

---

## n8n Workflow (Optional)

The workflow export at `workflows/clara_pipeline.n8n.json` is provided as a production orchestration option. The Python scripts are the primary implementation and do not require Docker.

To run n8n locally with Docker:

**Windows PowerShell:**
```powershell
docker run -it --rm `
  --name clara-n8n `
  -p 5678:5678 `
  -e OPENROUTER_API_KEY=$env:OPENROUTER_API_KEY `
  -v n8n_data:/home/node/.n8n `
  n8nio/n8n
```

**Mac/Linux:**
```bash
docker run -it --rm \
  --name clara-n8n \
  -p 5678:5678 \
  -e OPENROUTER_API_KEY=$OPENROUTER_API_KEY \
  -v n8n_data:/home/node/.n8n \
  n8nio/n8n
```

Then open [http://localhost:5678](http://localhost:5678), click Import, and load `workflows/clara_pipeline.n8n.json`.

Trigger Pipeline A via webhook:
```bash
curl -X POST http://localhost:5678/webhook/pipeline-a \
  -H "Content-Type: application/json" \
  -d '{"account_id":"acct001","transcript_text":"..."}'
```

---

## Retell Setup

1. Create a free account at [retellai.com](https://retellai.com)
2. The free tier does not support programmatic agent creation via API
3. **Manual import steps** (also included inside every `agent_spec.json`):
   - Log into Retell dashboard
   - Click **Create Agent**
   - Paste the `system_prompt` field into the System Prompt box
   - Set voice to `11labs-Adrian` or your preference
   - Configure call transfer numbers from `key_variables.emergency_contacts`
   - Save and run a test call

When Retell API access is available, replace the manual step with:
```python
import requests
requests.post("https://api.retellai.com/create-agent",
  headers={"Authorization": f"Bearer {RETELL_API_KEY}"},
  json={"system_prompt": spec["system_prompt"], ...})
```

---

## Dashboard

Open `dashboard/index.html` in any browser — no server needed, fully static HTML.

Shows:
- All 5 accounts with v1/v2 status badges
- Services, hours, timezone per account
- Interactive v1→v2 diff viewer per account
- Summary metrics (accounts processed, agents generated, changes logged)

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `OPENROUTER_API_KEY` | Optional | Free key from [openrouter.ai](https://openrouter.ai). If absent, rule-based mode runs. |
| `ASANA_API_KEY` | Optional | For task creation in Asana (n8n workflow only) |
| `ASANA_PROJECT_ID` | Optional | Asana project ID (n8n workflow only) |

---

## Known Limitations

1. **OpenRouter free tier**: Each free account has a limited token budget. If credits run out mid-run, the pipeline automatically falls back to rule-based extraction and continues without crashing.
2. **Rule-based fallback**: Reliably catches common transcript patterns. Less accurate on unusual or heavily informal transcript formats.
3. **Audio files**: Pipeline accepts `.txt` transcripts only. For audio input, transcribe first: `whisper audio.mp3 --output_format txt`
4. **Retell API**: Free tier does not support programmatic agent creation. Manual paste into Retell UI is the current approach.
5. **Windows __pycache__**: If you update `scripts/extractor.py`, always delete `scripts/__pycache__` before re-running to ensure Python loads the updated file.

---

## What I'd Improve with Production Access

- **Whisper integration**: Auto-transcribe audio files as a pipeline step before extraction
- **Supabase backend**: Replace file-based storage with a real database for querying, audit trail, and multi-user access
- **Retell API**: Full programmatic agent creation, versioning, and test call triggering
- **Confidence scoring**: Flag low-confidence LLM extractions for human review before saving
- **Webhook-driven ingestion**: Trigger pipeline automatically when a file lands in Google Drive or S3
- **Evaluation loop**: Replay test calls against generated agents and score routing accuracy
- **Multi-language support**: Extend extraction prompts to handle Spanish-language transcripts

---

## Submission Checklist

- [x] Pipeline A: Demo call → v1 account memo + agent spec (5 accounts)
- [x] Pipeline B: Onboarding → v2 memo + agent spec + changelog (5 accounts)
- [x] n8n workflow JSON export (`workflows/clara_pipeline.n8n.json`)
- [x] Versioning: v1 → v2 diffs and changelogs per account
- [x] Dashboard with interactive diff viewer (`dashboard/index.html`)
- [x] README with architecture, run instructions, known limitations
- [x] Zero-cost: OpenRouter free tier for LLM, rule-based fallback if credits exhausted
- [x] Reproducible on Windows, Mac, Linux — no pip installs, stdlib only
- [x] Works end-to-end: clone → set key → `python run_pipeline.py` → all outputs generated