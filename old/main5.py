import os
import json
import requests
from datetime import datetime, timedelta
from openai import OpenAI

# ================= CONFIG =================






SUPERMEMORY_API_KEY = "sm_r6yBirPQVDPpFxkGaLdWzz_dLmcyiOoEwxOqxxjwgrMayqkoWqtJkEnSGNcQtlNPXXcWmeTnzlKCocuXxWgcgFn"
OPENAI_API_KEY = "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"



SUPERMEMORY_BASE_URL = "https://api.supermemory.ai/v3"
CONTAINER_TAG = "company_performance_memory"


client = OpenAI(api_key=OPENAI_API_KEY)

HEADERS = {
    "Authorization": f"Bearer {SUPERMEMORY_API_KEY}",
    "Content-Type": "application/json"
}

# ================= STEP 1: INGEST RAW FILES =================
# def ingest_raw_files_to_supermemory(folder="."):
#     """
#     Reads week1.json ... week6.json and uploads directly to Supermemory.
#     """
#     url = f"{SUPERMEMORY_BASE_URL}/documents"
#     documents = []

#     for i in range(1, 7):
#         fname = f"week{i}.json"
#         path = os.path.join(folder, fname)
#         if not os.path.exists(path):
#             print(f"{fname} not found, skipping.")
#             continue

#         with open(path, "r", encoding="utf-8") as f:
#             raw_data = f.read()

#         documents.append({
#             "content": raw_data,
#             "container_tag": CONTAINER_TAG,
#             "metadata": {"source_file": fname, "week": f"week{i}"},
#             "tags": [f"week{i}", "performance_data"]
#         })

#     if not documents:
#         print("No valid JSON files found.")
#         return None

#     payload = {"documents": documents}
#     print(f"Uploading {len(documents)} raw JSON files to Supermemory...")

#     resp = requests.post(url, headers=HEADERS, json=payload)
#     print(resp.text)
#     if resp.status_code != 200:
#         print(f"Error {resp.status_code}: {resp.text}")
#         resp.raise_for_status()

#     print("Successfully ingested raw files into Supermemory.")
#     return resp.json()



# def ingest_raw_files_to_supermemory(folder="."):
    # url = f"{SUPERMEMORY_BASE_URL}/documents"
    # documents = []

    # for i in range(1, 7):
    #     fname = f"week{i}.json"
    #     path = os.path.join(folder, fname)
    #     if not os.path.exists(path):
    #         print(f"{fname} not found, skipping.")
    #         continue

    #     with open(path, "r", encoding="utf-8") as f:
    #         raw_data = f.read()

    #     if not raw_data.strip():
    #         print(f"{fname} is empty, skipping.")
    #         continue

    #     documents.append({
    #         "content": raw_data,
    #         "container_tag": CONTAINER_TAG,
    #         "metadata": {"source_file": fname, "week": f"week{i}"},
    #         "tags": [f"week{i}", "performance_data"]
    #     })

    # if not documents:
    #     print("No valid JSON files found for ingestion.")
    #     return None

    # payload = {"documents": documents}
    # print(f"Uploading {len(documents)} raw JSON files to Supermemory...")

    # resp = requests.post(url, headers=HEADERS, json=payload)
    # print(resp.status_code, resp.text)
    # if resp.status_code != 200:
    #     resp.raise_for_status()

    # print("Successfully ingested raw files into Supermemory.")
    # return resp.json()
    # url = f"{SUPERMEMORY_BASE_URL}/memories"
    # documents = []

    # for i in range(1, 7):
    #     fname = f"week{i}.json"
    #     path = os.path.join(folder, fname)
    #     if not os.path.exists(path):
    #         print(f"{fname} not found, skipping.")
    #         continue

    #     with open(path, "r", encoding="utf-8") as f:
    #         raw_text = f.read().strip()
    #     if not raw_text:
    #         print(f"{fname} is empty, skipping.")
    #         continue

    #     documents.append({
    #         "content": raw_text,
    #         "containerTag": CONTAINER_TAG,
    #         "metadata": {"source_file": fname, "week": f"week{i}"},
    #         "tags": [f"week{i}", "performance_data"]
    #     })

    # if not documents:
    #     print("No documents to ingest.")
    #     return None

    # payload = {"memories": documents}
    # print(f"Uploading {len(documents)} items to Supermemory...")

    # resp = requests.post(url, headers=HEADERS, json=payload)
    # print(resp.status_code, resp.text)
    # if resp.status_code != 200:
    #     resp.raise_for_status()

    # print("Ingestion successful.")
    # return resp.json()

def load_weekly_files(data_dir="."):
    
    docs = []
    for i in range(1, 7):
        file_path = os.path.join(data_dir, f"week{i}.json")
        if os.path.exists(file_path):
            with open(file_path, "r", encoding="utf-8") as f:
                data = f.read().strip()
                if not data:
                    print(f"Skipping empty file: {file_path}")
                    continue
                # store file content as string
                docs.append({
                    "containerTag": CONTAINER_TAG,
                    "containerTags": [CONTAINER_TAG, f"week{i}"],
                    "content": data,  # <-- correct key per docs
                    "customId": f"week_{i}",
                    "metadata": {
                        "source_file": f"week{i}.json",
                        "week": f"week{i}",
                        "type": "performance_data"
                    }
                })
        else:
            print(f"File not found: {file_path}")
    return docs


def ingest_raw_files_to_supermemory(data_dir="."):
    """Send raw JSON files directly to Supermemory."""
    docs = load_weekly_files(data_dir)
    if not docs:
        print("No valid files to upload.")
        return

    payload = {"documents": docs}
    url = f"{SUPERMEMORY_BASE_URL}/documents/batch"
    print(f"Uploading {len(docs)} weekly reports to Supermemory...")

    resp = requests.post(url, headers=HEADERS, json=payload)
    if resp.status_code == 200:
        print("Successfully uploaded all documents.")
    else:
        print(f"Upload failed ({resp.status_code}): {resp.text}")



# ================= STEP 2: QUERY SUPERMEMORY =================
def query_user_context(user_name, timeframe_days=30):
    """Get recent context from Supermemory for a specific user."""
    since = (datetime.utcnow() - timedelta(days=timeframe_days)).isoformat() + "Z"
    payload = {
        "q": f"Performance activities, meetings, communication, and deliverables of {user_name} since {since}",
        "container_tag": CONTAINER_TAG,
        "limit": 50
    }
    resp = requests.post(f"{SUPERMEMORY_BASE_URL}/search", headers=HEADERS, json=payload)
    if resp.status_code != 200:
        print("Query failed:", resp.text)
        return ""
    results = resp.json().get("results", [])
    combined_context = "\n\n".join([r.get("content", "") for r in results])
    print(f"Retrieved {len(results)} items for {user_name}")
    return combined_context


# ================= STEP 3: AI PERFORMANCE REPORT =================
def analyze_performance_with_ai(user_name, context):
    """Analyze performance with OpenAI."""
    if not context.strip():
        return f"No recent data found for {user_name}."

    prompt = f"""
    You are an HR performance analyst AI.

    Using the following Supermemory data (Slack, JIRA, emails, meetings, etc.),
    evaluate the performance of {user_name} in the last month.

    Evaluate across these criteria:
    - Collaboration & Communication
    - Initiative & Problem-Solving
    - Leadership & Influence
    - Consistency & Reliability

    Give each a 0–5 rating, a one-line justification, and a brief summary paragraph.
    Context:
    {context}
    """

    completion = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You are a professional HR performance evaluator."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.3
    )

    return completion.choices[0].message.content


# ================= STEP 4: GENERATE REPORT =================
def generate_performance_report(employees):
    reports = {}
    for emp in employees:
        context = query_user_context(emp)
        report = analyze_performance_with_ai(emp, context)
        reports[emp] = report

    with open("supermemory_performance_report.txt", "w", encoding="utf-8") as f:
        for emp, rep in reports.items():
            f.write(f"=============================\nEmployee: {emp}\n=============================\n\n{rep}\n\n")

    print("Performance report saved as supermemory_performance_report.txt")
    return reports


# ================= MAIN EXECUTION =================
if __name__ == "__main__":
    # Step 1: Ingest JSONs (no preprocessing)
    # ingest_raw_files_to_supermemory(".")

    # Step 2: Define employee list
    employees = [
        "CEO", "HR Manager",
        "FE Manager", "BE Manager", "AI Manager", "QA Manager",
        "FE Dev 1", "FE Dev 2", "FE Dev 3", "FE Dev 4", "FE Dev 5",
        "BE Dev 1", "BE Dev 2", "BE Dev 3", "BE Dev 4", "BE Dev 5",
        "AI Dev 1", "AI Dev 2", "AI Dev 3", "AI Dev 4", "AI Dev 5",
        "QA Dev 1", "QA Dev 2", "QA Dev 3", "QA Dev 4", "QA Dev 5"
    ]

    # Step 3: Generate report using OpenAI analysis
    reports = generate_performance_report(employees)
