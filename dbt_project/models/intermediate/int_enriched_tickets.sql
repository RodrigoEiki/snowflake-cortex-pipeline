{{
    config(
        materialized='incremental',
        unique_key='ticket_id',
        incremental_strategy='merge'
    )
}}

with staged_tickets as (
    select * from {{ ref('stg_support_logs') }}
    {% if is_incremental() %}
    where ingested_at > (select max(ingested_at) from {{ this }})
    {% endif %}
),

enriched as (
    select
        ticket_id,
        customer_id,
        raw_ticket_text,
        ticket_created_at,
        support_channel,
        ingested_at,
        snowflake.cortex.sentiment(raw_ticket_text) as sentiment_score,
        snowflake.cortex.classify_text(
            raw_ticket_text,
            ['Billing Issue', 'Technical Bug', 'Account Cancellation', 'General Inquiry']
        ):label::varchar as ticket_category,
        snowflake.cortex.extract_answer(
            raw_ticket_text,
            'What is the main issue or request topic?'
        )[0]:answer::varchar as extracted_topic
    from staged_tickets
)

select * from enriched
