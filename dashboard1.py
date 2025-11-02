# perf_dashboard_modified.py
"""
Modified performance dashboard (Streamlit)
- No parsing intro text shown
- Uses explicit role mapping provided by user (no team guessing)
- Removes CSV download button
- Replaces technical anomaly outputs with non-technical labels:
    - "Exceptional" (very high),
    - "Typical" (near average),
    - "At-risk" (very low)
- Clarifies Events & HR notes UI and explains what each control does (non-technical)
"""

import re
import json
from pathlib import Path
from typing import List, Tuple
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import networkx as nx
from sklearn.preprocessing import StandardScaler

# ---------- CONFIG ----------
INPUT_FILE = Path("supermemory_performance_report.txt")
COACHING_NOTES_FILE = Path("coaching_notes.json")

# Hard-coded authoritative role mapping you provided
ROLE_MAP = {
    "Valentina Bradley": "CEO",
    "Richard Galvan": "Manager (FE)",
    "Dallas Adams": "Manager (BE)",
    "Hudson Tang": "Manager (AI)",
    "Belle Hines": "Manager (QA)",
    "Uriel Haley": "HR",
    "Addilynn Floyd": "Dev (FE)",
    "Pierce Acosta": "Dev (FE)",
    "Kaia Ray": "Dev (FE)",
    "Arlo Hayes": "Dev (FE)",
    "Iris Donaldson": "Dev (FE)",
    "Canaan Hunt": "Dev (BE)",
    "Genevieve Blackburn": "Dev (BE)",
    "Zahir Holt": "Dev (BE)",
    "Adelynn Patton": "Dev (BE)",
    "Moises Estrada": "Dev (BE)",
    "Sawyer Ponce": "Dev (AI)",
    "Langston Conley": "Dev (AI)",
    "Salem Todd": "Dev (AI)",
    "Baylor Meadows": "Dev (AI)",
    "Pearl Kerr": "Dev (AI)",
    "Louie Patterson": "Dev (QA)",
    "Kaylee Reed": "Dev (QA)",
    "Easton O’Donnell": "Dev (QA)",
    "Bellamy Jenkins": "Dev (QA)",
    "Declan Underwood": "Dev (QA)"
}

# ---------- Utilities ----------
def load_coaching_notes():
    if COACHING_NOTES_FILE.exists():
        try:
            return json.loads(COACHING_NOTES_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}

def save_coaching_notes(notes):
    COACHING_NOTES_FILE.write_text(json.dumps(notes, indent=2), encoding="utf-8")

COACHING_NOTES = load_coaching_notes()

# ---------- Parsing functions (conservative) ----------
def split_employee_sections(text: str) -> List[Tuple[str,str]]:
    """
    Find blocks in the report that begin with 'Employee: <Name>' or header pattern.
    Returns list of (name, body_text).
    """
    # robust approach: find all "Employee:" tokens
    parts = re.split(r"\nEmployee:\s*", text)
    sections = []
    if len(parts) <= 1:
        # fallback: attempt splitting by lines with "Employee: Name" with separators
        pattern = re.compile(r"={3,}\s*\nEmployee:\s*(.+?)\n={3,}", re.IGNORECASE)
        matches = list(pattern.finditer(text))
        if not matches:
            return []
        for i,m in enumerate(matches):
            name = m.group(1).strip()
            start = m.end()
            end = matches[i+1].start() if i+1 < len(matches) else len(text)
            body = text[start:end].strip()
            sections.append((name, body))
        return sections

    # parts[0] may be header; subsequent parts start with name on first line
    for part in parts[1:]:
        lines = part.splitlines()
        if not lines:
            continue
        name = lines[0].strip()
        body = "\n".join(lines[1:]).strip()
        sections.append((name, body))
    return sections

def extract_scores(block: str) -> dict:
    """
    Conservative numeric extraction for categories.
    Returns dict with possible NaNs if not found.
    """
    out = {
        "collaboration": np.nan,
        "initiative": np.nan,
        "leadership": np.nan,
        "consistency": np.nan,
        "overall": np.nan,
        "raw_summary": block.strip(),
        "events": []
    }

    text = block

    patterns = {
        "collaboration": r"Collaboration[^\n:]{0,40}[:\s]*([0-9]+(?:\.[0-9])?)[\s]*\/?5",
        "initiative": r"Initiative[^\n:]{0,40}[:\s]*([0-9]+(?:\.[0-9])?)[\s]*\/?5",
        "leadership": r"Leadership[^\n:]{0,40}[:\s]*([0-9]+(?:\.[0-9])?)[\s]*\/?5",
        "consistency": r"Consistency[^\n:]{0,40}[:\s]*([0-9]+(?:\.[0-9])?)[\s]*\/?5",
        "overall": r"Overall(?: Rating| Score){0,1}[^\n:]{0,40}[:\s]*([0-9]+(?:\.[0-9])?)[\s]*\/?5"
    }

    for k, pat in patterns.items():
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            try:
                out[k] = float(m.group(1))
            except:
                out[k] = np.nan

    # fallback: try to find category-like labels and map heuristically
    for m in re.finditer(r"([A-Za-z &]{3,40})[:\s]*([0-9]+(?:\.[0-9])?)[\s]*\/?5", text):
        label = m.group(1).lower()
        val = float(m.group(2))
        if any(x in label for x in ["collab", "communication", "team"]):
            if np.isnan(out["collaboration"]): out["collaboration"] = val
        elif any(x in label for x in ["initiative", "problem"]):
            if np.isnan(out["initiative"]): out["initiative"] = val
        elif any(x in label for x in ["lead", "influence"]):
            if np.isnan(out["leadership"]): out["leadership"] = val
        elif any(x in label for x in ["consist", "reliab", "reliability"]):
            if np.isnan(out["consistency"]): out["consistency"] = val
        elif "overall" in label or label.strip() == "score":
            if np.isnan(out["overall"]): out["overall"] = val

    # Extract short event-like phrases (a few examples)
    event_patterns = [
        r"(promot(?:ed|ion)[^\.\n]*)",
        r"(terminated[^\.\n]*)",
        r"(resign(?:ed|ation)[^\.\n]*)",
        r"(PIP[^\.\n]*)",
        r"(formal warning[^\.\n]*)",
        r"(board[^\.\n]*90[\s-]*day[^\.\n]*)",  # catch 90-day board warnings
    ]
    events = []
    for pat in event_patterns:
        for mm in re.finditer(pat, text, re.IGNORECASE):
            ev = mm.group(0).strip()
            if ev and ev not in events:
                events.append(ev)
    out["events"] = events
    return out

def build_dataframe(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Input file not found at {path.resolve()}")
    raw = path.read_text(encoding="utf-8")
    sections = split_employee_sections(raw)
    rows = []
    for name, body in sections:
        parsed = extract_scores(body)
        role = ROLE_MAP.get(name.strip(), "Unknown")
        rows.append({
            "user": name.strip(),
            "role": role,
            "collaboration": parsed["collaboration"],
            "initiative": parsed["initiative"],
            "leadership": parsed["leadership"],
            "consistency": parsed["consistency"],
            "overall": parsed["overall"],
            "mean_score": np.nanmean([v for v in [parsed["collaboration"], parsed["initiative"], parsed["leadership"], parsed["consistency"], parsed["overall"]] if not np.isnan(v)]) if any(not np.isnan(v) for v in [parsed["collaboration"], parsed["initiative"], parsed["leadership"], parsed["consistency"], parsed["overall"]]) else np.nan,
            "raw_summary": parsed["raw_summary"],
            "events": parsed["events"]
        })
    df = pd.DataFrame(rows)
    # If overall missing but category scores exist, compute average
    mask = df["overall"].isna() & df[["collaboration","initiative","leadership","consistency"]].notna().all(axis=1)
    df.loc[mask, "overall"] = df.loc[mask, ["collaboration","initiative","leadership","consistency"]].mean(axis=1)
    # Final mean_score recalc
    df["mean_score"] = df[["collaboration","initiative","leadership","consistency","overall"]].mean(axis=1, skipna=True)
    return df

# ---------- Small helper for user-friendly anomaly labels ----------
def label_performance_category(series_values):
    """
    Converts z-score values into categories for stakeholders:
      z >= +1.5 -> 'Exceptional'
      -1.5 < z < +1.5 -> 'Typical'
      z <= -1.5 -> 'At-risk'
    """
    arr = np.array(series_values).reshape(-1, 1)
    scaler = StandardScaler()
    z = scaler.fit_transform(np.nan_to_num(arr, nan=np.nanmean(arr))).flatten()
    labels = []
    for val in z:
        if val >= 1.5:
            labels.append("Exceptional")
        elif val <= -1.5:
            labels.append("At-risk")
        else:
            labels.append("Typical")
    return labels, z

# ---------- Streamlit app ----------
st.set_page_config(layout="wide", page_title="Organization Performance")
st.title("Oranization Performance —  Dashboard")

# Load & prepare data
try:
    df = build_dataframe(INPUT_FILE)
except FileNotFoundError as e:
    st.error(str(e))
    st.stop()

# Sidebar filters (simple)
st.sidebar.header("Filters")
name_search = st.sidebar.text_input("Search employee name")
role_filter = st.sidebar.selectbox("Role", options=["ALL"] + sorted(df["role"].unique().tolist()))
overall_min, overall_max = st.sidebar.slider("Overall score range", 0.0, 5.0, (0.0, 5.0), step=0.1)

filtered = df.copy()
if name_search:
    filtered = filtered[filtered["user"].str.contains(name_search, case=False, na=False)]
if role_filter != "ALL":
    filtered = filtered[filtered["role"] == role_filter]
filtered = filtered[(filtered["overall"].fillna(0) >= overall_min) & (filtered["overall"].fillna(0) <= overall_max)]

# Snapshot top area
col1, col2, col3 = st.columns([2,2,1])
with col1:
    st.metric("Employees shown", value=len(filtered))
with col2:
    avg_overall = filtered["overall"].mean()
    st.metric("Average overall", value=f"{avg_overall:.2f}" if not np.isnan(avg_overall) else "N/A")
with col3:
    st.write("")  # small spacer

# Parsed table (compact)
st.subheader("Employee scores (compact)")
st.dataframe(filtered[["user","role","collaboration","initiative","leadership","consistency","overall","mean_score"]].sort_values(by="overall", ascending=False), height=300)

# CATEGORY BAR CHART
st.subheader("Category comparison (bar chart)")
selected = st.multiselect("Choose employees to show (up to 12)", options=filtered["user"].tolist(), default=filtered["user"].tolist()[:6], max_selections=12)
if selected:
    plot_df = filtered[filtered["user"].isin(selected)].set_index("user")[["collaboration","initiative","leadership","consistency","overall"]].reset_index()
    plotly_df = plot_df.melt(id_vars="user", var_name="category", value_name="score")
    fig = px.bar(plotly_df, x="user", y="score", color="category", barmode="group", title="Scores by category")
    fig.update_layout(yaxis=dict(range=[0,5]), legend_title="Category", margin=dict(t=40))
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("Select at least one employee to display the bar chart.")

# RADAR CHART
st.subheader("Radar chart — compare strengths")
compare = st.checkbox("Compare multiple people", value=False)
if compare:
    cmp = st.multiselect("Select employees to compare", options=filtered["user"].tolist(), default=filtered["user"].tolist()[:3], max_selections=6)
    if cmp:
        categories = ["collaboration","initiative","leadership","consistency","overall"]
        radar_fig = go.Figure()
        for u in cmp:
            row = df[df["user"]==u].iloc[0]
            vals = [row.get(c, 0) if not np.isnan(row.get(c, np.nan)) else 0 for c in categories]
            vals += [vals[0]]
            radar_fig.add_trace(go.Scatterpolar(r=vals, theta=categories+[categories[0]], fill='toself', name=u))
        radar_fig.update_layout(polar=dict(radialaxis=dict(range=[0,5])), showlegend=True)
        st.plotly_chart(radar_fig, use_container_width=True)
    else:
        st.info("Select employees to compare.")
else:
    single = st.selectbox("Select one person for a radar view", options=selected or filtered["user"].tolist())
    if single:
        row = df[df["user"]==single].iloc[0]
        categories = ["collaboration","initiative","leadership","consistency","overall"]
        vals = [row.get(c, 0) if not np.isnan(row.get(c, np.nan)) else 0 for c in categories]
        vals += [vals[0]]
        radar_fig = go.Figure(go.Scatterpolar(r=vals, theta=categories+["collaboration"], fill='toself', name=single))
        radar_fig.update_layout(polar=dict(radialaxis=dict(range=[0,5])), showlegend=False)
        st.plotly_chart(radar_fig, use_container_width=True)

# Manager / Role summary
st.subheader("Role-level summary")
agg = filtered.groupby("role").agg(
    overall_mean=("overall","mean"),
    count=("user","count"),
    collaboration_mean=("collaboration","mean"),
    initiative_mean=("initiative","mean"),
    leadership_mean=("leadership","mean"),
    consistency_mean=("consistency","mean")
).reset_index().sort_values("overall_mean", ascending=False)
st.dataframe(agg, height=220)

# FRIENDLY ANOMALY DETECTION
st.subheader("Performance categories ")
labels, zvals = label_performance_category(df["overall"].fillna(df["mean_score"]).values)
df["perf_label"] = labels
df["overall_zscore"] = zvals
# Show only filtered rows but include label
st.dataframe(filtered[["user","role","overall"]].merge(df[["user","perf_label"]], on="user"), height=220)
st.markdown("**Legend:**  • **Exceptional** = well above peers  • **Typical** = close to average  • **At-risk** = well below peers")

# Events & HR notes (clear explanation and UI)
st.subheader("Events & HR notes")
# st.markdown("""**What this section shows:** short event indicators or HR-related phrases detected in the summary (promotions, warnings, board actions, PIPs).  
# **What you can do:** select an employee to read the extracted events and the raw summary, and add a private coaching note that will be saved locally for your team.""")
sel = st.selectbox("Select an employee to inspect events and add a coaching note", options=filtered["user"].tolist())
if sel:
    row = df[df["user"]==sel].iloc[0]
    st.markdown(f"**Detected events for {sel}:**")
    if row["events"]:
        for ev in row["events"]:
            st.write("- ", ev)
    else:
        st.write("- No high-level events automatically detected.")
    st.markdown("**Raw summary (evidence snippets)**")
    st.text_area("Raw summary text (read-only)", value=row["raw_summary"], height=200)
    # # Coaching note UI
    # st.markdown("**Add / edit coaching note (private)**")
    # existing = COACHING_NOTES.get(sel, "")
    # note = st.text_area("Coaching note (saved locally)", value=existing, height=120, key=f"note_{sel}")
    # if st.button("Save coaching note", key=f"save_{sel}"):
    #     COACHING_NOTES[sel] = note
    #     save_coaching_notes(COACHING_NOTES)
    #     st.success("Coaching note saved locally.")

# Relations graph scaffold (clean wording)
st.subheader("Relations graph")
st.markdown("This is a simple demo showing reporting/collaboration lines.")
if st.button("Show demo relations graph"):
    G = nx.DiGraph()
    # Build a simple demo graph from role map: connect each dev to their manager row if manager role exists
    manager_map = {
        "Manager (FE)": ["Dev (FE)"],
        "Manager (BE)": ["Dev (BE)"],
        "Manager (AI)": ["Dev (AI)"],
        "Manager (QA)": ["Dev (QA)"]
    }
    # Add nodes
    for _, r in df.iterrows():
        G.add_node(r["user"], role=r["role"])
    # Add manager links based on ROLE_MAP (simple heuristic using role strings)
    for name, role in ROLE_MAP.items():
        if role.startswith("Dev"):
            # find manager for this dev's team
            if "(FE)" in role:
                mgr = [n for n, rr in ROLE_MAP.items() if "Manager (FE)" in rr]
            elif "(BE)" in role:
                mgr = [n for n, rr in ROLE_MAP.items() if "Manager (BE)" in rr]
            elif "(AI)" in role:
                mgr = [n for n, rr in ROLE_MAP.items() if "Manager (AI)" in rr]
            elif "(QA)" in role:
                mgr = [n for n, rr in ROLE_MAP.items() if "Manager (QA)" in rr]
            else:
                mgr = []
            if mgr:
                G.add_edge(name, mgr[0])
    # Layout and draw via Plotly
    pos = nx.spring_layout(G, seed=42)
    edge_x = []
    edge_y = []
    for e in G.edges():
        x0,y0 = pos[e[0]]
        x1,y1 = pos[e[1]]
        edge_x += [x0, x1, None]
        edge_y += [y0, y1, None]
    node_x, node_y, node_text = [], [], []
    for n in G.nodes():
        x,y = pos[n]
        node_x.append(x); node_y.append(y); node_text.append(n)
    edge_trace = go.Scatter(x=edge_x, y=edge_y, mode='lines', line=dict(width=1,color='#888'), hoverinfo='none')
    node_trace = go.Scatter(x=node_x, y=node_y, mode='markers+text', text=node_text, textposition='top center',
                            marker=dict(size=12, color='skyblue'))
    fig = go.Figure(data=[edge_trace, node_trace])
    fig.update_layout(title="Relations graph (demo)", showlegend=False, margin=dict(l=20,r=20,t=40,b=20))
    st.plotly_chart(fig, use_container_width=True)

# Small footer with simplified explanation
st.markdown("---")
