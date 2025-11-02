import os
import json
import time
import requests
from openai import OpenAI

# -----------------------------
# CONFIG
# -----------------------------
SUPERMEMORY_API_KEY = "sm_r6yBirPQVDPpFxkGaLdWzz_dLmcyiOoEwxOqxxjwgrMayqkoWqtJkEnSGNcQtlNPXXcWmeTnzlKCocuXxWgcgFn"
OPENAI_API_KEY = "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"

SUPERMEMORY_BASE_URL = "https://api.supermemory.ai/v3"
CONTAINER_TAG = "company_performance_memory"

HEADERS = {
    "Authorization": f"Bearer {SUPERMEMORY_API_KEY}",
    "Content-Type": "application/json"
}

client = OpenAI(api_key=OPENAI_API_KEY)


# -----------------------------
# STEP 1: Load JSON Data
# -----------------------------
def load_weekly_data(folder="."):
    docs = []
    for fname in sorted(os.listdir(folder)):
        if fname.startswith("week") and fname.endswith(".json"):
            with open(os.path.join(folder, fname), "r", encoding="utf-8") as f:
                data = json.load(f)

            content_parts = []

            # Slack / Messages
            for m in data.get("messages", []):
                content_parts.append(f"[Message] {m['sender']} → {m['receiver']}: {m['content']}")

            # JIRA tickets
            for t in data.get("jira_tickets", []):
                content_parts.append(f"[JIRA] {t['id']} assigned to {t['assignee']} - {t['status']} - {t['description']}")

            # Meetings
            for mt in data.get("meetings", []):
                content_parts.append(f"[Meeting] {mt['topic']} Participants: {', '.join(mt['participants'])}. Notes: {mt.get('notes', '')}")

            # Emails
            for e in data.get("emails", []):
                to_field = e.get("to")
                to_list = to_field if isinstance(to_field, list) else [to_field] if to_field else []
                content_parts.append(f"[Email] {e['from']} → {', '.join(to_list)} | Subject: {e['subject']} | Body: {e['body']}")

            content = "\n".join(content_parts)
            metadata = {"source_file": fname, "week": data.get("week", fname.replace(".json", ""))}
            tags = ["performance_data", metadata["week"]]

            docs.append({"content": content, "metadata": metadata, "tags": tags})

    print(f"Loaded {len(docs)} weekly files for ingestion.")
    return docs


# -----------------------------
# STEP 2: Ingest to Supermemory
# -----------------------------
def ingest_to_supermemory(documents):
    url = f"{SUPERMEMORY_BASE_URL}/documents"

    formatted_docs = []
    for doc in documents:
        formatted_docs.append({
            "text": doc["content"],             # <-- 'text' not 'content'
            "container_tag": CONTAINER_TAG,     # <-- singular, not plural
            "metadata": doc.get("metadata", {}),
            "tags": doc.get("tags", [])
        })

    payload = {"documents": formatted_docs}

    print(f"Sending {len(formatted_docs)} documents to Supermemory...")

    resp = requests.post(url, headers=HEADERS, json=payload)

    if resp.status_code != 200:
        print("Error:", resp.status_code, resp.text)
        resp.raise_for_status()

    print("Ingestion completed successfully.")
    return resp.json()




# -----------------------------
# STEP 3: Wait until ingestion completes
# -----------------------------
def wait_for_ingestion():
    print("Waiting for Supermemory ingestion to finish...")
    time.sleep(10)  # typically ingestion takes a few seconds
    # optionally, call /get-processing-documents to verify
    url = f"{SUPERMEMORY_BASE_URL}/documents/processing"
    resp = requests.get(url, headers=HEADERS)
    if resp.status_code == 200:
        processing = resp.json().get("processingCount", 0)
        while processing > 0:
            print(f"{processing} documents still processing...")
            time.sleep(5)
            resp = requests.get(url, headers=HEADERS)
            processing = resp.json().get("processingCount", 0)
    print("All documents processed successfully.")


# -----------------------------
# STEP 4: Query and retrieve summarized memory
# -----------------------------
def query_supermemory(query):
    url = f"{SUPERMEMORY_BASE_URL}/query"
    body = {
        "query": query,
        "containerTags": [CONTAINER_TAG],
        "topK": 10
    }
    resp = requests.post(url, headers=HEADERS, json=body)
    resp.raise_for_status()
    results = resp.json()
    combined_text = "\n".join([r["content"] for r in results.get("results", [])])
    return combined_text


# -----------------------------
# STEP 5: Generate report using AI
# -----------------------------
def generate_ai_report(memory_text):
    system_prompt = """
You are an AI analyst that creates an organizational performance report
based on Supermemory data. Analyze collaboration, task completion,
communication clarity, and meeting engagement. Include:
- Overall collaboration score
- Department-wise performance (FE, BE, AI, QA)
- Communication sentiment trends
- Leadership involvement (CEO + Managers)
- HR observations if any
- Final rating (0–10) with justification
Output in a concise, readable executive summary format.
    """

    prompt = f"Here is the extracted team data:\n{memory_text}\n\nGenerate the performance report."

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ],
        temperature=0.5,
    )

    report_text = response.choices[0].message.content
    return report_text


# -----------------------------
# MAIN
# -----------------------------
if __name__ == "__main__":
    # Step 1: Load & prepare data
    docs = load_weekly_data(".")
    # Step 2: Ingest into Supermemory
    ingest_to_supermemory(docs)
    # Step 3: Wait for processing
    wait_for_ingestion()
    # Step 4: Query summarized content
    memory_text = query_supermemory("Summarize all activity, communication, and progress over 6 weeks.")
    # Step 5: Generate AI-driven performance report
    report = generate_ai_report(memory_text)

    with open("performance_report.txt", "w", encoding="utf-8") as f:
        f.write(report)

    print("\n Performance report generated successfully:")
    print(report)
