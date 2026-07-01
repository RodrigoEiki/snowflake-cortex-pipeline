# dbt Pipeline Ledger

## Pipeline Lineage

### Source Layer (RAW)
| Object | Type | Owner |
|--------|------|-------|
| HELP_DESK_DB.RAW.support_tickets_landing | Table | Snowpipe |

Ingestion Method: Snowpipe auto-ingest from @incoming_ticket_stage
Format: JSON (VARIANT column raw_payload)

---

### Staging Layer (STAGING)
| Model | Source | Materialization |
|-------|--------|-----------------|
| stg_support_logs | RAW.support_tickets_landing | View |

Transformations:
- Flatten VARIANT raw_payload into typed columns
- Alias user_id to customer_id
- Alias interaction_text to raw_ticket_text
- Cast timestamps and varchar types

---

### Intermediate Layer (INTERMEDIATE)
| Model | Source | Materialization | Strategy |
|-------|--------|-----------------|----------|
| int_enriched_tickets | stg_support_logs | Incremental | Merge on ticket_id |

Cortex AI Enrichments:
1. sentiment_score from SNOWFLAKE.CORTEX.SENTIMENT(raw_ticket_text)
2. ticket_category from SNOWFLAKE.CORTEX.CLASSIFY_TEXT(raw_ticket_text, [...])
3. extracted_topic from SNOWFLAKE.CORTEX.EXTRACT_ANSWER(raw_ticket_text, 'What is the main issue or request topic?')

Downstream Automation:
- int_ticket_stream (CDC APPEND_ONLY) -> triage_crisis_tickets_task -> high_priority_escalation_queue

---

### Marts Layer (MARTS)
| Model | Source | Materialization | Consumer |
|-------|--------|-----------------|----------|
| mart_daily_operational_metrics | int_enriched_tickets | Table | Streamlit Tab 1 (Executive Analytics) |
| mart_kb_semantic_index | int_enriched_tickets | Table | Cortex Search Service / Streamlit Tab 2 |

mart_daily_operational_metrics:
- Hourly time-slice aggregation
- Ticket counts, avg sentiment, crisis counts by category

mart_kb_semantic_index:
- Fully denormalized text records
- searchable_text concatenation for Cortex Search Service indexing

---

### Cortex Search Service
| Object | Source Table | Search Column | Refresh |
|--------|-------------|---------------|---------|
| HELP_DESK_DB.MARTS.HELPDESK_SEARCH_SERVICE | mart_kb_semantic_index | searchable_text | 1 hour |

Attributes: ticket_category, support_channel
Embedding Model: snowflake-arctic-embed-m-v1.5
Consumers: Streamlit Tab 2 (Conversational Chat), Tab 4 (AI Assist)
