"""
Performance Analytics Dashboard
Interactive web-based dashboard for viewing employee performance reports.
"""

import os
import json
import re
from datetime import datetime
from dash import Dash, dcc, html, Input, Output
import plotly.graph_objects as go
import pandas as pd
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configuration
DATA_DIR = 'data'
PERFORMANCE_JSON = os.path.join(DATA_DIR, 'performance_data.json')
REPORT_TXT = os.path.join(DATA_DIR, 'openrouter_performance_report.txt')

# Check if data files exist
if not os.path.exists(PERFORMANCE_JSON):
    print(f" ERROR: {PERFORMANCE_JSON} not found!")
    print("   Please run 'python generate_reports.py' first to generate reports.")
    exit(1)

if not os.path.exists(REPORT_TXT):
    print(f" ERROR: {REPORT_TXT} not found!")
    print("   Please run 'python generate_reports.py' first to generate reports.")
    exit(1)

# Load data
with open(PERFORMANCE_JSON, 'r') as f:
    performance_data = json.load(f)

df = pd.DataFrame(performance_data)

with open(REPORT_TXT, 'r', encoding='utf-8') as f:
    report_text = f.read()

# Parse employee reports
pattern = r"=+\s*Employee:\s*(.*?)\s*=+\n(.*?)(?==+\s*Employee:|$)"
evaluations = dict(re.findall(pattern, report_text, flags=re.DOTALL | re.IGNORECASE))


# ======================
# HELPER FUNCTIONS
# ======================
def clean_text(text):
    """Remove markdown artifacts and redundant spacing."""
    text = re.sub(r"\*\*", "", text)
    text = re.sub(r"###", "", text)
    text = re.sub(r"---", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_scores_and_comments(text):
    """Extract scores and comments sections."""
    result_parts = []
    
    # Extract individual category comments
    category_pattern = r"((?:Collaboration & Communication|Initiative & Problem Solving|Leadership & Influence|Consistency & Reliability):\s*[^\n]+(?:\n(?!(?:Collaboration & Communication|Initiative & Problem Solving|Leadership & Influence|Consistency & Reliability):)[^\n]+)*)"
    category_matches = re.findall(category_pattern, text, re.IGNORECASE)
    
    if category_matches:
        result_parts.append("### Individual Category Comments:\n")
        for match in category_matches:
            result_parts.append(match.strip() + "\n\n")
    
    # Extract formal ratings
    match1 = re.search(
        r"(###\s*\*\*1\..*?Overall Rating.*?)(?=\*\*Recommendations|\*\*Evaluator|Evaluator|Recommendations|$)",
        text,
        re.DOTALL | re.IGNORECASE,
    )
    if match1:
        result_parts.append("### Formal Ratings:\n" + clean_text(match1.group(1)))
        return "\n".join(result_parts)
    
    if result_parts:
        return "\n".join(result_parts)
    
    return "No detailed scores available."


def parse_sections(text):
    """Parse text report into structured sections."""
    text = clean_text(text)
    sections = {}
    
    # Overview
    overview_match = re.search(
        r"^(.*?)(?:Employee Performance Evaluation:|Collaboration & Communication:|Initiative & Problem Solving:|Leadership & Influence:|Consistency & Reliability:)",
        text,
        re.DOTALL | re.IGNORECASE
    )
    sections["Overview"] = overview_match.group(1).strip() if overview_match else ""
    
    # Position and Evaluation Period
    info_match = re.search(
        r"Position:\s*(.*?)\s+Evaluation Period:\s*(.*?)\s",
        text,
        re.DOTALL | re.IGNORECASE,
    )
    if info_match:
        sections["Position"] = info_match.group(1).strip()
        sections["Evaluation Period"] = info_match.group(2).strip()
    
    # Scores and Comments
    sections["Scores and Comments"] = extract_scores_and_comments(text)
    
    # Recommendations
    rec_match = re.search(r"Recommendations?:\s*(.*?)(?=Evaluator|Date|$)", text, re.DOTALL | re.IGNORECASE)
    if rec_match:
        rec_lines = []
        for line in rec_match.group(1).split("\n"):
            line = line.strip()
            if line:
                line = re.sub(r"^\d+\.\s*", "", line)
                line = line.strip("-• ").strip()
                if line:
                    rec_lines.append(line)
        sections["Recommendations"] = html.Ol([html.Li(l) for l in rec_lines], style={"marginLeft": "20px"})
    
    # Evaluator
    eval_match = re.search(r"Evaluator:\s*(.*?)\n", text)
    if eval_match:
        sections["Evaluator"] = eval_match.group(1).strip()
    
    sections["Date"] = datetime.now().strftime("%B %d, %Y")
    
    return sections


def get_rating_color(score):
    """Return color based on score."""
    if score >= 4:
        return "#10b981"  # Green
    elif score >= 3:
        return "#f59e0b"  # Amber
    else:
        return "#ef4444"  # Red


def make_block(title, content, emoji="🧩", bg_color="#f8fafc"):
    """Create styled content block."""
    if not content:
        return None
    
    if isinstance(content, str):
        content_el = html.Pre(
            content,
            style={
                "whiteSpace": "pre-wrap",
                "lineHeight": "1.8",
                "color": "#334155",
                "fontFamily": "system-ui, -apple-system, sans-serif",
                "fontSize": "15px"
            }
        )
    else:
        content_el = content
    
    return html.Div(
        [
            html.H4(
                f"{emoji} {title}",
                style={
                    "color": "#0f172a",
                    "marginBottom": "12px",
                    "fontWeight": "600",
                    "fontSize": "18px"
                }
            ),
            content_el,
        ],
        style={
            "backgroundColor": bg_color,
            "borderRadius": "12px",
            "padding": "20px",
            "marginBottom": "16px",
            "boxShadow": "0 2px 8px rgba(0,0,0,0.08)",
            "border": "1px solid #e2e8f0",
            "transition": "all 0.3s ease"
        },
    )


def build_employee_report(sections):
    """Build complete employee report with all sections."""
    return html.Div(
        [
            make_block("Overview", sections.get("Overview"), "🧭", "#eff6ff"),
            make_block(
                "Position & Evaluation Period",
                f"Position: {sections.get('Position', 'N/A')}\nEvaluation Period: {sections.get('Evaluation Period', 'N/A')}",
                "👤",
                "#fef3c7"
            ),
            make_block("Scores and Comments", sections.get("Scores and Comments"), "📊", "#f0fdf4"),
            make_block("Recommendations", sections.get("Recommendations"), "📌", "#fef2f2"),
            make_block("Evaluator", sections.get("Evaluator"), "🕵️", "#f5f3ff"),
            make_block("Date", sections.get("Date"), "📅", "#fefce8"),
        ]
    )


# ======================
# DASH APP
# ======================
app = Dash(__name__)
app.title = "Company Performance Dashboard"

app.layout = html.Div(
    style={
        "fontFamily": "'Inter', 'Segoe UI', system-ui, sans-serif",
        "backgroundColor": "#f1f5f9",
        "padding": "30px",
        "minHeight": "100vh"
    },
    children=[
        # Header
        html.Div(
            [
                html.H1(
                    "🏢 Company Performance Analytics Dashboard",
                    style={
                        "textAlign": "center",
                        "color": "#0f172a",
                        "marginBottom": "10px",
                        "fontSize": "36px",
                        "fontWeight": "700"
                    },
                ),
                html.P(
                    "Comprehensive employee evaluation and performance tracking",
                    style={
                        "textAlign": "center",
                        "color": "#64748b",
                        "fontSize": "16px",
                        "marginBottom": "30px"
                    }
                )
            ]
        ),
        
        # Employee Selection
        html.Div(
            [
                html.Label(
                    "Select Employee:",
                    style={
                        "fontSize": "18px",
                        "fontWeight": "600",
                        "marginRight": "15px",
                        "color": "#1e293b"
                    }
                ),
                dcc.Dropdown(
                    id="employee-dropdown",
                    options=[{"label": e, "value": e} for e in df["employee"].unique()],
                    value=df["employee"].iloc[0],
                    clearable=False,
                    style={
                        "width": "450px",
                        "display": "inline-block",
                        "borderRadius": "8px"
                    },
                ),
            ],
            style={
                "textAlign": "center",
                "marginBottom": "35px",
                "padding": "20px",
                "backgroundColor": "#ffffff",
                "borderRadius": "12px",
                "boxShadow": "0 2px 8px rgba(0,0,0,0.08)"
            },
        ),
        
        # Main Content
        html.Div(
            [
                # Performance Overview Card
                html.Div(
                    [
                        html.Div(
                            [
                                html.H2(
                                    id="employee-name",
                                    style={
                                        "textAlign": "center",
                                        "color": "#0f172a",
                                        "marginBottom": "15px",
                                        "fontSize": "28px",
                                        "fontWeight": "700"
                                    }
                                ),
                                html.Div(
                                    id="employee-summary",
                                    style={
                                        "textAlign": "center",
                                        "fontSize": "20px",
                                        "marginBottom": "20px",
                                        "color": "#334155",
                                        "fontWeight": "500"
                                    },
                                ),
                            ]
                        ),
                        
                        dcc.Graph(id="score-bar", style={"height": "450px"}),
                        
                        html.Div(id="score-cards", style={"marginTop": "20px"})
                    ],
                    style={
                        "backgroundColor": "#ffffff",
                        "borderRadius": "16px",
                        "padding": "30px",
                        "boxShadow": "0 4px 12px rgba(0,0,0,0.1)",
                        "marginBottom": "30px",
                    },
                ),
                
                # Detailed Report
                html.Div(
                    [
                        html.H3(
                            "📄 Detailed Performance Report",
                            style={
                                "color": "#0f172a",
                                "marginBottom": "20px",
                                "fontSize": "24px",
                                "fontWeight": "700"
                            }
                        ),
                        html.Div(
                            id="employee-full-report",
                            style={
                                "fontSize": "16px",
                                "lineHeight": "1.8",
                                "color": "#1e293b",
                                "maxHeight": "800px",
                                "overflowY": "auto",
                            }
                        )
                    ],
                    style={
                        "backgroundColor": "#ffffff",
                        "borderRadius": "16px",
                        "padding": "30px",
                        "boxShadow": "0 4px 12px rgba(0,0,0,0.1)",
                    },
                ),
            ]
        ),
    ],
)


# ======================
# CALLBACKS
# ======================
@app.callback(
    [
        Output("score-bar", "figure"),
        Output("employee-summary", "children"),
        Output("employee-full-report", "children"),
        Output("employee-name", "children"),
        Output("score-cards", "children"),
    ],
    [Input("employee-dropdown", "value")],
)
def update_dashboard(selected_emp):
    row = df[df["employee"] == selected_emp].iloc[0]
    
    scores = {
        "Collaboration &\nCommunication": row.get("Collaboration & Communication"),
        "Initiative &\nProblem Solving": row.get("Initiative & Problem Solving"),
        "Leadership &\nInfluence": row.get("Leadership & Influence"),
        "Consistency &\nReliability": row.get("Consistency & Reliability"),
    }
    
    # Create bar chart
    colors = [get_rating_color(v) for v in scores.values()]
    
    bar_fig = go.Figure(data=[
        go.Bar(
            x=list(scores.keys()),
            y=list(scores.values()),
            text=[f"{v:.1f}/5" for v in scores.values()],
            textposition="outside",
            marker=dict(
                color=colors,
                line=dict(color='rgba(0,0,0,0.1)', width=1)
            ),
            hovertemplate='<b>%{x}</b><br>Score: %{y:.1f}/5<extra></extra>'
        )
    ])
    
    bar_fig.update_layout(
        title={
            'text': f"Performance Breakdown for {selected_emp}",
            'x': 0.5,
            'xanchor': 'center',
            'font': {'size': 20, 'color': '#0f172a', 'family': 'Inter, sans-serif'}
        },
        yaxis=dict(
            title="Score",
            range=[0, 5.5],
            gridcolor='#e2e8f0',
            tickfont=dict(size=12, color='#64748b')
        ),
        xaxis=dict(
            tickfont=dict(size=13, color='#334155'),
            tickangle=0
        ),
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Inter, sans-serif"),
        margin=dict(t=60, b=80, l=60, r=40),
        height=450
    )
    
    overall = row.get("Overall", 0)
    overall_color = get_rating_color(overall)
    
    summary = html.Div(
        [
            html.Span("Overall Rating: ", style={"fontWeight": "500", "color": "#64748b"}),
            html.Span(
                f"{overall}/5",
                style={
                    "color": overall_color,
                    "fontSize": "24px",
                    "fontWeight": "700",
                    "marginLeft": "8px"
                }
            )
        ]
    )
    
    # Score cards
    score_cards = html.Div(
        [
            html.Div(
                [
                    html.Div(
                        [
                            html.Div(
                                key.replace('\n', ' '),
                                style={
                                    "fontSize": "14px",
                                    "color": "#64748b",
                                    "fontWeight": "500",
                                    "marginBottom": "8px"
                                }
                            ),
                            html.Div(
                                f"{value:.1f}",
                                style={
                                    "fontSize": "32px",
                                    "fontWeight": "700",
                                    "color": get_rating_color(value)
                                }
                            ),
                            html.Div(
                                "/ 5",
                                style={
                                    "fontSize": "14px",
                                    "color": "#94a3b8",
                                    "marginTop": "-5px"
                                }
                            )
                        ],
                        style={
                            "backgroundColor": "#f8fafc",
                            "padding": "20px",
                            "borderRadius": "12px",
                            "textAlign": "center",
                            "border": f"2px solid {get_rating_color(value)}20",
                            "minWidth": "150px"
                        }
                    )
                    for key, value in scores.items()
                ],
                style={
                    "display": "grid",
                    "gridTemplateColumns": "repeat(auto-fit, minmax(150px, 1fr))",
                    "gap": "15px"
                }
            )
        ]
    )
    
    report_text = evaluations.get(selected_emp, "").strip()
    parsed_sections = parse_sections(report_text)
    formatted_report = build_employee_report(parsed_sections)
    
    return bar_fig, summary, formatted_report, selected_emp, score_cards


# ======================
# RUN SERVER
# ======================
if __name__ == '__main__':
    print("\n" + "="*60)
    print(" Starting Performance Dashboard")
    print("="*60)
    print(f" Loaded data for {len(df)} employees")
    print(f" Dashboard will be available at: http://localhost:8050")
    print("="*60 + "\n")
    
    app.run_server(debug=True, host='0.0.0.0', port=8050)