# Incoming Request Processing Workflow
### Agentic AI Proof of Concept — Firstsource Solutions

**Author:** Rasamsetty Kasi Annapurna
**Role Applied For:** Agentic AI Engineer
**Stack:** Python · Streamlit · Groq (Llama-3.3-70B) · SQLite · Pandas

---

## 1. Problem Understanding

Incoming customer requests — complaints, enquiries, and service requests — currently rely on a human reading each message, deciding what it is, how urgent it is, and what to do next. That works at low volume, but it doesn't scale, and it produces three concrete problems:

- **No consistency** — two agents can read the same complaint and assign it different urgency.
- **No explainability** — the reasoning behind a routing decision lives in someone's head, not in a record.
- **No resilience** — if the process depends on a single point of judgment (or a single AI model), it has no fallback when that point fails.

This POC addresses all three by building an agent that classifies, prioritizes, and responds to a request automatically — and that keeps working even when its primary reasoning engine doesn't.

## 2. Solution Overview

The system is a Streamlit application that takes a raw customer request (pasted email or message text) and runs it through an **agentic decision pipeline**:

1. The request is sent to a **Groq-hosted LLM (Llama-3.3-70B-Versatile)**, prompted to return strict JSON: classification, urgency, confidence score, reasoning, recommended actions, and a drafted customer response.
2. If the LLM call fails, times out, or returns output that doesn't parse as valid JSON, the system **automatically falls back to a deterministic rule-based engine** — keyword and sentiment matching — so the pipeline never stalls waiting on an external API.
3. Every outcome, regardless of which engine produced it, is logged to a local **SQLite audit trail** with a timestamp, so every decision the agent makes is traceable after the fact.
4. A second dashboard tab surfaces live operational metrics — volume, high-priority count, average confidence, and category distribution — plus a one-click CSV export of the full audit log.

The core design principle is: **an agent should be judged on whether it keeps working under failure, not just on how smart it is when everything goes right.**

## 3. Architecture

```
Customer Request (email / message)
            |
            v
     Streamlit Frontend
            |
            v
       Agentic Core  ─────────────── decision layer
       /            \
      v               v
 Groq LLM Layer   Self-Rescue Rule Engine
 (primary path)   (fallback — activates only
                    if the LLM call fails or
                    returns malformed output)
       \            /
        v          v
   Classification & Urgency
   (Complaint / Enquiry / Service Request)
            |
            v
     SQLite Audit Trail
       /            \
      v              v
 Auto Response   Live Ops Dashboard
```

**Why a fallback engine, not just error handling?**
A `try/except` that shows an error message stops the workflow. A fallback engine keeps the workflow *running* — the customer still gets classified and routed, just via a simpler, deterministic path, and the system logs which engine handled it so a human can review low-confidence cases later. That distinction — degrade gracefully instead of stopping — is the actual point of the POC.

## 4. Key Design Decisions

| Decision | Reasoning |
|---|---|
| **Strict JSON-only prompting** | Forces the LLM into a predictable, parseable contract. Any deviation (extra prose, markdown fences) is caught and treated as a failure that triggers the fallback, rather than silently breaking downstream code. |
| **Rule-based fallback instead of a second LLM call/retry** | A second LLM call still depends on the same external API being up. A local, dependency-free rule engine guarantees the system responds even during a full outage. |
| **SQLite over an external DB** | For a POC, a zero-setup embedded database keeps the demo self-contained and reviewable without provisioning infrastructure, while still proving the audit-trail concept. |
| **Confidence score surfaced, not hidden** | Every result includes a confidence value so a human reviewer can tell at a glance which cases the agent was sure about and which ones deserve a second look — this is what makes the system auditable rather than a black box. |
| **Three-way classification (Complaint / Enquiry / Service Request)** | Chosen because it maps directly onto distinct downstream actions (escalate vs. auto-reply vs. route-and-track), rather than being an arbitrary label set. |

## 5. Setup & Run Instructions

**Requirements:** Python 3.9+, a Groq API key ([console.groq.com](https://console.groq.com))

```bash
# 1. Clone / unzip the project, then install dependencies
pip install streamlit groq pandas

# 2. Set your Groq API key as an environment variable (do not hardcode it)
export GROQ_API_KEY="your_key_here"        # macOS/Linux
setx GROQ_API_KEY "your_key_here"          # Windows

# 3. Run the app
streamlit run app.py
```

The app will open at `http://localhost:8501`. Paste any customer request text into the input box and click **Process with Agentic AI** to see the full classification, reasoning, and generated response. Switch to the **Operations Dashboard** tab to view aggregate metrics and export the audit log.

> **Note on secrets:** the reference implementation should read the key via `os.environ["GROQ_API_KEY"]` rather than a literal string in source, so the code can be shared or version-controlled safely.

## 6. Limitations & Future Improvements

Being transparent about scope, since a real production system would need more:

- **Rule engine is keyword-based**, so it can miss nuance (e.g., a politely-worded complaint) that the LLM would catch. A future version could use a lightweight local classifier (e.g., a fine-tuned distilled model) as the fallback instead of pure keyword matching.
- **Confidence scores from the LLM are self-reported**, not independently calibrated — a production system would benchmark them against human-labeled outcomes over time.
- **No authentication or multi-tenant support** — fine for a POC demo, not for shared deployment.
- **SQLite is single-file and local** — a production version would move to a managed database with concurrent write support.
- **Next step:** wire the "Actions Taken" output into real downstream systems (ticketing tools, CRM, escalation queues) instead of just displaying them, turning this from a classifier into a true end-to-end automation.

## 7. What This POC Demonstrates

Beyond the classification task itself, this build is meant to show:
- Designing for **failure modes**, not just the happy path.
- Making agent decisions **explainable and logged**, not opaque.
- Keeping the system **operationally observable** through a live dashboard, treating this as something an ops team could actually run, not just a one-off script.

---
*Built for the Firstsource Solutions Agentic AI Engineer POC assignment.*
