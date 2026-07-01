# CoCo CLI Context Bootstrap: Native Helpdesk Platform

This document serves as the foundational architectural context for generating system objects via CoCo CLI. All generated elements must strictly conform to the schemas, naming conventions, and layer boundaries specified below.

---

## 1. Environment & Database Configuration
* **Database Name:** `HELP_DESK_DB`
* **Isolated Infrastructure Schema:** `RAW` (Managed exclusively by Snowpipe)
* **dbt-Managed Layer Schemas:** `STAGING`, `INTERMEDIATE`, `MARTS`

---

## 2. Structural Component Matrix

### Block A: Raw Ingestion Structure
* **Target Object:** `HELP_DESK_DB.RAW.support_tickets_landing`
* **Infrastructure Type:** Append-only table fed by a serverless Snowpipe reading from an internal stage `HELP_DESK_DB.RAW.incoming_ticket_stage`.
* **Column Specs:**
  * `metadata_file_name` (VARCHAR)
  * `metadata_row_number` (NUMBER)
  * `ingested_at` (TIMESTAMP_NTZ)
  * `raw_payload` (VARIANT) -> Catches raw JSON customer text and IDs.

### Block B: dbt Staging Model (`stg_support_logs.sql`)
* **Target Object:** `HELP_DESK_DB.STAGING.stg_support_logs`
* **Logic Boundary:** References the source `HELP_DESK_DB.RAW.support_tickets_landing`. Flattens `raw_payload`, aliases `user_id` to `customer_id`, aliases `interaction_text` to `raw_ticket_text`, and casts types cleanly.

### Block C: dbt Intermediate AI Model (`int_enriched_tickets.sql`)
* **Target Object:** `HELP_DESK_DB.INTERMEDIATE.int_enriched_tickets`
* **Materialization Strategy:** `incremental` based on `ingested_at`.
* **Cortex AI Enriched Engines via SQL Compilation:**
  1. `sentiment_score` -> Calculated via `SNOWFLAKE.CORTEX.SENTIMENT(raw_ticket_text)`
  2. `ticket_category` -> Calculated via `SNOWFLAKE.CORTEX.CLASSIFY_TEXT(raw_ticket_text, ['Billing Issue', 'Technical Bug', 'Account Cancellation', 'General Inquiry'])`
  3. `extracted_payment` -> Calculated via `SNOWFLAKE.CORTEX.EXTRACT_ANSWER(raw_ticket_text, 'What payment method is mentioned?')`

### Block D: Event Automation & Triage
* **The Stream:** `HELP_DESK_DB.INTERMEDIATE.int_ticket_stream` sitting directly on top of the intermediate model table.
* **The Task:** `HELP_DESK_DB.INTERMEDIATE.triage_crisis_tickets_task`
  * **Schedule:** Run on a 5-minute cron interval.
  * **FinOps Guard:** Evaluates `WHEN SYSTEM$STREAM_HAS_DATA('HELP_DESK_DB.INTERMEDIATE.int_ticket_stream')`.
  * **Routing Filter:** If rows show `ticket_category = 'Account Cancellation'` and `sentiment_score < -0.7`, insert them directly into `HELP_DESK_DB.INTERMEDIATE.high_priority_escalation_queue` with an initial status of `'PENDING'`.

### Block E: Analytical Consumption Marts (`marts/`)
* **`mart_daily_operational_metrics`:** Pre-aggregated hourly time-slice matrix containing ticket counts, average sentiment trends, and active crisis counts.
* **`mart_kb_semantic_index`:** Fully denormalized text strings feeding a native **Cortex Search Service** for conversational semantic RAG lookups.

### Block F: Native Multi-Role Application (Streamlit)
* **Framework:** Streamlit in Snowflake (SiS) using Snowpark dataframes cached with `@st.cache_data`.
* **Interface Requirement:** Expose tabs for Executive Analytics charts, a Conversational Chat search linked to the Cortex Search Service, and an operational Crisis Control Desk with interactive button write-backs updating `high_priority_escalation_queue` to `'RESOLVED'`.

### Block G: Database Management & Provisioning Standard
* **Deployment Protocol:** Pure, idempotent Snowflake SQL scripts. All scripts must utilize `CREATE OR REPLACE` or `CREATE ... IF NOT EXISTS` syntax.
* **Security & Roles:** Standard ACCOUNTADMIN or custom SECURITYADMIN execution, establishing clear ownership boundaries for the pipeline warehouses and schemas.