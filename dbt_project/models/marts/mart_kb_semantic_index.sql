with enriched_tickets as (
    select * from {{ ref('int_enriched_tickets') }}
),

semantic_records as (
    select
        ticket_id,
        customer_id,
        raw_ticket_text,
        ticket_category,
        sentiment_score,
        extracted_topic,
        support_channel,
        ticket_created_at,
        raw_ticket_text || ' | Category: ' || ticket_category || ' | Sentiment: ' || sentiment_score::varchar as searchable_text
    from enriched_tickets
)

select * from semantic_records
