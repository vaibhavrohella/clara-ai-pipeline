import os, json, re, sys, copy, urllib.request, urllib.error
from pathlib import Path

OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
MODEL = "anthropic/claude-haiku-4-5"

# ---------------------------------------------------------------------------
# LLM call — uses OpenRouter (free tier)
# ---------------------------------------------------------------------------
def call_llm(prompt: str, system: str = "") -> str:
    if not OPENROUTER_API_KEY:
        raise EnvironmentError("OPENROUTER_API_KEY not set.")
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    payload = {"model": MODEL, "max_tokens": 1500, "messages": messages}
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions", data=data,
        headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}",
                 "Content-Type": "application/json",
                 "HTTP-Referer": "https://github.com/clara-ai-pipeline",
                 "X-Title": "Clara AI Pipeline"},
        method="POST")
    try:
        with urllib.request.urlopen(req) as resp:
            result = json.loads(resp.read())
        return result["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"API {e.code}: {body}") from e

# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------
EXTRACTION_SYSTEM = """You are a precise data extraction assistant for a call-answering AI company.
Extract structured information ONLY from what is explicitly stated in the transcript.
Never hallucinate. If data is missing use null. Return ONLY valid JSON, no markdown fences."""

EXTRACTION_PROMPT = """Extract fields from this transcript and return as JSON:
{{
  "company_name": "string",
  "business_hours": {{"days": ["list"], "start": "HH:MM AM/PM", "end": "HH:MM AM/PM", "timezone": "string"}},
  "office_address": "string or null",
  "services_supported": ["list"],
  "emergency_definition": ["list of triggers"],
  "emergency_routing_rules": [{{"name": "string", "phone": "string", "order": 1, "timeout_minutes": 2}}],
  "fallback_after_emergency_fails": "string",
  "non_emergency_routing_rules": "string",
  "call_transfer_rules": {{"timeout_minutes": 2, "retries": 2, "message_if_fails": "string"}},
  "integration_constraints": ["list"],
  "special_routing_notes": ["list"],
  "questions_or_unknowns": ["list"],
  "notes": "string"
}}
TRANSCRIPT:
{transcript}"""

AGENT_SYSTEM = "You write voice AI agent prompts for home services answering. Return ONLY the system prompt text, no JSON."

AGENT_PROMPT = """Write a complete Retell agent system prompt for this account.
Rules:
- Business hours flow: greet → purpose → name+number → route/transfer → fallback → confirm → anything else → close
- After-hours: greet → confirm emergency → if emergency: name/number/address → transfer → fallback → assure followup → close
- Never mention function calls or software systems to callers
- Warm, professional tone. Only ask what is needed for routing.
Account:
{account_json}"""

UPDATE_SYSTEM = "Extract ONLY what changed. Return valid JSON: {\"changed_fields\":{...}, \"changelog_entries\":[\"Changed X from Y to Z\"]}. No markdown."

UPDATE_PROMPT = """Existing memo (v1):
{v1_memo}

Onboarding transcript:
{transcript}

Return JSON with changed_fields and changelog_entries only."""

# ---------------------------------------------------------------------------
# Rule-based fallback extractor
# ---------------------------------------------------------------------------
def rule_based_extract(transcript: str, account_id: str) -> dict:
    lines = transcript.strip().split("\n")
    company_name = None
    for line in lines[:5]:
        m = re.search(r"Account:\s*(.+)", line)
        if m:
            company_name = m.group(1).strip()
            break

    address_match = re.search(
        r"\d+\s+[\w\s]+(?:Street|Ave|Blvd|Road|Dr|Lane|Way|Pkwy|St)[^.\n]*", transcript)
    contact_pattern = re.findall(
        r"(?:call|contact|try|reach)\s+([\w\s]+?)[,\s]+(?:at\s+)?(\d{3}-\d{3}-\d{4})",
        transcript, re.IGNORECASE)
    emergency_contacts = [
        {"name": n.strip(), "phone": p, "order": i+1, "timeout_minutes": 2}
        for i, (n, p) in enumerate(contact_pattern[:3])
    ]
    software_match = re.search(
        r"(?:use|using)\s+([\w\s]+?)\s+for\s+(?:all\s+)?(?:job|project|dispatch|booking|scheduling)",
        transcript, re.IGNORECASE)
    constraints = []
    if software_match:
        sw = software_match.group(1).strip()
        constraints.append(f"Use {sw} for all job entries. Do not use any other system.")

    hours_match = re.search(
        r"(Monday|Mon)[\w\s,]+?(?:to|through)\s+(?:Saturday|Friday|Sunday)[,\s]+"
        r"(\d+(?::\d+)?)\s*(AM|PM)\s+to\s+(\d+(?::\d+)?)\s*(AM|PM)",
        transcript, re.IGNORECASE)

    return {
        "account_id": account_id,
        "company_name": company_name,
        "business_hours": {
            "days": ["Monday-Friday"],
            "start": (hours_match.group(2)+" "+hours_match.group(3)) if hours_match else None,
            "end":   (hours_match.group(4)+" "+hours_match.group(5)) if hours_match else None,
            "timezone": None
        },
        "office_address": address_match.group(0).strip() if address_match else None,
        "services_supported": [],
        "emergency_definition": ["See transcript for full emergency triggers"],
        "emergency_routing_rules": emergency_contacts,
        "fallback_after_emergency_fails": "Collect name, number, address. Guarantee callback.",
        "non_emergency_routing_rules": "Take message, call back next business day.",
        "call_transfer_rules": {"timeout_minutes": 2, "retries": 2,
                                "message_if_fails": "Unable to reach on-call. Information recorded."},
        "integration_constraints": constraints,
        "special_routing_notes": [],
        "questions_or_unknowns": ["Full details require manual review of transcript"],
        "notes": f"Rule-based extraction for {company_name}. Verify all fields."
    }


def rule_based_agent_prompt(memo: dict) -> str:
    company = memo.get("company_name", "our company")
    bh = memo.get("business_hours", {})
    days = bh.get("days", ["Monday-Friday"])
    days_str = ", ".join(days) if isinstance(days, list) else str(days)
    start = bh.get("start", "8:00 AM")
    end   = bh.get("end",   "5:00 PM")
    tz    = bh.get("timezone", "local time") or "local time"
    contacts = memo.get("emergency_routing_rules", [])
    c1 = contacts[0] if contacts else {"name": "on-call technician", "phone": "TBD", "timeout_minutes": 2}
    c2 = contacts[1] if len(contacts) > 1 else None
    fallback = memo.get("fallback_after_emergency_fails", "Someone will contact you as soon as possible.")
    constraints = memo.get("integration_constraints", [])
    c2_line = f"\n   If no answer, try {c2['name']} at {c2['phone']}." if c2 else ""
    constraint_lines = ("\n- " + "\n- ".join(constraints)) if constraints else ""

    return f"""You are a professional answering service agent for {company}. You are warm, efficient, and never mention internal systems or tools to callers.

== BUSINESS INFO ==
Company: {company}
Address: {memo.get("office_address", "N/A")}
Services: {", ".join(memo.get("services_supported", ["our services"])) or "our services"}
Business Hours: {days_str}, {start} to {end} {tz}

== OFFICE HOURS FLOW ==
1. Greet: "Thank you for calling {company}! My name is Clara, how can I help you today?"
2. Identify purpose of the call.
3. Collect caller's full name and best callback number.
4. Attempt transfer. Say: "Let me connect you now, please hold."
   - Transfer succeeds: confirm and close warmly.
   - Transfer fails: "I wasn't able to connect you right now. I've noted your information and someone will call you back shortly."
5. Ask: "Is there anything else I can help you with today?"
6. Close: "Thank you for calling {company}. Have a great day!"

== AFTER-HOURS FLOW ==
1. Greet: "Thank you for calling {company}. Our office is currently closed. My name is Clara — I'm here to help."
2. Ask: "Are you calling about an emergency situation?"

IF EMERGENCY:
3. Collect: full name, callback number, service address.
4. "I'm going to connect you with our on-call team right now."
5. Attempt transfer to {c1.get("name")} at {c1.get("phone")}. Wait {c1.get("timeout_minutes", 2)} minutes.{c2_line}
   If all fail: "{fallback}"
6. Ask: "Is there anything else I can help you with?"
7. Close warmly.

IF NOT EMERGENCY:
3. "I'd be happy to take a message for you."
4. Collect: full name, callback number, brief issue description.
5. "Someone from {company} will be in touch during business hours."
6. Ask: "Is there anything else I can help you with?"
7. Close warmly.

== TRANSFER PROTOCOL ==
- Always collect name and number BEFORE transferring.
- Announce: "Let me connect you now, please hold."
- If transfer fails: stay calm, assure callback, never create panic.

== CONSTRAINTS ==
- Never mention any software (ServiceTitan, Housecall Pro, ServiceTrade, AccuLynx, FieldEdge, etc.) to callers.
- Only ask for information needed to route the call.{constraint_lines}
"""


def rule_based_update_extract(transcript: str, v1_memo: dict):
    changes, entries = {}, []
    if re.search(r"(?:saturday|sunday)\s+hours", transcript, re.IGNORECASE):
        entries.append("Weekend hours added or modified")
    m = re.search(r"add\s+['\"]?(.+?)['\"]?\s+as (?:an )?emergency", transcript, re.IGNORECASE)
    if m:
        new_trigger = m.group(1).strip()
        existing = list(v1_memo.get("emergency_definition", []))
        changes["emergency_definition"] = existing + [new_trigger]
        entries.append(f"Emergency trigger added: {new_trigger}")
    m2 = re.search(r"(?:now|also|added|offering)\s+([\w\s]+?)(?:\s+to our|\s+as new)", transcript, re.IGNORECASE)
    if m2:
        new_svc = m2.group(1).strip()
        existing = list(v1_memo.get("services_supported", []))
        changes["services_supported"] = existing + [new_svc]
        entries.append(f"New service added: {new_svc}")
    # Phone number changes
    phone_changes = re.findall(
        r"(?:new (?:cell|number|phone)|number changed)[^\d]*(\d{3}-\d{3}-\d{4})", transcript, re.IGNORECASE)
    if phone_changes:
        entries.append(f"Phone number update detected: {phone_changes[0]}")
    if not entries:
        entries = ["No automated changes detected. Manual review of onboarding transcript recommended."]
    return changes, entries

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def deep_merge(base: dict, updates: dict):
    for k, v in updates.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            deep_merge(base[k], v)
        else:
            base[k] = v

def build_agent_spec(memo: dict, system_prompt: str, version: str) -> dict:
    bh = memo.get("business_hours", {})
    return {
        "agent_name": f"{memo.get('company_name', 'Unknown')} - Clara Agent",
        "version": version,
        "voice_style": "professional-warm",
        "voice_id": "11labs-Adrian",
        "language": "en-US",
        "system_prompt": system_prompt,
        "key_variables": {
            "company_name": memo.get("company_name"),
            "timezone": bh.get("timezone"),
            "business_hours_start": bh.get("start"),
            "business_hours_end": bh.get("end"),
            "business_days": bh.get("days"),
            "office_address": memo.get("office_address"),
            "emergency_contacts": memo.get("emergency_routing_rules", []),
        },
        "tool_invocation_placeholders": [
            {"tool": "transfer_call", "trigger": "emergency confirmed or transfer requested"},
            {"tool": "log_message",   "trigger": "non-emergency or after-hours message taken"},
        ],
        "call_transfer_protocol": {
            "method": "warm_transfer",
            "announce_transfer": True,
            "transfer_timeout_seconds": (memo.get("call_transfer_rules") or {}).get("timeout_minutes", 2) * 60,
            "retries": (memo.get("call_transfer_rules") or {}).get("retries", 2),
            "message_on_failure": (memo.get("call_transfer_rules") or {}).get(
                "message_if_fails",
                "I was unable to reach our on-call technician. Your information is recorded and someone will call you back shortly."),
        },
        "fallback_protocol": {
            "collect": ["full_name", "callback_number", "service_address"],
            "assurance_message": "Your information has been recorded and our team will contact you very soon.",
        },
        "retell_manual_import_instructions": [
            "1. Log into Retell dashboard at https://app.retellai.com",
            "2. Click 'Create Agent'",
            "3. Paste the 'system_prompt' field into the System Prompt box",
            "4. Set voice to 11labs-Adrian or preferred voice",
            "5. Configure call transfer numbers from key_variables.emergency_contacts",
            "6. Save and test the agent",
        ]
    }

# ---------------------------------------------------------------------------
# Pipeline A
# ---------------------------------------------------------------------------
def process_demo_call(transcript_path: Path, account_id: str, base_dir: Path) -> dict:
    base_dir = Path(base_dir)
    out_dir = base_dir / "outputs" / "accounts" / account_id / "v1"
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"  [Pipeline A] Processing {account_id} from {transcript_path.name}")
    print(f"    → Output dir: {out_dir}")
    transcript = transcript_path.read_text(encoding="utf-8")

    # --- Extract memo ---
    memo = None
    if OPENROUTER_API_KEY:
        print("    → Extracting memo via LLM...")
        try:
            raw = call_llm(EXTRACTION_PROMPT.format(transcript=transcript), system=EXTRACTION_SYSTEM)
            raw = re.sub(r"```(?:json)?", "", raw).strip().rstrip("`").strip()
            memo = json.loads(raw)
            print("    → LLM extraction succeeded.")
        except Exception as e:
            print(f"    ⚠ LLM failed: {e}")
            print("    → Falling back to rule-based extraction.")
            memo = None

    if memo is None:
        memo = rule_based_extract(transcript, account_id)
        print("    → Rule-based extraction complete.")

    memo["account_id"] = account_id
    memo["version"] = "v1"

    # --- Generate agent prompt ---
    agent_prompt = None
    if OPENROUTER_API_KEY:
        print("    → Generating agent prompt via LLM...")
        try:
            agent_prompt = call_llm(AGENT_PROMPT.format(account_json=json.dumps(memo, indent=2)), system=AGENT_SYSTEM)
            print("    → LLM prompt generation succeeded.")
        except Exception as e:
            print(f"    ⚠ LLM prompt failed: {e}")
            agent_prompt = None

    if agent_prompt is None:
        agent_prompt = rule_based_agent_prompt(memo)

    agent_spec = build_agent_spec(memo, agent_prompt, "v1")

    memo_path  = out_dir / "account_memo.json"
    agent_path = out_dir / "agent_spec.json"
    with open(memo_path,  "w", encoding="utf-8") as f:
        json.dump(memo, f, indent=2)
    with open(agent_path, "w", encoding="utf-8") as f:
        json.dump(agent_spec, f, indent=2)

    print(f"    ✓ Saved: {memo_path}")
    print(f"    ✓ Saved: {agent_path}")
    return {"memo": memo, "agent_spec": agent_spec}


# ---------------------------------------------------------------------------
# Pipeline B
# ---------------------------------------------------------------------------
def process_onboarding_call(transcript_path: Path, account_id: str, base_dir: Path) -> dict:
    base_dir = Path(base_dir)
    outputs_dir  = base_dir / "outputs" / "accounts"
    changelog_dir = base_dir / "changelog"
    changelog_dir.mkdir(parents=True, exist_ok=True)

    print(f"  [Pipeline B] Processing {account_id} from {transcript_path.name}")

    v1_memo_path = outputs_dir / account_id / "v1" / "account_memo.json"
    if not v1_memo_path.exists():
        print(f"    ⚠ No v1 memo found. Run Pipeline A first.")
        return {}

    with open(v1_memo_path, encoding="utf-8") as f:
        v1_memo = json.load(f)

    transcript = transcript_path.read_text(encoding="utf-8")

    # --- Extract changes ---
    changes, changelog_entries = None, None
    if OPENROUTER_API_KEY:
        print("    → Extracting updates via LLM...")
        try:
            raw = call_llm(
                UPDATE_PROMPT.format(v1_memo=json.dumps(v1_memo, indent=2), transcript=transcript),
                system=UPDATE_SYSTEM)
            raw = re.sub(r"```(?:json)?", "", raw).strip().rstrip("`").strip()
            result = json.loads(raw)
            changes = result.get("changed_fields", {})
            changelog_entries = result.get("changelog_entries", [])
            print("    → LLM update extraction succeeded.")
        except Exception as e:
            print(f"    ⚠ LLM update failed: {e}")
            changes, changelog_entries = None, None

    if changes is None:
        print("    → Rule-based update extraction...")
        changes, changelog_entries = rule_based_update_extract(transcript, v1_memo)

    v2_memo = copy.deepcopy(v1_memo)
    deep_merge(v2_memo, changes)
    v2_memo["version"] = "v2"

    # --- Generate v2 agent prompt ---
    agent_prompt = None
    if OPENROUTER_API_KEY:
        try:
            print("    → Generating v2 agent prompt via LLM...")
            agent_prompt = call_llm(AGENT_PROMPT.format(account_json=json.dumps(v2_memo, indent=2)), system=AGENT_SYSTEM)
        except Exception as e:
            print(f"    ⚠ LLM v2 prompt failed: {e}")
            agent_prompt = None

    if agent_prompt is None:
        agent_prompt = rule_based_agent_prompt(v2_memo)

    v2_agent_spec = build_agent_spec(v2_memo, agent_prompt, "v2")

    out_dir = outputs_dir / account_id / "v2"
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "account_memo.json", "w", encoding="utf-8") as f:
        json.dump(v2_memo, f, indent=2)
    with open(out_dir / "agent_spec.json", "w", encoding="utf-8") as f:
        json.dump(v2_agent_spec, f, indent=2)

    changelog = {
        "account_id": account_id,
        "company_name": v2_memo.get("company_name"),
        "from_version": "v1",
        "to_version": "v2",
        "changes": changelog_entries,
        "diff_summary": changes
    }
    with open(changelog_dir / f"{account_id}_changelog.json", "w", encoding="utf-8") as f:
        json.dump(changelog, f, indent=2)

    print(f"    ✓ Saved v2 memo, agent spec, changelog for {account_id}")
    return {"v2_memo": v2_memo, "v2_agent_spec": v2_agent_spec, "changelog": changelog}