-- =============================================================================
-- 02: Stages, File Formats, and Snowpipe Setup
-- =============================================================================

USE DATABASE HELP_DESK_DB;
USE SCHEMA RAW;

-- Create JSON file format for incoming ticket payloads
CREATE FILE FORMAT IF NOT EXISTS json_ticket_format
    TYPE = 'JSON'
    STRIP_OUTER_ARRAY = TRUE
    IGNORE_UTF8_ERRORS = TRUE;

-- Create internal stage for incoming ticket files
CREATE STAGE IF NOT EXISTS incoming_ticket_stage
    FILE_FORMAT = json_ticket_format;

-- Create the landing table
CREATE TABLE IF NOT EXISTS support_tickets_landing (
    metadata_file_name VARCHAR,
    metadata_row_number NUMBER,
    ingested_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
    raw_payload VARIANT
);

-- Create Snowpipe for automatic ingestion
CREATE PIPE IF NOT EXISTS support_tickets_pipe
    AUTO_INGEST = TRUE
AS
    COPY INTO support_tickets_landing
    FROM (
        SELECT
            METADATA$FILENAME AS metadata_file_name,
            METADATA$FILE_ROW_NUMBER AS metadata_row_number,
            CURRENT_TIMESTAMP()::TIMESTAMP_NTZ AS ingested_at,
            $1 AS raw_payload
        FROM @incoming_ticket_stage
    )
    FILE_FORMAT = (FORMAT_NAME = 'json_ticket_format');
