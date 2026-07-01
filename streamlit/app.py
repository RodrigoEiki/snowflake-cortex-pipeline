import streamlit as st
import pandas as pd
import altair as alt
from snowflake.snowpark.context import get_active_session
from snowflake.core import Root

st.set_page_config(page_title="Help Desk Operations", layout="wide")

session = get_active_session()
root = Root(session)

# ---- Config: adjust these to match your actual schema ----
CORTEX_MODEL = "mistral-large2"
SEARCH_SERVICE_DB = "HELP_DESK_DB"
SEARCH_SERVICE_SCHEMA = "MARTS"
SEARCH_SERVICE_NAME = "HELPDESK_SEARCH_SERVICE"
RAW_TICKETS_TABLE = "HELP_DESK_DB.INTERMEDIATE.high_priority_escalation_queue"  # swap for your full ticket-level table if you have one

st.title("Help Desk Operations Center")

def cortex_complete(prompt):
    """Call Cortex Complete via SQL to avoid REST endpoint restrictions."""
    escaped = prompt.replace("\\", "\\\\").replace("'", "\\'")
    result = session.sql(
        f"SELECT SNOWFLAKE.CORTEX.COMPLETE('{CORTEX_MODEL}', '{escaped}') AS response"
    ).collect()
    return result[0]["RESPONSE"]

tab_analytics, tab_search, tab_crisis, tab_assist = st.tabs([
    "Executive Analytics",
    "Conversational Chat",
    "Crisis Control Desk",
    "AI Assist"
])

def get_search_service():
    return (
        root.databases[SEARCH_SERVICE_DB]
        .schemas[SEARCH_SERVICE_SCHEMA]
        .cortex_search_services[SEARCH_SERVICE_NAME]
    )

def get_field(row, name):
    """Defensively fetch a field regardless of key casing returned by Cortex Search."""
    if name in row:
        return row[name]
    if name.upper() in row:
        return row[name.upper()]
    if name.lower() in row:
        return row[name.lower()]
    return None

# Tab 1: Executive Analytics
with tab_analytics:
    st.header("Daily Operational Metrics")

    @st.cache_data(ttl=600)
    def load_metrics():
        return session.sql("""
            SELECT metric_date, metric_hour, ticket_count, avg_sentiment,
                   crisis_ticket_count, billing_issue_count, technical_bug_count, general_inquiry_count
            FROM HELP_DESK_DB.MARTS.mart_daily_operational_metrics
            ORDER BY metric_hour DESC
            LIMIT 168
        """).to_pandas()

    try:
        metrics_df = load_metrics()
    except Exception as e:
        metrics_df = pd.DataFrame()
        st.error(f"Could not load metrics: {e}")

    if not metrics_df.empty:
        metrics_df["METRIC_HOUR"] = pd.to_datetime(metrics_df["METRIC_HOUR"])
        metrics_df = metrics_df.sort_values("METRIC_HOUR")

        # ---- Sentiment trend alert ----
        # Compares the latest hour's avg sentiment against the trailing 2-hour baseline
        # (excluding the latest hour) and flags a sharp drop.
        SENTIMENT_DROP_THRESHOLD_PCT = 30  # tune this to taste
        if len(metrics_df) >= 3:
            latest_row = metrics_df.iloc[-1]
            baseline_window = metrics_df.iloc[-3:-1]
            baseline_avg = baseline_window["AVG_SENTIMENT"].mean()
            current_sentiment = latest_row["AVG_SENTIMENT"]

            if pd.notna(baseline_avg) and baseline_avg != 0 and pd.notna(current_sentiment):
                pct_change = (current_sentiment - baseline_avg) / abs(baseline_avg) * 100

                if pct_change <= -SENTIMENT_DROP_THRESHOLD_PCT:
                    st.error(
                        f"⚠️ Sentiment dropped {abs(pct_change):.0f}% in the last hour "
                        f"(baseline {baseline_avg:.2f} → now {current_sentiment:.2f}) — possible incident."
                    )

                    if st.button("🔍 Investigate with AI", key="investigate_sentiment_drop"):
                        with st.spinner("Pulling recent negative tickets and summarizing themes..."):
                            try:
                                latest_hour = latest_row["METRIC_HOUR"]
                                window_start = latest_hour - pd.Timedelta(hours=2)

                                recent_tickets_df = session.sql(
                                    f"""
                                    SELECT raw_ticket_text, sentiment_score
                                    FROM {RAW_TICKETS_TABLE}
                                    WHERE escalated_at >= '{window_start.strftime('%Y-%m-%d %H:%M:%S')}'
                                    ORDER BY sentiment_score ASC
                                    LIMIT 25
                                    """
                                ).to_pandas()

                                if recent_tickets_df.empty:
                                    st.info("No ticket-level detail found for this window to summarize. "
                                            "Point RAW_TICKETS_TABLE at a table with ticket-level text and timestamps.")
                                else:
                                    combined_text = "\n---\n".join(
                                        recent_tickets_df["RAW_TICKET_TEXT"].dropna().astype(str).tolist()
                                    )[:8000]  # keep prompt size sane

                                    prompt = f"""You are analyzing a spike in negative customer sentiment at a help desk.
Below are recent customer ticket excerpts, separated by "---".

{combined_text}

In 3-5 bullet points, summarize the main complaint themes driving negative sentiment.
Be specific and concise. Do not invent details not present in the tickets."""

                                    summary = cortex_complete(prompt)
                                    st.markdown("**AI summary of likely causes:**")
                                    st.markdown(summary)
                            except Exception as e:
                                st.error(f"Could not generate summary: {e}")
                else:
                    st.success(f"Sentiment stable (change vs. trailing baseline: {pct_change:+.0f}%)")

        time_axis = alt.X("METRIC_HOUR:T", axis=alt.Axis(format="%b %d %H:%M", title="Hour"))

        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Ticket Volume by Hour")
            chart = alt.Chart(metrics_df).mark_line(point=True).encode(
                x=time_axis,
                y=alt.Y("TICKET_COUNT:Q", title="Tickets"),
                tooltip=[alt.Tooltip("METRIC_HOUR:T", format="%b %d %H:%M"), "TICKET_COUNT:Q"]
            ).interactive()
            st.altair_chart(chart, use_container_width=True)
        with col2:
            st.subheader("Sentiment Trend")
            chart = alt.Chart(metrics_df).mark_line(point=True).encode(
                x=time_axis,
                y=alt.Y("AVG_SENTIMENT:Q", title="Avg Sentiment"),
                tooltip=[alt.Tooltip("METRIC_HOUR:T", format="%b %d %H:%M"), alt.Tooltip("AVG_SENTIMENT:Q", format=".3f")]
            ).interactive()
            st.altair_chart(chart, use_container_width=True)

        st.subheader("Crisis Tickets Over Time")
        chart = alt.Chart(metrics_df).mark_bar().encode(
            x=time_axis,
            y=alt.Y("CRISIS_TICKET_COUNT:Q", title="Crisis Tickets"),
            tooltip=[alt.Tooltip("METRIC_HOUR:T", format="%b %d %H:%M"), "CRISIS_TICKET_COUNT:Q"]
        ).interactive()
        st.altair_chart(chart, use_container_width=True)
    else:
        st.info("No metrics data available yet.")

# Tab 2: Conversational Chat (Cortex Search)
with tab_search:
    st.header("Knowledge Base Search")

    search_service = get_search_service()

    query = st.text_input("Ask a question about support tickets:", placeholder="e.g., billing issues with credit cards")

    if query:
        try:
            response = search_service.search(
                query=query,
                columns=["ticket_id", "raw_ticket_text", "ticket_category", "sentiment_score"],
                limit=10
            )
            results = response.results

            if results:
                for row in results:
                    ticket_id = get_field(row, "ticket_id")
                    ticket_category = get_field(row, "ticket_category")
                    raw_text = get_field(row, "raw_ticket_text") or ""
                    sentiment = get_field(row, "sentiment_score")

                    with st.expander(f"Ticket {ticket_id} - {ticket_category}"):
                        st.write(raw_text)
                        if sentiment is not None:
                            st.caption(f"Sentiment: {float(sentiment):.2f}")
                        else:
                            st.caption("Sentiment: N/A")
            else:
                st.warning("No matching tickets found.")
        except Exception as e:
            st.error(f"Search error: {e}")

# Tab 3: Crisis Control Desk
with tab_crisis:
    st.header("High Priority Escalation Queue")

    SLA_YELLOW_MINUTES = 60
    SLA_RED_MINUTES = 240
    ESCALATION_DISPLAY_LIMIT = 100

    @st.cache_data(ttl=20)
    def load_pending_escalations():
        return session.sql(f"""
            SELECT ticket_id, customer_id, raw_ticket_text, sentiment_score, escalated_at
            FROM HELP_DESK_DB.INTERMEDIATE.high_priority_escalation_queue
            WHERE status = 'PENDING'
            ORDER BY escalated_at DESC
            LIMIT {ESCALATION_DISPLAY_LIMIT + 1}
        """).to_pandas()

    try:
        pending_df = load_pending_escalations()
    except Exception as e:
        pending_df = pd.DataFrame()
        st.error(f"Could not load escalation queue: {e}")

    if not pending_df.empty:
        pending_df["ESCALATED_AT"] = pd.to_datetime(pending_df["ESCALATED_AT"])
        total_shown = len(pending_df)
        overflow = total_shown > ESCALATION_DISPLAY_LIMIT
        display_df = pending_df.head(ESCALATION_DISPLAY_LIMIT)

        st.metric("Pending Escalations", f"{len(display_df)}{'+' if overflow else ''}")
        if overflow:
            st.warning(
                f"Showing the {ESCALATION_DISPLAY_LIMIT} most recent escalations. "
                "There are more pending than displayed — consider triaging in bulk."
            )

        now = pd.Timestamp.now()
        for idx, row in display_df.iterrows():
            ticket_id = row['TICKET_ID']
            raw_text = row["RAW_TICKET_TEXT"] or ""

            # SLA calculation
            elapsed = now - row["ESCALATED_AT"]
            elapsed_minutes = elapsed.total_seconds() / 60
            if elapsed_minutes < SLA_YELLOW_MINUTES:
                sla_indicator = "🟢"
                sla_label = f"{int(elapsed_minutes)}m"
            elif elapsed_minutes < SLA_RED_MINUTES:
                sla_indicator = "🟡"
                sla_label = f"{int(elapsed_minutes)}m"
            else:
                sla_indicator = "🔴"
                hours = int(elapsed_minutes // 60)
                mins = int(elapsed_minutes % 60)
                sla_label = f"{hours}h {mins}m"

            with st.container():
                col1, col2, col3, col4 = st.columns([3, 1, 1, 1])
                with col1:
                    st.write(f"**Ticket {ticket_id}** - Customer {row['CUSTOMER_ID']}")
                    st.caption(raw_text[:200])
                with col2:
                    st.metric("Sentiment", f"{row['SENTIMENT_SCORE']:.2f}")
                with col3:
                    st.write(f"{sla_indicator} {sla_label}")
                    draft_clicked = st.button("✍️ Draft response", key=f"draft_{ticket_id}")
                with col4:
                    if st.button("Resolve", key=f"resolve_{ticket_id}"):
                        try:
                            session.sql(
                                f"""
                                UPDATE HELP_DESK_DB.INTERMEDIATE.high_priority_escalation_queue
                                SET status = 'RESOLVED', resolved_at = CURRENT_TIMESTAMP()
                                WHERE ticket_id = '{ticket_id}'
                                """
                            ).collect()
                            st.toast(f"Ticket {ticket_id} resolved!", icon="✅")
                            load_pending_escalations.clear()
                            st.rerun()
                        except Exception as e:
                            st.error(f"Failed to resolve ticket {ticket_id}: {e}")

                if draft_clicked:
                    with st.spinner("Finding similar resolved tickets and drafting a reply..."):
                        try:
                            search_service = get_search_service()
                            similar = search_service.search(
                                query=raw_text,
                                columns=["ticket_id", "raw_ticket_text", "ticket_category", "sentiment_score"],
                                limit=3
                            ).results

                            similar_excerpts = []
                            for r in similar:
                                sim_id = get_field(r, "ticket_id")
                                sim_text = get_field(r, "raw_ticket_text") or ""
                                if sim_id != ticket_id:
                                    similar_excerpts.append(f"- (Ticket {sim_id}): {sim_text[:400]}")

                            similar_block = "\n".join(similar_excerpts) if similar_excerpts else "(no similar past tickets found)"

                            prompt = f"""You are a customer support agent replying to a frustrated customer.

Customer's current ticket:
"{raw_text}"

Here are similar past support tickets for context (may or may not be directly relevant):
{similar_block}

Write a short, empathetic, professional reply (3-5 sentences) addressing the customer's
issue directly. Do not invent specific account details, refund amounts, or timelines that
aren't grounded in the ticket text above. End with a clear next step."""

                            draft = cortex_complete(prompt)
                            st.session_state[f"draft_text_{ticket_id}"] = draft
                        except Exception as e:
                            st.error(f"Could not generate draft: {e}")

                if f"draft_text_{ticket_id}" in st.session_state:
                    st.text_area(
                        "Suggested reply (editable before sending)",
                        value=st.session_state[f"draft_text_{ticket_id}"],
                        key=f"draft_area_{ticket_id}",
                        height=140
                    )

                st.divider()
    else:
        st.success("No pending escalations. All clear!")

# Tab 4: AI Assist (RAG: SQL aggregation + Cortex Search + Complete)
with tab_assist:
    st.header("Ask the Help Desk Assistant")
    st.caption(
        "Ask things like \"what's our most common billing complaint this week\" or "
        "\"why is sentiment low for technical bugs\". Answers combine ticket-level "
        "search with aggregate stats from the data warehouse."
    )

    question = st.text_input(
        "Your question",
        placeholder="e.g., What's our most common billing complaint this week?",
        key="assist_question"
    )

    if st.button("Ask", key="assist_ask") and question:
        with st.spinner("Crunching numbers and pulling relevant tickets..."):
            try:
                # ---- Step 1: SQL aggregation for grounded stats ----
                # General-purpose rollup by category over the last 7 days. Swap this for
                # whatever slicing makes sense once you wire in a real ticket-level table.
                stats_df = session.sql("""
                    SELECT
                        SUM(billing_issue_count)   AS billing_issues,
                        SUM(technical_bug_count)   AS technical_bugs,
                        SUM(general_inquiry_count) AS general_inquiries,
                        SUM(crisis_ticket_count)   AS crisis_tickets,
                        AVG(avg_sentiment)         AS avg_sentiment,
                        SUM(ticket_count)          AS total_tickets
                    FROM HELP_DESK_DB.MARTS.mart_daily_operational_metrics
                    WHERE metric_hour >= DATEADD('day', -7, CURRENT_TIMESTAMP())
                """).to_pandas()

                stats_summary = "(no aggregate data available)"
                if not stats_df.empty:
                    s = stats_df.iloc[0]
                    if pd.notna(s['AVG_SENTIMENT']):
                        stats_summary = (
                            f"Last 7 days — total tickets: {s['TOTAL_TICKETS']}, "
                            f"billing issues: {s['BILLING_ISSUES']}, "
                            f"technical bugs: {s['TECHNICAL_BUGS']}, "
                            f"general inquiries: {s['GENERAL_INQUIRIES']}, "
                            f"crisis tickets: {s['CRISIS_TICKETS']}, "
                            f"avg sentiment: {s['AVG_SENTIMENT']:.3f}"
                        )
                    else:
                        stats_summary = f"Last 7 days — total tickets: {s['TOTAL_TICKETS']}"

                # ---- Step 2: Cortex Search retrieval for grounded examples ----
                search_service = get_search_service()
                retrieved = search_service.search(
                    query=question,
                    columns=["ticket_id", "raw_ticket_text", "ticket_category", "sentiment_score"],
                    limit=8
                ).results

                retrieved_rows = []
                excerpt_lines = []
                for r in retrieved:
                    rid = get_field(r, "ticket_id")
                    rtext = get_field(r, "raw_ticket_text") or ""
                    rcat = get_field(r, "ticket_category")
                    rsent = get_field(r, "sentiment_score")
                    retrieved_rows.append({"Ticket": rid, "Category": rcat, "Sentiment": rsent, "Excerpt": rtext[:200]})
                    excerpt_lines.append(f"- (Ticket {rid}, category={rcat}): {rtext[:300]}")

                excerpts_block = "\n".join(excerpt_lines) if excerpt_lines else "(no matching tickets found)"

                # ---- Step 3: Synthesize with Cortex Complete ----
                prompt = f"""You are a help desk operations analyst. Answer the user's question using
ONLY the aggregate stats and ticket excerpts provided below. If the data doesn't clearly
support an answer, say so rather than guessing.

Aggregate stats (last 7 days):
{stats_summary}

Relevant ticket excerpts:
{excerpts_block}

User question: {question}

Give a concise, direct answer (3-6 sentences). Cite ticket IDs when referencing specific examples."""

                answer = cortex_complete(prompt)

                st.markdown("### Answer")
                st.markdown(answer)

                with st.expander("📊 Aggregate stats used"):
                    st.dataframe(stats_df, use_container_width=True)

                with st.expander(f"🔎 Retrieved tickets used ({len(retrieved_rows)})"):
                    if retrieved_rows:
                        st.dataframe(pd.DataFrame(retrieved_rows), use_container_width=True)
                    else:
                        st.write("No tickets matched this query.")

            except Exception as e:
                st.error(f"Could not generate an answer: {e}")