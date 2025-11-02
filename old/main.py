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
    reports = {}
    for user in employees:
        context = query_user_context(user)
        report = analyze_performance_with_ai(user, context)
        reports[user] = report
    generate_report(reports)
    return reports

# ========= EXAMPLE USAGE =========
if __name__ == "__main__":
    # Example: Employees to evaluate
    employees = ["Jane Doe", "John Smith", "Aarav Patel"]

    # Optional: ingest data first (you’ll have separate ETL for this)
    # ingest_to_supermemory(preprocessed_documents)

    # Generate AI-driven reports
    all_reports = run_supermemory_core_pipeline(employees)
    for e, r in all_reports.items():
        print(f"\n--- {e} ---\n{r}\n")
