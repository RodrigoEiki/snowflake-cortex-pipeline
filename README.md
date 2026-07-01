# Snowflake Native Helpdesk Platform

End-to-end operational helpdesk pipeline built natively on Snowflake — from raw JSON ingestion through Cortex AI enrichment to a live Streamlit operations dashboard.

![Help Desk Operations Center](docs/streamlit_demo.gif)

## What This Does

- Ingests customer support tickets via Snowpipe
- Enriches each ticket with AI-powered sentiment, classification, and topic extraction using Cortex AI
- Automatically escalates crisis tickets through CDC streams and scheduled tasks
- Provides semantic search over the ticket knowledge base via Cortex Search Service
- Serves a 4-tab Streamlit app for operations teams: analytics, search, crisis triage, and AI Q&A

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Ingestion | Snowpipe (internal stage, JSON) |
| Transformation | dbt (staging → intermediate → marts) |
| AI Enrichment | Cortex SENTIMENT, CLASSIFY_TEXT, EXTRACT_ANSWER |
| Search | Cortex Search Service (arctic-embed-m-v1.5) |
| LLM | Cortex COMPLETE (mistral-large2) |
| Automation | Streams + Tasks (5-min CDC triage) |
| Application | Streamlit in Snowflake (warehouse runtime) |
| Visualization | Altair |

## Architecture

![Architecture](docs/architecture.png)

## Project Structure

```
setup_scripts/
  01_database_setup.sql         # Database, schemas, warehouse, roles
  02_ingestion_setup.sql        # Stage, file format, Snowpipe
  03_automation_setup.sql       # CDC stream, triage task, escalation queue
  04_cortex_search_and_streamlit.sql  # Search service + app deployment

dbt_project/
  models/
    staging/stg_support_logs.sql        # Flatten VARIANT → typed columns
    intermediate/int_enriched_tickets.sql  # Cortex AI enrichment (incremental)
    marts/mart_daily_operational_metrics.sql  # Hourly aggregations
    marts/mart_kb_semantic_index.sql    # Denormalized text for search
  models/*/schema.yml                   # Tests & documentation per layer

streamlit/
  app.py              # 4-tab operations application
  environment.yml     # Python dependencies

mock_data/            # 26 JSON batches (~500 tickets)
generate_mock_data.py # Data generator script
```

## Getting Started

### Prerequisites

- Snowflake account with Cortex AI enabled
- ACCOUNTADMIN role (or equivalent privileges)
- dbt Core installed locally

### Setup

```bash
# 1. Run infrastructure scripts in order (via Snowsight or SnowSQL)
#    01_database_setup.sql → 02 → 03 → 04

# 2. Generate and load mock data
python generate_mock_data.py
# Upload mock_data/*.json to @HELP_DESK_DB.RAW.incoming_ticket_stage

# 3. Run dbt models
cd dbt_project
dbt deps
dbt run
dbt test

# 4. Access the app
# Snowsight → Projects → Streamlit → HELP_DESK_APP
```

## Application

| Tab | What it does |
|-----|-------------|
| **Executive Analytics** | Hourly ticket volume, sentiment trends, crisis ticket counts — interactive Altair charts |
| **Conversational Chat** | Semantic search over all tickets using Cortex Search (vector similarity, not keyword) |
| **Crisis Control Desk** | Live escalation queue with SLA countdown timers, resolve buttons, and AI-drafted responses |
| **AI Assist** | Ask natural language questions — combines SQL aggregation + Cortex Search + LLM synthesis |

## Key Design Decisions

- **Cortex Complete via SQL, not Python SDK** — The Python `Complete()` function hits a REST endpoint that may be restricted in warehouse-runtime Streamlit. Calling `SNOWFLAKE.CORTEX.COMPLETE()` via `session.sql()` works universally.
- **Incremental dbt model with merge** — Avoids reprocessing all tickets through expensive Cortex AI functions on every run.
- **Warehouse runtime over container runtime** — Simpler deployment, no SPCS dependency, packages from Snowflake's Anaconda channel (no external network needed).
- **CDC stream with SYSTEM$STREAM_HAS_DATA guard** — Task only fires when new data exists, avoiding unnecessary warehouse credit consumption.

## dbt Tests

Tests are defined in `schema.yml` at each layer:

- **Staging**: `not_null`, `unique` on ticket_id, `accepted_values` on support_channel
- **Intermediate**: Range validation on sentiment_score (-1 to 1), `accepted_values` on ticket_category
- **Marts**: `unique` on metric_hour grain, `not_null` on all measure columns, range checks on counts

Run with:
```bash
cd dbt_project && dbt test
```
