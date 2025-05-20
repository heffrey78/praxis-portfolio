import hashlib
import hmac
import time
from typing import Dict, Union

from fastapi import Request, HTTPException, status

from src.config import settings

async def verify_slack_request(request: Request) -> bool:
    """Verify that the request came from Slack."""
    if not settings.SLACK_SIGNING_SECRET:
        # In development, if no secret is set, bypass verification for ease of testing.
        # Log a warning if this happens in a non-development environment.
        if settings.ENVIRONMENT != "development":
            print("WARNING: SLACK_SIGNING_SECRET is not set. Skipping verification. THIS IS INSECURE FOR PRODUCTION.")
        else:
            print("Development mode: SLACK_SIGNING_SECRET not set, skipping verification.")
        return True # Or False, depending on how strict you want to be in dev

    timestamp = request.headers.get("X-Slack-Request-Timestamp")
    slack_signature = request.headers.get("X-Slack-Signature")

    if not timestamp or not slack_signature:
        print("ERROR: Missing Slack signature headers")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing Slack signature headers",
        )

    # Check if the timestamp is too old (e.g., older than 5 minutes)
    if abs(time.time() - int(timestamp)) > 60 * 5:
        print("ERROR: Slack timestamp too old")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Slack timestamp too old"
        )

    body = await request.body()
    base_string = f"v0:{timestamp}:{body.decode('utf-8')}".encode('utf-8')
    
    secret = settings.SLACK_SIGNING_SECRET.encode('utf-8')
    
    computed_signature = 'v0=' + hmac.new(secret, base_string, hashlib.sha256).hexdigest()

    if not hmac.compare_digest(computed_signature, slack_signature):
        print(f"ERROR: Invalid Slack signature. Computed: {computed_signature}, Received: {slack_signature}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Invalid Slack signature"
        )
    
    return True 