-- =============================================================================
-- 04: Cortex Search Service & Streamlit App Deployment
-- =============================================================================

-- Create Cortex Search Service on the knowledge base mart
CREATE CORTEX SEARCH SERVICE HELP_DESK_DB.MARTS.helpdesk_search_service
  ON searchable_text
  ATTRIBUTES ticket_category, support_channel
  WAREHOUSE = HELP_DESK_WH
  TARGET_LAG = '1 hour'
AS (
  SELECT
    ticket_id,
    customer_id,
    raw_ticket_text,
    ticket_category,
    sentiment_score,
    support_channel,
    ticket_created_at,
    searchable_text
  FROM HELP_DESK_DB.MARTS.mart_kb_semantic_index
);

-- Add agent assignment column for Crisis Control Desk
ALTER TABLE HELP_DESK_DB.INTERMEDIATE.high_priority_escalation_queue
  ADD COLUMN assigned_agent VARCHAR DEFAULT NULL;

-- Create stage for Streamlit app files
CREATE STAGE IF NOT EXISTS HELP_DESK_DB.MARTS.streamlit_stage
  DIRECTORY = (ENABLE = TRUE);

-- Upload app files (run from local machine)
-- PUT 'file:///path/to/streamlit/app.py' @HELP_DESK_DB.MARTS.streamlit_stage AUTO_COMPRESS = FALSE OVERWRITE = TRUE;
-- PUT 'file:///path/to/streamlit/environment.yml' @HELP_DESK_DB.MARTS.streamlit_stage AUTO_COMPRESS = FALSE OVERWRITE = TRUE;

-- Create the Streamlit application (warehouse runtime)
CREATE OR REPLACE STREAMLIT HELP_DESK_DB.MARTS.help_desk_app
  FROM '@HELP_DESK_DB.MARTS.streamlit_stage'
  MAIN_FILE = 'app.py'
  QUERY_WAREHOUSE = HELP_DESK_WH;

-- Publish the live version
ALTER STREAMLIT HELP_DESK_DB.MARTS.help_desk_app ADD LIVE VERSION FROM LAST;
