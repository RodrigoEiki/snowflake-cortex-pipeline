with source as (
    select * from {{ source('raw', 'support_tickets_landing') }}
),

flattened as (
    select
        metadata_file_name,
        metadata_row_number,
        ingested_at,
        raw_payload:ticket_id::varchar as ticket_id,
        raw_payload:user_id::varchar as customer_id,
        raw_payload:interaction_text::varchar as raw_ticket_text,
        raw_payload:created_at::timestamp_ntz as ticket_created_at,
        raw_payload:channel::varchar as support_channel
    from source
)

select * from flattened
