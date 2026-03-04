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
         │     ├─ Extraction: LLM (Claude Haiku) OR rule-based fallback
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
- Uses `claude-haiku-4-5` — the cheapest Claude model (~$0.001 per call)
- 5 demo + 5 onboarding calls = ~10 LLM calls total, costs cents
- **Full fallback**: if `ANTHROPIC_API_KEY` is not set, rule-based extraction + template generation runs instead (truly zero cost)

**n8n workflow** (`workflows/clara_pipeline.n8n.json`) mirrors the Python pipeline and can be used as the production orchestrator.

---

## How to Run Locally

### Prerequisites

- Python 3.8+
- No additional pip installs required (uses only stdlib + urllib)

### 1. Clone the repo

```bash
git clone https://github.com/YOUR_USERNAME/clara-ai-pipeline
cd clara-ai-pipeline
```

### 2. (Optional) Set your Anthropic API key for LLM extraction

Get a free API key at [console.anthropic.com](https://console.anthropic.com).
Free-tier credits are available on signup.

```bash
export ANTHROPIC_API_KEY=sk-ant-...
```

If you skip this step, the pipeline runs in **rule-based mode** — still fully functional, outputs still generated.

### 3. Run the full pipeline

```bash
python run_pipeline.py
```

This processes all 5 demo calls (Pipeline A) and all 5 onboarding calls (Pipeline B).

### 4. Run options

```bash
# Only Pipeline A (demo → v1)
python run_pipeline.py --pipeline A

# Only Pipeline B (onboarding → v2)
python run_pipeline.py --pipeline B

# Single account
python run_pipeline.py --account acct001

# Single account, only onboarding update
python run_pipeline.py --account acct003 --pipeline B
```

### 5. Plug in your own dataset

Drop transcript `.txt` files into:
- `dataset/demo/demo_acctXXX.txt`
- `dataset/onboarding/onboard_acctXXX.txt`

Add your accounts to the `ACCOUNT_MANIFEST` dict in `run_pipeline.py`:

```python
ACCOUNT_MANIFEST = {
    "acct006": {
        "company": "Your Company Name",
        "demo": "demo_acct006.txt",
        "onboarding": "onboard_acct006.txt",
    },
    ...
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
| `fallback_after_emergency_fails` | What to say/do if all contacts fail |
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

## n8n Workflow Setup

### Option A: Run with n8n (Docker)

```bash
# Start n8n locally
docker run -it --rm \
  --name n8n \
  -p 5678:5678 \
  -v ~/.n8n:/home/node/.n8n \
  -v $(pwd):/data \
  -e ANTHROPIC_API_KEY=$ANTHROPIC_API_KEY \
  n8nio/n8n

# Open http://localhost:5678
```

Import workflow:
1. Open n8n UI
2. Click **Import** → upload `workflows/clara_pipeline.n8n.json`
3. Set credentials: Anthropic API key in Credentials panel
4. Activate workflow

Trigger Pipeline A:
```bash
curl -X POST http://localhost:5678/webhook/pipeline-a \
  -H "Content-Type: application/json" \
  -d '{"account_id":"acct001","transcript_text":"..."}'
```

### Option B: Run Python directly (simpler)

See "How to Run Locally" above. The Python scripts are the source of truth.

---

## Retell Setup

1. Create free account at [retellai.com](https://retellai.com)
2. Retell's free tier may not support programmatic agent creation via API
3. **Manual import steps** (included in every `agent_spec.json`):
   - Log into Retell dashboard
   - Click **Create Agent**
   - Paste the `system_prompt` field into the System Prompt box
   - Set voice to `11labs-Adrian` or your preference
   - Configure call transfer numbers from `key_variables.emergency_contacts`
   - Save and run a test call

If Retell API access becomes available, replace the manual step with:
```python
import requests
requests.post("https://api.retellai.com/create-agent",
  headers={"Authorization": f"Bearer {RETELL_API_KEY}"},
  json={"system_prompt": spec["system_prompt"], ...})
```

---

## Dashboard

Open `dashboard/index.html` in any browser — no server needed.

Shows:
- All 5 accounts with v1/v2 status
- Services, hours, timezone per account
- Interactive v1→v2 diff viewer per account
- Summary metrics

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | Optional | Claude API key. If absent, rule-based mode runs. |
| `ASANA_API_KEY` | Optional | For task creation in Asana (n8n only) |
| `ASANA_PROJECT_ID` | Optional | Asana project ID for task creation |

---

## Known Limitations

1. **Rule-based extraction** is a best-effort fallback — it catches common patterns but won't handle unusual transcript formats without adjustment.
2. **LLM extraction with real API key** gives significantly better results, especially for complex routing rules.
3. **Audio files**: Pipeline accepts transcripts only. For audio, run Whisper locally first: `whisper audio.mp3 --output_format txt`
4. **Retell API**: Free tier limitations prevent fully automated agent creation. Manual import via UI is the current approach.
5. **Asana integration**: Requires separate Asana API key (free account). Optional.

---

## What I'd Improve with Production Access

- **Whisper integration**: Auto-transcribe audio files before extraction
- **Supabase backend**: Replace file-based storage with Supabase for real-time querying and a proper audit trail
- **Retell API**: Full programmatic agent creation, activation, and testing
- **Confidence scoring**: Flag low-confidence extractions for human review
- **Webhook-driven**: Trigger pipeline automatically when a file lands in a cloud folder (Google Drive webhook → n8n)
- **Evaluation loop**: Replay test calls against generated agents and score results
- **Multi-language**: Extend to Spanish-language transcripts

---

## Submission Checklist

- [x] Pipeline A: Demo call → v1 account memo + agent spec (5 accounts)
- [x] Pipeline B: Onboarding → v2 memo + agent spec + changelog (5 accounts)
- [x] n8n workflow JSON export
- [x] Versioning: v1 → v2 diffs and changelogs
- [x] Dashboard with diff viewer
- [x] README with architecture, run instructions, known limitations
- [x] Zero-cost constraint respected (LLM optional, rule-based fallback always available)
- [x] Reproducible: clone → run → outputs generated
