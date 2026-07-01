with enriched_tickets as (
    select * from {{ ref('int_enriched_tickets') }}
),

hourly_metrics as (
    select
        date_trunc('hour', ticket_created_at) as metric_hour,
        date_trunc('day', ticket_created_at) as metric_date,
        count(*) as ticket_count,
        avg(sentiment_score) as avg_sentiment,
        count(case when ticket_category = 'Account Cancellation' and sentiment_score < -0.7 then 1 end) as crisis_ticket_count,
        count(case when ticket_category = 'Billing Issue' then 1 end) as billing_issue_count,
        count(case when ticket_category = 'Technical Bug' then 1 end) as technical_bug_count,
        count(case when ticket_category = 'General Inquiry' then 1 end) as general_inquiry_count
    from enriched_tickets
    group by 1, 2
)

select * from hourly_metrics
