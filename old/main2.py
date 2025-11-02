# supermemory_core_pipeline.py
import os
import requests
import json
from datetime import datetime, timedelta
from openai import OpenAI

# ========= CONFIG =========
SUPERMEMORY_API_KEY = "sm_r6yBirPQVDPpFxkGaLdWzz_dLmcyiOoEwxOqxxjwgrMayqkoWqtJkEnSGNcQtlNPXXcWmeTnzlKCocuXxWgcgFn"
SUPERMEMORY_BASE_URL = "https://api.supermemory.ai/v3"
CONTAINER_TAG = "company_performance_memory"

OPENAI_API_KEY = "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"
client = OpenAI(api_key=OPENAI_API_KEY)

HEADERS = {
    "Authorization": f"Bearer {SUPERMEMORY_API_KEY}",
    "Content-Type": "application/json"
}

# ========= STEP 1: INGEST DATA =========
def ingest_to_supermemory(documents):
    """Send preprocessed company data (Slack, Jira, Meetings, etc.) to Supermemory."""
    url = f"{SUPERMEMORY_BASE_URL}/memories"
    payload = {
        "documents": [
            {
                "content": d["content"],
                "containerTag": CONTAINER_TAG,
                "metadata": d.get("metadata", {}),
                "tags": d.get("tags", [])
            }
            for d in documents
        ]
    }
    resp = requests.post(url, headers=HEADERS, json=payload)
    resp.raise_for_status()
    print(f"Ingested {len(documents)} documents into Supermemory.")
    return resp.json()

def load_weekly_jsons(folder="."):
    """Read and format all weekly JSON files (week1.json ... week6.json)."""
    documents = []
    for file in sorted(os.listdir(folder)):
        if file.startswith("week") and file.endswith(".json"):
            path = os.path.join(folder, file)
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)

            # Convert all sections to a unified text block
            text_block = ""
            if "messages" in data:
                for m in data["messages"]:
                    text_block += f"[Message] {m.get('sender')} → {m.get('receiver')}: {m.get('content')}\n"
            if "jira_tickets" in data:
                for t in data["jira_tickets"]:
                    text_block += f"[JIRA] {t.get('id')} | {t.get('assignee')} | {t.get('status')} | {t.get('hours')}h\n"
            if "meetings" in data:
                for mt in data["meetings"]:
                    text_block += f"[Meeting] {mt.get('topic')} | Participants: {', '.join(mt.get('participants', []))}\n"
            if "emails" in data:
                for e in data["emails"]:
                    text_block += f"[Email] {e.get('from')} → {', '.join(e.get('to', []))}: {e.get('subject')}\n"

            documents.append({
                "content": text_block,
                "metadata": {"source": file, "week": data.get("week", "")},
                "tags": ["performance", "communication"]
            })
    print(f"Loaded {len(documents)} weekly JSON documents.")
    return documents

# ========= STEP 2: QUERY SUPERMEMORY =========
def query_user_context(user_name, timeframe_days=30):
    """Get recent semantic context for a user from Supermemory."""
    since = (datetime.utcnow() - timedelta(days=timeframe_days)).isoformat() + "Z"
    query_payload = {
        "q": f"Recent work, meetings, and collaboration for {user_name} since {since}",
        "containerTag": CONTAINER_TAG,
        "limit": 50
    }
    resp = requests.post(f"{SUPERMEMORY_BASE_URL}/search", headers=HEADERS, json=query_payload)
    resp.raise_for_status()
    results = resp.json().get("results", [])
    if not results:
        return ""
    print(f"Retrieved {len(results)} relevant memories for {user_name}")
    combined_context = "\n\n".join([r.get("content", "") for r in results])
    return combined_context

# ========= STEP 3: AI PERFORMANCE ANALYSIS =========
def analyze_performance_with_ai(user_name, context):
    """Use an LLM to analyze performance from Supermemory context."""
    if not context.strip():
        return f"No recent data found for {user_name}."

    prompt = f"""
    You are an HR performance analyst AI.

    Using the following organizational data from Supermemory (messages, Jira tickets, meetings, and emails),
    assess the performance of {user_name} over the past month.

    Focus on:
    - Collaboration & Communication
    - Initiative & Problem-Solving
    - Leadership & Influence
    - Consistency & Reliability

    Give scores from 0 to 5 in each category, justify briefly, and end with a concise performance summary.

    Context:
    {context}
    """

    completion = client.chat.completions.create(
        model="gpt-5",
        messages=[
            {"role": "system", "content": "You are an expert HR performance evaluator."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.4
    )
    return completion.choices[0].message.content

# ========= STEP 4: GENERATE REPORT =========
def generate_report(employee_reports, output_file="supermemory_performance_report.txt"):
    with open(output_file, "w", encoding="utf-8") as f:
        for employee, report in employee_reports.items():
            f.write(f"===========================\nEmployee: {employee}\n===========================\n\n")
            f.write(report + "\n\n")
    print(f"Report saved as {output_file}")

# ========= MAIN PIPELINE =========
def run_supermemory_core_pipeline(employees):
    # Step 1: Load and ingest data
    documents = load_weekly_jsons(".")
    if documents:
        ingest_to_supermemory(documents)

    # Step 2: Analyze each employee
    reports = {}
    for user in employees:
        context = query_user_context(user)
        report = analyze_performance_with_ai(user, context)
        reports[user] = report
    generate_report(reports)
    return reports

# ========= EXAMPLE USAGE =========
if __name__ == "__main__":
    employees = [
        "CEO",
        "Manager_FE", "Manager_BE", "Manager_AI", "Manager_QA", "HR",
        "FE_Dev1", "FE_Dev2", "FE_Dev3", "FE_Dev4", "FE_Dev5",
        "BE_Dev1", "BE_Dev2", "BE_Dev3", "BE_Dev4", "BE_Dev5",
        "AI_Dev1", "AI_Dev2", "AI_Dev3", "AI_Dev4", "AI_Dev5",
        "QA_Dev1", "QA_Dev2", "QA_Dev3", "QA_Dev4", "QA_Dev5"
    ]

    all_reports = run_supermemory_core_pipeline(employees)

    for e, r in all_reports.items():
        print(f"\n--- {e} ---\n{r}\n")
