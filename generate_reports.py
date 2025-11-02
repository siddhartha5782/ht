"""
Performance Report Generation Script
Queries Supermemory for employee data and generates AI-powered performance reports.
"""

import os
import json
import re
import requests
from datetime import datetime
from openai import OpenAI
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configuration
SUPERMEMORY_API_KEY = os.getenv('SUPERMEMORY_API_KEY')
SUPERMEMORY_BASE_URL = os.getenv('SUPERMEMORY_BASE_URL', 'https://api.supermemory.ai/v4')
CONTAINER_TAG = os.getenv('CONTAINER_TAG', 'org_performance_memory')

OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
OPENAI_BASE_URL = os.getenv('OPENAI_BASE_URL', 'https://openrouter.ai/api/v1')

# Output paths
OUTPUT_DIR = 'data'
REPORT_FILE = os.path.join(OUTPUT_DIR, 'openrouter_performance_report.txt')
JSON_FILE = os.path.join(OUTPUT_DIR, 'performance_data.json')

# Ensure output directory exists
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Initialize OpenAI client
client = OpenAI(
    base_url=OPENAI_BASE_URL,
    api_key=OPENAI_API_KEY
)

HEADERS = {
    "Authorization": f"Bearer {SUPERMEMORY_API_KEY}",
    "Content-Type": "application/json"
}


def query_user_context(user_name):
    """Query Supermemory for employee-specific context."""
    url = f"{SUPERMEMORY_BASE_URL}/search"
    query = user_name
    
    payload = {
        "q": query,
        "containerTags": [CONTAINER_TAG],
        "limit": 50
    }
    
    try:
        resp = requests.post(url, headers=HEADERS, json=payload, timeout=30)
        resp.raise_for_status()
        results = resp.json().get('results', [])
        
        print(f"  → Retrieved {len(results)} memory items for {user_name}")
        
        # Extract memory content
        context_items = [r.get('memory', '') for r in results if r.get('memory')]
        context = '\n'.join(context_items)
        
        return context, results
    
    except requests.exceptions.RequestException as e:
        print(f"   Error querying Supermemory for {user_name}: {e}")
        return "", []


def analyze_performance_with_ai(user_name, context):
    """Generate structured performance evaluation using AI."""
    if not context.strip():
        return f"No data available for {user_name}."
    
    system_prompt = (
        "You are an AI HR analyst creating structured employee performance reports. "
        "Each report must include:\n"
        "- Brief comments for each category before the ratings\n"
        "- Four category ratings: Collaboration & Communication, Initiative & Problem Solving, "
        "Leadership & Influence, Consistency & Reliability\n"
        "- Detailed scores section with ratings out of 5\n"
        "- Overall rating out of 5\n"
        "- Recommendations\n\n"
        "Use this format:\n\n"
        "Collaboration & Communication: [Brief comment about performance]\n\n"
        "Initiative & Problem Solving: [Brief comment about performance]\n\n"
        "Leadership & Influence: [Brief comment about performance]\n\n"
        "Consistency & Reliability: [Brief comment about performance]\n\n"
        "### **1. Collaboration & Communication: X/5**\n"
        "[Detailed explanation]\n\n"
        "### **2. Initiative & Problem Solving: X/5**\n"
        "[Detailed explanation]\n\n"
        "### **3. Leadership & Influence: X/5**\n"
        "[Detailed explanation]\n\n"
        "### **4. Consistency & Reliability: X/5**\n"
        "[Detailed explanation]\n\n"
        "### **Overall Rating: X/5**\n"
        "[Summary]\n\n"
        "**Recommendations:**\n"
        "1. [First recommendation]\n"
        "2. [Second recommendation]\n"
        "3. [Third recommendation]"
    )
    
    prompt = (
        f"Analyze the following data for {user_name} and generate a professional HR evaluation.\n\n"
        f"=== CONTEXT START ===\n{context}\n=== CONTEXT END ==="
    )
    
    try:
        completion = client.chat.completions.create(
            model="tngtech/deepseek-r1t-chimera:free",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            temperature=0.4,
            max_tokens=2000
        )
        print(completion)
        return completion
    
    except Exception as e:
        print(f"Error generating AI report for {user_name}: {e}")
        return f"Error generating report for {user_name}: {str(e)}"


def extract_scores(report_text):
    """Extract numeric scores from AI-generated report."""
    categories = {
        "Collaboration & Communication": None,
        "Initiative & Problem Solving": None,
        "Leadership & Influence": None,
        "Consistency & Reliability": None,
        "Overall": None
    }
    
    # Extract scores in X/5 format
    for cat in categories.keys():
        pattern = rf"{cat}[^0-9]*(\\d+(?:\\.\\d+)?)/5"
        match = re.search(pattern, report_text, re.IGNORECASE)
        if match:
            categories[cat] = float(match.group(1))
    
    # Handle alternate 'Overall Rating' syntax
    if categories["Overall"] is None:
        match = re.search(r"Overall(?: Rating)?[^0-9]*(\\d+(?:\\.\\d+)?)/5", report_text, re.IGNORECASE)
        if match:
            categories["Overall"] = float(match.group(1))
    print(categories)
    return categories






def generate_reports_for_employees(employees):
    """Generate performance reports for all employees."""
    print(f"\n{'='*60}")
    print(f" Starting Performance Report Generation")
    print(f"{'='*60}\n")
    
    reports = {}
    
    for i, emp in enumerate(employees, 1):
        print(f"[{i}/{len(employees)}] Processing: {emp}")
        
        # Query Supermemory
        context, raw_results = query_user_context(emp)
        
        if not context.strip():
            print(f"    No data found for {emp}, skipping...")
            continue
        
        # Generate AI report
        print(f"  → Generating AI performance report...")
        report = analyze_performance_with_ai(emp, context)
        reports[emp] = report
        
        # Extract scores
        print(f"   Completed for {emp}\n")
    
    # Save text reports
    print(f" Saving reports to {REPORT_FILE}...")
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        for emp, rep in reports.items():
            f.write(f"{'='*60}\nEmployee: {emp}\n{'='*60}\n\n{rep}\n\n")
    
    print(f" Text reports saved\n")
    
    # Save JSON scores
    print(f" Saving scores to {JSON_FILE}...")
    
    print(f" JSON scores saved\n")
    
    print(f"{'='*60}")
    print(f" Report Generation Complete!")
    print(f"{'='*60}")
    print(f" Processed: {len(reports)} employees")
    print(f" Text reports: {REPORT_FILE}")
    print(f" JSON data: {JSON_FILE}")
    print(f"{'='*60}\n")
    
    return reports


def main():
    """Main execution function."""
    # Check for required environment variables
    if not SUPERMEMORY_API_KEY:
        print(" ERROR: SUPERMEMORY_API_KEY not set in environment variables!")
        return
    
    if not OPENAI_API_KEY:
        print(" ERROR: OPENAI_API_KEY not set in environment variables!")
        return
    
    # Employee list
    employees = [
        "Valentina Bradley",
        "Richard Galvan",
        "Dallas Adams",
        "Hudson Tang",
        "Belle Hines",
        "Uriel Haley",
        "Addilynn Floyd",
        "Pierce Acosta",
        "Kaia Ray",
        "Arlo Hayes",
        "Iris Donaldson",
        "Canaan Hunt",
        "Genevieve Blackburn",
        "Zahir Holt",
        "Adelynn Patton",
        "Moises Estrada",
        "Sawyer Ponce",
        "Langston Conley",
        "Salem Todd",
        "Baylor Meadows",
        "Pearl Kerr",
        "Louie Patterson",
        "Kaylee Reed",
        "Easton O'Donnell",
        "Bellamy Jenkins",
        "Declan Underwood"
    ]
    
    # Generate reports
    reports = generate_reports_for_employees(employees)
    
    print("\n All done! You can now run the dashboard with:")
    print("   python dashboard_app.py")



import re
import json

def extract_scores(report_text):
    """
    Extract numeric category scores (0–5) from rich markdown-style reports.
    Supports formats like:
      '### **1. Collaboration & Communication: 4/5**'
      '**Collaboration & Communication**: 3.5/5'
      'Overall Rating: 3/5'
    """
    categories = {
        "Collaboration & Communication": None,
        "Initiative & Problem Solving": None,
        "Leadership & Influence": None,
        "Consistency & Reliability": None,
        "Overall": None
    }

    # Define patterns for each category to capture both formats
    for cat in categories.keys():
        pattern = rf"{cat}[^0-9]*(\d+(?:\.\d+)?)/5"
        match = re.search(pattern, report_text, re.IGNORECASE)
        if match:
            categories[cat] = float(match.group(1))

    # Handle alternate 'Overall Rating' or 'Overall:' syntax
    if categories["Overall"] is None:
        match = re.search(r"Overall(?: Rating)?[^0-9]*(\d+(?:\.\d+)?)/5", report_text, re.IGNORECASE)
        if match:
            categories["Overall"] = float(match.group(1))

    return categories


def parse_reports(file_path="data/openrouter_performance_report.txt", output_path="data/performance_data.json"):
    """
    Splits the report by employee and extracts per-category scores.
    """
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Split into sections based on Employee headers
    # Pattern captures employee name between "Employee:" and "==="
    sections = re.split(r"=+\s*Employee:\s*(.*?)\s*=+", content, flags=re.MULTILINE | re.IGNORECASE)

    data = []
    for i in range(1, len(sections), 2):
        employee_name = sections[i].strip()
        employee_text = sections[i + 1].strip() if i + 1 < len(sections) else ""
        scores = extract_scores(employee_text)
        data.append({
            "employee": employee_name,
            **scores
        })

    # Save structured JSON
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

    print(f" Extracted scores for {len(data)} employees → {output_path}")




if __name__ == "__main__":
    # main()
    print('parsing data to json')
    parse_reports()