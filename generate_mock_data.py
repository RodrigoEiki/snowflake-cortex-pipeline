import json
import random
import uuid
from datetime import datetime, timedelta

# Configuration
NUM_RECORDS = 50
OUTPUT_FILE = "mock_support_tickets.json"

# Mock data pools
USER_IDS = [f"CUST-{random.randint(1000, 9999)}" for _ in range(20)]

INTERACTION_TEMPLATES = [
    # General Inquiries (Positive / Neutral sentiment)
    {
        "text": "Hi team, I am loving the platform so far! Just wanted to know if there is a dark mode available or planned for the next release? Thanks!",
        "type": "General Inquiry"
    },
    {
        "text": "Can someone help me find where to export my monthly usage statistics report? I checked the account settings tab but couldn't find the button.",
        "type": "General Inquiry"
    },
    # Technical Bugs (Neutral / Mildly negative sentiment)
    {
        "text": "The dashboard metrics are taking a long time to load this morning. It keeps spinning for about 30 seconds before showing the charts. Is there a server issue?",
        "type": "Technical Bug"
    },
    {
        "text": "I am trying to update my profile picture in the mobile app, but every time I click upload, the application crashes and closes automatically. I am using an iPhone 15.",
        "type": "Technical Bug"
    },
    # Billing Issues (Negative sentiment)
    {
        "text": "Hello, I noticed an extra charge on my bank statement this month from your company. My subscription is supposed to be $15 but I was billed $30. Please look into this.",
        "type": "Billing Issue"
    },
    {
        "text": "My payment failed twice today even though my credit card is completely valid and has sufficient funds. Can you verify if your stripe payment gateway is down?",
        "type": "Billing Issue"
    },
    # CRITICAL CHURN RISKS (Highly negative sentiment + Account Cancellation keywords)
    # These are designed to trigger your Snowflake Stream and Task into the escalation queue!
    {
        "text": "The mobile app crashed right when I tried to pay for my shopping cart!! I lost my order items and if you guys charged my mastercard I am canceling my subscription immediately!!!",
        "type": "Account Cancellation Trigger"
    },
    {
        "text": "Your customer support has ignored my emails for a week regarding the double billing error on my account. This is unacceptable. Fix my billing issue or I am canceling my account today.",
        "type": "Account Cancellation Trigger"
    },
    {
        "text": "Ever since the last production deployment, the API has been completely broken and it is ruining our production workflows. If this critical technical bug isn't patched by tomorrow morning, we are moving to a competitor and canceling our enterprise plan.",
        "type": "Account Cancellation Trigger"
    }
]

def generate_mock_stream(num_records):
    records = []
    base_time = datetime.utcnow()
    
    for i in range(num_records):
        # Pick a random template
        template = random.choice(INTERACTION_TEMPLATES)
        
        # Simulate structured metadata that Snowflake's Snowpipe would normally capture
        fake_filename = f"incoming/tickets/ticket_batch_{base_time.strftime('%Y%m%d')}_{random.randint(100,999)}.json"
        fake_row_number = i + 1
        # Spread timestamps slightly backward
        fake_ingest_time = (base_time - timedelta(minutes=random.randint(1, 120))).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        
        record = {
            "metadata_file_name": fake_filename,
            "metadata_row_number": fake_row_number,
            "ingested_at": fake_ingest_time,
            "raw_payload": {
                "user_id": random.choice(USER_IDS),
                "interaction_text": template["text"]
            }
        }
        records.append(record)
        
    return records

if __name__ == "__main__":
    print(f"Generating {NUM_RECORDS} mock support ticket payloads...")
    mock_data = generate_mock_stream(NUM_RECORDS)
    
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        # Write as a standard JSON array
        json.dump(mock_data, f, indent=2, ensure_ascii=False)
        
    print(f"🎉 Success! Generated data saved to: '{OUTPUT_FILE}'")
    print("This file contains the precise schema match for your 'HELP_DESK_DB.RAW.support_tickets_landing' table.")