-- =============================================================================
-- 03: CDC Streams, Tasks, and Escalation Queue Table
-- =============================================================================

USE DATABASE HELP_DESK_DB;
USE SCHEMA INTERMEDIATE;

-- Create the high priority escalation queue table
CREATE TABLE IF NOT EXISTS high_priority_escalation_queue (
    ticket_id VARCHAR,
    customer_id VARCHAR,
    raw_ticket_text VARCHAR,
    ticket_category VARCHAR,
    sentiment_score FLOAT,
    escalated_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
    status VARCHAR DEFAULT 'PENDING',
    resolved_at TIMESTAMP_NTZ
);

-- Create CDC stream on the intermediate enriched tickets table
CREATE STREAM IF NOT EXISTS int_ticket_stream
    ON TABLE HELP_DESK_DB.INTERMEDIATE.int_enriched_tickets
    APPEND_ONLY = TRUE;

-- Create the triage task that routes crisis tickets to escalation queue
CREATE TASK IF NOT EXISTS triage_crisis_tickets_task
    WAREHOUSE = HELP_DESK_WH
    SCHEDULE = '5 MINUTE'
    WHEN SYSTEM$STREAM_HAS_DATA('HELP_DESK_DB.INTERMEDIATE.int_ticket_stream')
AS
    INSERT INTO high_priority_escalation_queue (
        ticket_id, customer_id, raw_ticket_text, ticket_category, sentiment_score, escalated_at, status
    )
    SELECT
        ticket_id,
        customer_id,
        raw_ticket_text,
        ticket_category,
        sentiment_score,
        CURRENT_TIMESTAMP(),
        'PENDING'
    FROM int_ticket_stream
    WHERE ticket_category = 'Account Cancellation'
      AND sentiment_score < -0.7;

-- Resume the task (tasks are created in suspended state)
ALTER TASK triage_crisis_tickets_task RESUME;
