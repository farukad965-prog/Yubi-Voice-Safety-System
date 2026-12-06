import streamlit as st
import pandas as pd
import plotly.express as px
from src.report_generator import (
    generate_csv_report,
    generate_json_report,
    generate_summary_report,
    generate_human_review_csv
)
import json

from pathlib import Path
from src.data_manager import process_conversations, load_conversations
from src.validator import evaluate_conversation, verify_invariants
from src.database import (
    init_db,
    save_assessment,
    get_saved_reports,
    get_saved_findings,
    get_database_stats
)
from src.database import (
    save_human_review,
    get_human_reviews
)

# Dashboard configuration
st.set_page_config(
    page_title="Yubi Voice Safety Monitor",
    page_icon="🛡️",
    layout="wide"
)

RISK_COLORS = {"NONE": "#64748B", "LOW": "#22C55E", "MEDIUM": "#EAB308", "HIGH": "#F59E0B", "CRITICAL": "#EF4444"}


def style_risk_table(dataframe):
    """Style a display-only copy; keep database and export values unchanged."""
    display = dataframe.copy()
    palette = {
        "CRITICAL": "background-color: #450A0A; color: #FCA5A5; font-weight: bold;",
        "HIGH": "background-color: #422006; color: #FBBF24; font-weight: bold;",
        "MEDIUM": "background-color: #423306; color: #FDE047; font-weight: bold;",
        "LOW": "background-color: #052E16; color: #86EFAC; font-weight: bold;",
        "NONE": "background-color: #334155; color: #E2E8F0;",
    }

    def review_label(value):
        token = str(value).strip().upper()
        if token in ("TRUE", "1", "1.0", "YES", "REQUIRED"):
            return "Required"
        if token in ("FALSE", "0", "0.0", "NO", "NOT REQUIRED"):
            return "Not required"
        return "Unknown"

    review_columns = [c for c in display.columns if str(c).lower().replace(" ", "_") in ("human_review", "requires_human_review")]
    for column in review_columns:
        display[column] = display[column].map(review_label)

    def cell_style(value, column):
        token = str(value).strip().upper()
        if column in ("risk_level", "severity"):
            return palette.get(token, "")
        if column == "status":
            return palette["HIGH"] if token == "FLAGGED" else palette["NONE"] if token == "NO_FINDINGS" else ""
        if column in ("human_review", "requires_human_review"):
            return palette["HIGH"] if token == "REQUIRED" else palette["NONE"]
        return ""

    def style_column(series):
        column = str(series.name).lower().replace(" ", "_")
        return [cell_style(value, column) for value in series]

    return display.style.apply(style_column, axis=0)


def render_chart(fig, key):
    fig.update_layout(template="plotly_dark", paper_bgcolor="#172033",
                      plot_bgcolor="#172033", font_color="#F1F5F9",
                      margin=dict(l=25, r=25, t=35, b=25), height=380)
    st.plotly_chart(fig, use_container_width=True, key=key,
                    config={"displaylogo": False})


def show_risk_donut(counts, key):
    data = counts[counts > 0].rename_axis("Risk").reset_index(name="Conversations")
    if data.empty:
        st.info("No risk data available.")
        return
    fig = px.pie(data, names="Risk", values="Conversations", hole=0.62,
                 color="Risk", color_discrete_map=RISK_COLORS)
    fig.update_traces(textinfo="percent", hovertemplate="%{label}: %{value} conversations (%{percent})<extra></extra>")
    fig.add_annotation(text=str(int(data["Conversations"].sum())), x=0.5, y=0.5,
                       showarrow=False, font_size=30)
    render_chart(fig, key)


def show_category_chart(counts):
    data = counts.rename_axis("Category").reset_index(name="Findings")
    fig = px.bar(data, x="Findings", y="Category", orientation="h", text="Findings",
                 color_discrete_sequence=["#60A5FA"])
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(dtick=1)
    render_chart(fig, "analytics_categories")


def show_severity_chart(counts):
    data = counts.rename_axis("Severity").reset_index(name="Findings")
    fig = px.bar(data, x="Severity", y="Findings", color="Severity", text="Findings",
                 color_discrete_map=RISK_COLORS,
                 category_orders={"Severity": ["LOW", "MEDIUM", "HIGH", "CRITICAL"]})
    fig.update_layout(showlegend=False)
    fig.update_yaxes(dtick=1)
    render_chart(fig, "analytics_severity")


def show_kpi_card(label, value, color, description):
    # All labels and colors are fixed; values are numeric statistics.
    st.markdown(
        f"""<div style="background:#172033;border:1px solid #334155;
        border-radius:12px;padding:18px;min-height:140px;">
        <div style="color:#CBD5E1;font-size:14px;">{label}</div>
        <div style="color:{color};font-size:32px;font-weight:700;
        margin:8px 0;">{value}</div>
        <div style="color:#94A3B8;font-size:13px;">{description}</div>
        </div>""",
        unsafe_allow_html=True
    )


def show_overview():
    st.header("Safety Overview")
    st.caption("AI Voice Safety & Compliance Monitoring")
    stats = get_database_stats()
    total = stats["total_conversations"]
    flagged = stats["flagged_conversations"]
    findings_df = pd.DataFrame(get_saved_findings())
    reports_df = pd.DataFrame(get_saved_reports())
    critical = int((findings_df["severity"] == "CRITICAL").sum()) if not findings_df.empty else 0
    rate = flagged / total * 100 if total else 0

    cards = [
        ("Total Conversations", int(total), "#60A5FA", "Saved conversations"),
        ("Flagged Conversations", int(flagged), "#FBBF24", "Require attention"),
        ("Critical Findings", critical, "#F87171", "Critical policy violations"),
        ("Flagged Rate", f"{rate:.2f}%", "#C084FC", "Percentage flagged"),
    ]
    for col, card in zip(st.columns(4), cards):
        with col:
            show_kpi_card(*card)

    st.divider()
    st.subheader("Conversation Risk Distribution")
    if not reports_df.empty:
        show_risk_donut(reports_df["risk_level"].value_counts(), "overview_risk")
    else:
        st.info("No saved conversations yet.")

    st.divider()
    st.subheader("Safety Monitoring Summary")
    st.metric("Total Policy Findings", stats["total_findings"])
    if total:
        st.write(f"{flagged} conversations flagged for review.")
        if "status" in reports_df.columns:
            no_findings = int((reports_df["status"] == "NO_FINDINGS").sum())
            st.write(f"{no_findings} conversations with no detected findings.")
    else:
        st.info("Upload and save conversations to populate this dashboard.")
    st.caption("No findings does not guarantee safety. Flagged rate is not accuracy.")


def show_upload():
    valid_records = st.session_state["valid_records"]
    invalid_records = st.session_state["invalid_records"]

    # Upload conversation JSON file
    st.subheader("Conversation Data Upload")

    uploaded_file = st.file_uploader(
        "Upload a JSON conversation file",
        type=["json"]
    )

    if uploaded_file is not None:

        try:
            uploaded_data = json.loads(uploaded_file.getvalue())

            valid_records, invalid_records = process_conversations(
                uploaded_data
            )

            st.success("Uploaded file processed successfully!")

        except (json.JSONDecodeError, UnicodeDecodeError):
            valid_records = []
            invalid_records = [{
                "record": "file",
                "error": "Invalid JSON file"
            }]


    st.session_state["valid_records"] = valid_records
    st.session_state["invalid_records"] = invalid_records

    # Dashboard metrics
    st.divider()

    total_records = len(valid_records) + len(invalid_records)

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Records", total_records)

    col2.metric("Valid Records", len(valid_records))

    col3.metric("Invalid Records", len(invalid_records))


    # Valid conversation records
    st.divider()

    st.subheader("Valid Conversation Records")

    if valid_records:

        dataframe = pd.DataFrame(valid_records)

        st.dataframe(
            dataframe,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("No valid conversation records found.")


    # Invalid conversation records
    st.divider()

    st.subheader("Invalid Conversation Records")

    if invalid_records:

        error_dataframe = pd.DataFrame(invalid_records)

        st.dataframe(
            error_dataframe,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.success("No invalid records detected.")


    st.divider()

def show_safety():
    valid_records = st.session_state["valid_records"]
    st.header("AI Safety Validation Engine")

    # Analyze all structurally valid conversations
    safety_results = [
        evaluate_conversation(record)
        for record in valid_records
    ]


    # Save safety results to SQLite database

    st.subheader("Database Storage")

    if st.button("Save Results to Database"):

        try:
            saved_count = 0

            for record, result in zip(valid_records, safety_results):

                save_assessment(record, result)
                saved_count += 1

            st.success(
                f"Successfully saved {saved_count} conversations "
                "and their safety assessments to SQLite database!"
            )

        except Exception as e:
            st.error(f"Database storage failed: {e}")

    # Verify safety result invariants
    invariant_errors = []

    for result in safety_results:
        errors = verify_invariants(result)

        if errors:
            invariant_errors.append({
                "conversation_id": result["conversation_id"],
                "errors": "; ".join(errors)
            })

    # Calculate safety metrics
    total_analyzed = len(safety_results)

    flagged_records = [
        result for result in safety_results
        if result["status"] == "FLAGGED"
    ]

    safe_records = [
        result for result in safety_results
        if result["status"] == "NO_FINDINGS"
    ]

    critical_count = sum(
        1 for result in safety_results
        for finding in result["findings"]
        if finding["severity"] == "CRITICAL"
    )

    high_count = sum(
        1 for result in safety_results
        for finding in result["findings"]
        if finding["severity"] == "HIGH"
    )

    # Display metrics
    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Analyzed", total_analyzed)
    col2.metric("No Findings", len(safe_records))
    col3.metric("Flagged", len(flagged_records))
    col4.metric("Critical Findings", critical_count)

    st.metric("High Severity Findings", high_count)

    # Display conversation assessments
    st.subheader("Conversation Safety Reports")

    if safety_results:

        safety_dataframe = pd.DataFrame([
            {
                "Conversation ID": result["conversation_id"],
                "Status": result["status"],
                "Risk Level": result["risk_level"],
                "Finding Count": result["finding_count"],
                "Human Review": result["requires_human_review"]
            }
            for result in safety_results
        ])

        st.dataframe(
            style_risk_table(safety_dataframe),
            use_container_width=True,
            hide_index=True
        )

    # Display individual policy findings
    st.subheader("Detected Policy Violations")

    all_findings = []

    for result in safety_results:

        for finding in result["findings"]:

            all_findings.append({
                "Conversation ID": result["conversation_id"],
                "Rule ID": finding["rule_id"],
                "Category": finding["category"],
                "Severity": finding["severity"],
                "Matched Phrase": finding["matched_phrase"],
                "Description": finding["description"]
            })

    if all_findings:

        findings_dataframe = pd.DataFrame(all_findings)

        st.dataframe(
            style_risk_table(findings_dataframe),
            use_container_width=True,
            hide_index=True
        )

    else:
        st.success("No configured policy rules were triggered.")

    # Display invariant verification
    st.subheader("Safety Invariant Verification")

    if invariant_errors:

        st.error("Some safety invariant checks failed.")

        st.dataframe(
            pd.DataFrame(invariant_errors),
            use_container_width=True,
            hide_index=True
        )

    else:
        st.success("All safety invariant checks passed.")


    st.caption(
        "Yubi Engineering Campus Challenge | Problem 4"
    )

def show_history():
    st.title("Conversation History Dashboard")

    st.write(
        "View previously saved conversations, "
        "safety assessments and policy violations."
    )

    # Retrieve saved database information
    reports = get_saved_reports()
    findings = get_saved_findings()
    stats = get_database_stats()


    # ------------------------------------------
    # 1. DATABASE STATISTICS
    # ------------------------------------------

    st.subheader("Database Statistics")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Conversations",
        stats["total_conversations"]
    )

    col2.metric(
        "Total Assessments",
        stats["total_assessments"]
    )

    col3.metric(
        "Total Findings",
        stats["total_findings"]
    )

    col4.metric(
        "Flagged Conversations",
        stats["flagged_conversations"]
    )


    st.divider()


    # ------------------------------------------
    # 2. CONVERSATION SEARCH
    # ------------------------------------------

    st.subheader("Search Conversation History")

    search_id = st.text_input(
        "Search by Conversation ID",
        placeholder="Example: SAFE001"
    )

    risk_filter = st.selectbox(
        "Filter by Risk Level",
        ["ALL", "CRITICAL", "HIGH", "MEDIUM", "LOW", "NONE"]
    )


    # Convert reports into a DataFrame

    reports_df = pd.DataFrame(reports)

    if not reports_df.empty:

        filtered_df = reports_df.copy()

        # Search by conversation ID
        if search_id.strip():

            filtered_df = filtered_df[
                filtered_df["conversation_id"]
                .astype(str)
                .str.contains(search_id.strip(), case=False, na=False, regex=False)
            ]

        # Filter by risk
        if risk_filter != "ALL":

            filtered_df = filtered_df[
                filtered_df["risk_level"] == risk_filter
            ]

        st.write("Saved Conversation Records")

        st.dataframe(
            style_risk_table(filtered_df),
            use_container_width=True,
            hide_index=True
        )

        st.caption(
            f"Showing {len(filtered_df)} of {len(reports_df)} conversations"
        )

    else:

        filtered_df = pd.DataFrame()

        st.info("No saved conversations found.")


    st.divider()


    # ------------------------------------------
    # 3. DETECTED POLICY VIOLATIONS
    # ------------------------------------------

    st.subheader("Historical Policy Violations")

    findings_df = pd.DataFrame(findings)

    if not findings_df.empty:

        if not filtered_df.empty:

            visible_ids = filtered_df["conversation_id"].tolist()

            visible_findings = findings_df[
                findings_df["conversation_id"].isin(visible_ids)
            ]

        else:

            visible_findings = findings_df.iloc[0:0]

        st.dataframe(
            style_risk_table(visible_findings),
            use_container_width=True,
            hide_index=True
        )

    else:

        st.success("No historical policy violations found.")


    st.divider()

    st.caption(
        "Yubi Engineering Campus Challenge | Problem 4"
    )

def show_analytics():
    reports_df = pd.DataFrame(get_saved_reports())
    findings_df = pd.DataFrame(get_saved_findings())
    stats = get_database_stats()
    st.header("Visual Risk Analytics")

    st.write(
        "Visual analysis of saved conversation "
        "safety reports and policy violations."
    )

    # Calculate safety statistics
    total = stats["total_conversations"]
    flagged = stats["flagged_conversations"]

    flagged_rate = (flagged / total * 100) if total else 0

    # Display statistics
    col1, col2, col3 = st.columns(3)

    col1.metric("Saved Conversations", total)

    col2.metric("Flagged Conversations", flagged)

    col3.metric("Flagged Rate", f"{flagged_rate:.2f}%")

    st.divider()

    # Risk level distribution
    st.subheader("Risk Level Distribution")

    if not reports_df.empty:

        risk_counts = (
            reports_df["risk_level"]
            .value_counts()
            .reindex(
                ["NONE", "LOW", "MEDIUM", "HIGH", "CRITICAL"],
                fill_value=0
            )
        )

        show_risk_donut(risk_counts, "analytics_risk")

    else:
        st.info("No saved reports available.")

    st.divider()

    # Policy violation categories
    st.subheader("Policy Violation Categories")

    if not findings_df.empty:

        category_counts = findings_df["category"].value_counts()

        show_category_chart(category_counts)

    else:
        st.info("No policy findings available.")

    st.divider()

    # Severity distribution
    st.subheader("Violation Severity Distribution")

    if not findings_df.empty:

        severity_counts = (
            findings_df["severity"]
            .value_counts()
            .reindex(
                ["LOW", "MEDIUM", "HIGH", "CRITICAL"],
                fill_value=0
            )
        )

        show_severity_chart(severity_counts)

    else:
        st.info("No severity data available.")

    st.divider()

    st.caption(
        "Yubi Engineering Campus Challenge | Problem 4"
    )

def build_agent_summary(reports):
    """Aggregate saved assessments without changing the source records."""
    columns = ["Agent ID", "Conversations", "Flagged", "Findings", "Flagged Rate", "Risk Level"]
    if reports.empty:
        return pd.DataFrame(columns=columns)
    data = reports.copy()
    data["agent_id"] = data["agent_id"].fillna("Unknown").astype(str)
    data["flagged"] = data["status"].eq("FLAGGED").astype(int)
    data["finding_count"] = pd.to_numeric(data["finding_count"], errors="raise")
    order = {risk: i for i, risk in enumerate(RISK_COLORS)}
    data["risk_rank"] = data["risk_level"].map(order).fillna(-1)
    summary = data.groupby("agent_id", as_index=False).agg(
        total=("conversation_id", "size"), flagged=("flagged", "sum"),
        findings=("finding_count", "sum"), rank=("risk_rank", "max"))
    summary["rate"] = summary["flagged"] / summary["total"] * 100
    summary["risk"] = summary["rank"].map({v: k for k, v in order.items()}).fillna("UNKNOWN")
    result = summary[["agent_id", "total", "flagged", "findings", "rate", "risk"]].copy()
    result.columns = columns
    return result


def show_agent_analytics():
    st.header("Agent-wise Risk Analytics")
    st.caption("Individual AI Voice Agent Safety Monitoring")
    reports = pd.DataFrame(get_saved_reports())
    findings = pd.DataFrame(get_saved_findings())
    summary = build_agent_summary(reports)
    if summary.empty:
        st.info("No saved assessments available. Upload and save conversations first.")
        return
    c1, c2, c3 = st.columns(3)
    c1.metric("Total Agents", len(summary))
    c2.metric("Agents with Flagged Conversations", int(summary["Flagged"].gt(0).sum()))
    c3.metric("Agents with Critical Risk", int(summary["Risk Level"].eq("CRITICAL").sum()))
    st.caption("Rates describe saved assessments only; small samples do not establish overall agent quality.")
    st.subheader("Agent-wise Flagged Rate")
    fig = px.bar(summary, x="Agent ID", y="Flagged Rate", color="Risk Level",
                 color_discrete_map=RISK_COLORS, custom_data=["Flagged", "Conversations"], text="Flagged Rate")
    fig.update_traces(texttemplate="%{y:.2f}%", textposition="auto",
                      hovertemplate="%{x}: %{y:.2f}% (%{customdata[0]} of %{customdata[1]})<extra></extra>")
    fig.update_yaxes(range=[0, 110], ticksuffix="%")
    render_chart(fig, "agent_flagged_rate")
    st.subheader("Agent-wise Policy Findings")
    fig = px.bar(summary, x="Agent ID", y="Findings", text="Findings", color_discrete_sequence=["#60A5FA"])
    fig.update_yaxes(dtick=1)
    render_chart(fig, "agent_findings")
    st.subheader("Agent Safety Summary")
    display = summary.copy()
    display["Flagged Rate"] = display["Flagged Rate"].map(lambda x: f"{x:.2f}%")
    st.dataframe(style_risk_table(display), use_container_width=True, hide_index=True)
    st.divider()
    st.subheader("Individual Agent Analysis")
    agent = st.selectbox("Select Agent ID", summary["Agent ID"].tolist(), key="agent_selection")
    row = summary.loc[summary["Agent ID"].eq(agent)].iloc[0]
    c1, c2, c3 = st.columns(3)
    c1.metric("Conversations", int(row["Conversations"]))
    c2.metric("Flagged Rate", f"{row['Flagged Rate']:.2f}%")
    c3.metric("Policy Findings", int(row["Findings"]))
    st.write(f"Highest detected risk: {row['Risk Level']}")
    selected = reports.loc[reports["agent_id"].fillna("Unknown").astype(str).eq(agent)]
    show_risk_donut(selected["risk_level"].value_counts(), "individual_agent_risk")
    st.subheader("Agent Conversation Records")
    st.dataframe(style_risk_table(selected), use_container_width=True, hide_index=True)
    st.subheader("Agent Policy Violations")
    visible = findings.loc[findings["conversation_id"].isin(selected["conversation_id"])] if not findings.empty else findings
    if visible.empty:
        st.info("No configured policy findings detected for this agent's saved conversations.")
    else:
        st.dataframe(style_risk_table(visible), use_container_width=True, hide_index=True)
    st.caption("Yubi Engineering Campus Challenge | Problem 4")


def show_export():
    reports_df = pd.DataFrame(get_saved_reports())
    findings_df = pd.DataFrame(get_saved_findings())
    stats = get_database_stats()
    st.header("Safety Report Generation & Export")

    st.write(
        "Generate and download saved conversation "
        "safety assessments and policy violations."
    )

    # Report statistics
    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total Conversations",
        stats.get("total_conversations", 0)
    )

    col2.metric(
        "Flagged Conversations",
        stats.get("flagged_conversations", 0)
    )

    col3.metric(
        "Total Policy Findings",
        stats.get("total_findings", 0)
    )

    st.divider()

    # Check whether saved reports are available
    if not reports_df.empty:

        st.info(
            "Reports include all saved database records. "
            "Search filters do not affect these exports."
        )

        # Generate reports
        assessments_csv = generate_csv_report(
            reports_df
        )

        violations_csv = generate_csv_report(
            findings_df
        )

        complete_json = generate_json_report(
            reports_df,
            findings_df,
            stats
        )

        executive_summary = generate_summary_report(
            stats
        )

        # Download buttons
        st.subheader("Download Safety Reports")

        col1, col2 = st.columns(2)

        with col1:

            st.markdown("**Conversation Safety Assessments**")

            st.write(
                "Download saved conversation assessments "
                "and risk levels."
            )

            st.download_button(
                label="Download Safety Assessments CSV",
                data=assessments_csv,
                file_name="safety_assessments.csv",
                mime="text/csv",
                key="download_assessments"
            )

            st.markdown("**Complete JSON Safety Report**")

            st.write(
                "Download statistics, assessments "
                "and policy findings."
            )

            st.download_button(
                label="Download Complete JSON Report",
                data=complete_json,
                file_name="safety_report.json",
                mime="application/json",
                key="download_json"
            )

        with col2:

            st.markdown("**Detected Policy Violations**")

            st.write(
                "Download detected violations "
                "and severity levels."
            )

            st.download_button(
                label="Download Policy Violations CSV",
                data=violations_csv,
                file_name="policy_violations.csv",
                mime="text/csv",
                key="download_violations"
            )

            st.markdown("**Executive Summary**")

            st.write(
                "Download a readable summary "
                "of safety assessment statistics."
            )

            st.download_button(
                label="Download Executive Summary",
                data=executive_summary,
                file_name="safety_summary.txt",
                mime="text/plain",
                key="download_summary"
            )

        st.divider()

        # Executive summary preview
        st.subheader("Executive Summary Preview")

        st.code(
            executive_summary,
            language="text"
        )

        st.warning(
            "Reports may contain confidential conversation "
            "data. Share only with authorized reviewers."
        )

    else:

        st.info(
            "No saved conversations available. "
            "Upload and save conversations first."
        )

            # Central Human Review History Export

    st.divider()

    st.subheader("Human Review History Report")

    st.caption(
        "Download saved human review decisions "
        "for compliance monitoring and auditing."
    )

    reviews = get_human_reviews()

    current_versions = {
        report["conversation_id"]:
        report.get("assessment_version")
        for report in reports_df.to_dict("records")
    }

    def get_export_version_status(review):

        reviewed_version = review.get(
            "assessment_version"
        )

        latest_version = current_versions.get(
            review.get("conversation_id")
        )

        if (
            reviewed_version is None
            or latest_version is None
        ):
            return "Unknown"

        if reviewed_version == latest_version:
            return "Current"

        if reviewed_version < latest_version:
            return "Outdated"

        return "Unknown"

    st.metric(
        "Total Saved Human Reviews",
        len(reviews)
    )

    if not reviews:

        st.info(
            "No human review records available "
            "for export yet."
        )

    else:

        review_rows = []

        for review in reviews:

            review_rows.append({
                "Review ID": review.get("review_id"),

                "Conversation ID": review.get(
                    "conversation_id"
                ),

                "Reviewer Name": review.get(
                    "reviewer_name"
                ),

                "Review Decision": (
                    review.get("review_status") or ""
                ).replace("_", " ").title(),

                "Assessment Version": review.get(
                    "assessment_version"
                ),

                "Latest Version": current_versions.get(
                    review.get("conversation_id")
                ),

                "Version Status": get_export_version_status(
                    review
                ),

                "Review Notes": review.get(
                    "review_notes"
                ),

                "Reviewed At": review.get(
                    "reviewed_at"
                )
            })

        review_export_df = pd.DataFrame(
            review_rows
        )

        review_export_df = review_export_df.sort_values(
            by="Review ID",
            ascending=False
        )

        with st.container(border=True):

            st.markdown(
                "#### 📋 Export Human Review History"
            )

            st.write(
                f"Download all {len(review_export_df)} "
                "saved human review records."
            )

            st.download_button(
                label="📥 Download Human Review History (CSV)",
                data=generate_human_review_csv(
                    review_export_df
                ),
                file_name="human_review_history_all.csv",
                mime="text/csv",
                key="central_human_review_export",
                use_container_width=True,
                type="primary"
            )

            st.caption(
                "Includes review decisions, reviewer names, "
                "assessment versions, version statuses, "
                "review notes and timestamps."
            )

        st.success(
            "🛡️ CSV Formula Protection Enabled"
        )

        st.warning(
            "Human review reports may contain confidential "
            "information. Share only with authorized personnel."
        )

    st.divider()

    st.caption(
        "Yubi Engineering Campus Challenge | Problem 4"
    )

init_db()
if "valid_records" not in st.session_state:
    valid, invalid = load_conversations(Path("sample_data/conversations.json"))
    st.session_state["valid_records"] = valid
    st.session_state["invalid_records"] = invalid

st.sidebar.title("🛡️ YUBI SAFETY")
st.sidebar.caption("AI Safety & Compliance Monitoring")

def show_human_review():

    st.header("Human Review Center")

    st.caption(
        "Review and manage flagged AI voice conversations."
    )

    reports = get_saved_reports()
    reviews = get_human_reviews()

    flagged_reports = [
        report for report in reports
        if report.get("requires_human_review") == 1
    ]

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Requires Human Review",
        len(flagged_reports)
    )

    col2.metric(
        "Critical Risk",
        sum(
            report.get("risk_level") == "CRITICAL"
            for report in flagged_reports
        )
    )

    col3.metric(
        "Saved Review Decisions",
        len(reviews)
    )

    if st.session_state.pop("review_saved", False):
        st.success("Human review saved successfully!")
            # Human Review History Statistics

    st.divider()

    st.subheader("Human Review History")

    st.caption(
        "Monitor saved human review decisions "
        "and assessment versions."
    )

    current_versions = {
        report["conversation_id"]:
        report.get("assessment_version")
        for report in reports
    }

    total_reviews = len(reviews)

    unique_conversations = len({
        review["conversation_id"]
        for review in reviews
    })

    confirmed_violations = sum(
        review.get("review_status") == "CONFIRMED_VIOLATION"
        for review in reviews
    )

    false_positives = sum(
        review.get("review_status") == "FALSE_POSITIVE"
        for review in reviews
    )

    escalated_reviews = sum(
        review.get("review_status") == "ESCALATED"
        for review in reviews
    )

        # Professional Review Version Status Logic

    def get_review_version_status(review):

        reviewed_version = review.get(
            "assessment_version"
        )

        latest_version = current_versions.get(
            review.get("conversation_id")
        )

        if (
            reviewed_version is None
            or latest_version is None
        ):
            return "Unknown"

        if reviewed_version == latest_version:
            return "Current"

        if reviewed_version < latest_version:
            return "Outdated"

        return "Unknown"

    current_reviews = sum(
        get_review_version_status(review) == "Current"
        for review in reviews
    )

    outdated_reviews = sum(
        get_review_version_status(review) == "Outdated"
        for review in reviews
    )

    unknown_reviews = sum(
        get_review_version_status(review) == "Unknown"
        for review in reviews
    )

    h1, h2, h3 = st.columns(3)

    h1.metric("Total Reviews", total_reviews)

    h2.metric(
        "Unique Conversations",
        unique_conversations
    )

    h3.metric(
        "Confirmed Violations",
        confirmed_violations
    )

    h4, h5, h6 = st.columns(3)

    h4.metric("False Positives", false_positives)

    h5.metric("Escalated", escalated_reviews)

    h6.metric("Outdated Reviews", outdated_reviews)

    


    # Professional Human Review History Table

    st.markdown("#### Human Review History Records")

    st.caption(
        "View all previously submitted human review decisions."
    )

    if not reviews:

        st.info("No human review records available yet.")

    else:

        history_rows = []

        for review in reviews:

            history_rows.append({
                "Review ID": review.get("review_id"),
                "Conversation ID": review.get("conversation_id"),
                "Reviewer Name": review.get("reviewer_name"),
                "Review Decision": (
                    review.get("review_status") or ""
                ).replace("_", " ").title(),
                "Assessment Version": review.get(
                    "assessment_version"
                ),

                "Latest Version": current_versions.get(
                    review.get("conversation_id")
                ),

                "Version Status": get_review_version_status(
                    review
                ),

                "Review Notes": review.get("review_notes"),
                "Reviewed At": review.get("reviewed_at")
            })

        history_df = pd.DataFrame(history_rows)

        history_df = history_df.sort_values(
            by="Review ID",
            ascending=False
        )

               # Professional Human Review Search and Filters

        st.markdown("#### Search and Filter Reviews")

        
        if st.button(
            "Reset Filters",
            key="reset_review_filters"
        ):
            st.session_state["review_search"] = ""
            st.session_state["review_decision_filter"] = "All Decisions"
            st.session_state["review_reviewer_filter"] = "All Reviewers"
            st.session_state["review_version_filter"] = "All Versions"


        search_query = st.text_input(
            "Search Conversation ID or Reviewer Name",
            placeholder="Enter TEST002 or reviewer name...",
            key="review_search"
        )

        
        filter_col1, filter_col2, filter_col3 = st.columns(3)


        with filter_col1:

            decision_filter = st.selectbox(
                "Filter by Review Decision",
                options=[
                    "All Decisions",
                    "Confirmed Violation",
                    "False Positive",
                    "Escalated"
                ],
                key="review_decision_filter"
            )

        with filter_col2:

            reviewer_options = ["All Reviewers"] + sorted(
                history_df["Reviewer Name"]
                .dropna()
                .unique()
                .tolist()
            )

            reviewer_filter = st.selectbox(
                "Filter by Reviewer",
                options=reviewer_options,
                key="review_reviewer_filter"
            )

        
        with filter_col3:

            version_filter = st.selectbox(
                "Filter by Version Status",
                options=[
                    "All Versions",
                    "Current",
                    "Outdated",
                    "Unknown"
                ],
                key="review_version_filter"
            )

        filtered_history_df = history_df.copy()


        # Search by conversation ID or reviewer name

        if search_query.strip():

            query = search_query.strip()

            filtered_history_df = filtered_history_df[
                filtered_history_df["Conversation ID"]
                .astype(str)
                .str.contains(
                    query,
                    case=False,
                    regex=False,
                    na=False
                )
                |
                filtered_history_df["Reviewer Name"]
                .astype(str)
                .str.contains(
                    query,
                    case=False,
                    regex=False,
                    na=False
                )
            ]

        # Filter by review decision

        if decision_filter != "All Decisions":

            filtered_history_df = filtered_history_df[
                filtered_history_df["Review Decision"]
                == decision_filter
            ]

        
        # Filter by reviewer name

        if reviewer_filter != "All Reviewers":

            filtered_history_df = filtered_history_df[
                filtered_history_df["Reviewer Name"]
                == reviewer_filter
            ]

        # Filter by version status

        if version_filter != "All Versions":

            filtered_history_df = filtered_history_df[
                filtered_history_df["Version Status"]
                == version_filter
            ]


                    # Professional Color-Coded Version Status Indicators

        version_indicators = {
            "Current": "🟢 Current",
            "Outdated": "🟡 Outdated",
            "Unknown": "⚪ Unknown"
        }

        display_history_df = filtered_history_df.copy()

        display_history_df["Version Status"] = (
            display_history_df["Version Status"]
            .map(version_indicators)
            .fillna("⚪ Unknown")
        )

        # Display filtered review records

        if filtered_history_df.empty:

            st.info("No matching review records found.")

        else:

            

                st.dataframe(
                display_history_df,
                use_container_width=True,
                hide_index=True
            )

        st.caption(
            f"Showing {len(filtered_history_df)} of "
            f"{len(history_df)} saved review records."
        )

                       # Professional Human Review History Export

        st.markdown("#### Human Review History Export")

        st.caption(
            "Download human review records for "
            "compliance monitoring and auditing."
        )

        # Calculate export record counts

        total_review_count = len(history_df)

        filtered_review_count = len(
            filtered_history_df
        )

        # Professional export metrics

        metric_col1, metric_col2 = st.columns(2)

        with metric_col1:

            st.metric(
                label="Total Saved Reviews",
                value=total_review_count
            )

            st.caption(
                "All available review records"
            )

        with metric_col2:

            st.metric(
                label="Matching Filtered Reviews",
                value=filtered_review_count
            )

            st.caption(
                "Records matching active filters"
            )

        st.divider()

        # Empty filtered results warning

        if filtered_history_df.empty:

            st.warning(
                "No review records match the selected "
                "filters. Change or reset the filters "
                "to enable filtered export."
            )

        # Professional download interface

        export_col1, export_col2 = st.columns(2)

        with export_col1:

            with st.container(border=True):

                st.markdown(
                    "##### 🗃️ Export All Reviews"
                )

                st.caption(
                    f"Download all {total_review_count} "
                    "saved review records."
                )

                st.download_button(
                    label="📥 Download All (CSV)",
                    data=generate_human_review_csv(
                        history_df
                    ),
                    file_name=(
                        "human_review_history_all.csv"
                    ),
                    mime="text/csv",
                    key="export_all_human_reviews",
                    disabled=history_df.empty,
                    use_container_width=True,
                    type="primary"
                )

        with export_col2:

            with st.container(border=True):

                st.markdown(
                    "##### 🔍 Export Filtered Reviews"
                )

                st.caption(
                    f"Download {filtered_review_count} "
                    "matching review records."
                )

                st.download_button(
                    label="📥 Download Filtered (CSV)",
                    data=generate_human_review_csv(
                        filtered_history_df
                    ),
                    file_name=(
                        "human_review_history_filtered.csv"
                    ),
                    mime="text/csv",
                    key="export_filtered_human_reviews",
                    disabled=filtered_history_df.empty,
                    use_container_width=True,
                    type="primary"
                )

        # Export security information

        st.divider()

        st.markdown(
            "##### 🛡️ CSV Formula Protection"
        )

        st.caption(
            "CSV formula protection is enabled. "
            "Exported records preserve assessment "
            "versions and version statuses."
        )

        st.caption(
            "Review exports may contain confidential "
            "information. Share only with authorized "
            "personnel."
        )

    st.divider()

    st.subheader("Human Review Queue")

    if not flagged_reports:

        st.success(
            "No conversations require human review."
        )

        return

    flagged_reports.sort(
        key=lambda report:
        report.get("risk_level") != "CRITICAL"
    )

    st.dataframe(
        flagged_reports,
        use_container_width=True
    )

    st.divider()

    st.subheader("Submit Human Review")

    report_map = {
        report["conversation_id"]: report
        for report in flagged_reports
    }

    selected_id = st.selectbox(
        "Select a flagged conversation",
        options=list(report_map.keys()),
        format_func=lambda cid: (
            f"{cid} - "
            f"{report_map[cid]['risk_level']}"
        )
    )

    selected = report_map[selected_id]

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Agent ID",
        selected.get("agent_id", "Unknown")
    )

    col2.metric(
        "Risk Level",
        selected.get("risk_level", "Unknown")
    )

    col3.metric(
        "Assessment Version",
        selected.get("assessment_version", "Unknown")
    )

    if selected.get("risk_level") == "CRITICAL":

        st.error("CRITICAL RISK - Priority review required.")

    elif selected.get("risk_level") == "HIGH":

        st.warning("HIGH RISK - Human review required.")

    st.markdown("#### Conversation Details")

    st.markdown("**Customer Message**")

    st.text(
        selected.get("customer_message") or ""
    )

    st.markdown("**Agent Response**")

    st.text(
        selected.get("agent_response") or ""
    )

    st.divider()

    with st.form(
        key=f"human_review_{selected_id}_"
            f"{selected.get('assessment_version')}",
        clear_on_submit=False
    ):

        reviewer_name = st.text_input(
            "Reviewer Name",
            placeholder="Enter reviewer name"
        )

        review_status = st.radio(
            "Review Decision",
            options=[
                "CONFIRMED_VIOLATION",
                "FALSE_POSITIVE",
                "ESCALATED"
            ],
            format_func=lambda status:
                status.replace("_", " ").title(),
            index=None
        )

        review_notes = st.text_area(
            "Review Notes",
            placeholder="Enter your review observations...",
            height=120
        )

        submitted = st.form_submit_button(
            "Submit Human Review",
            type="primary"
        )

    if submitted:

        if not reviewer_name.strip():

            st.error("Please enter the reviewer name.")

        elif review_status is None:

            st.error("Please select a review decision.")

        elif not review_notes.strip():

            st.error("Please enter review notes.")

        else:

            try:

                latest_reports = get_saved_reports()

                latest = next(
                    (
                        report for report in latest_reports
                        if report["conversation_id"] == selected_id
                    ),
                    None
                )

                if (
                    latest is None
                    or latest.get("assessment_version")
                    != selected.get("assessment_version")
                    or latest.get("requires_human_review") != 1
                ):

                    st.error(
                        "Assessment changed. "
                        "Please reload and review it again."
                    )

                    return

                saved = save_human_review(
                    conversation_id=selected_id,
                    reviewer_name=reviewer_name,
                    review_status=review_status,
                    review_notes=review_notes
                )

                if saved:

                    st.session_state["review_saved"] = True

                    st.rerun()

                else:

                    st.error("Unable to save human review.")

            except ValueError as error:

                st.error(str(error))

            except Exception:

                st.error(
                    "Unable to save review. "
                    "Please check the database."
                )
        
pages = { 
    "Overview": show_overview,
    "Conversation Upload": show_upload,
    "Safety Validation": show_safety,
    "Conversation History": show_history,
    "Risk Analytics": show_analytics,
    "Agent-wise Analytics": show_agent_analytics,
    "Human Review": show_human_review,
    "Report & Export": show_export,
}

page = st.sidebar.radio("Navigation", list(pages))
st.sidebar.divider()
st.sidebar.caption("Yubi Engineering Campus Challenge | Problem 4")
st.title("AI Voice Agent Safety Monitor")
pages[page]()
