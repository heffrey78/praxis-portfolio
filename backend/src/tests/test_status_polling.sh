#!/bin/bash
# Script to test asynchronous pipeline status polling

# Base URL for API
API_BASE="http://localhost:8080/api/v1"

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== Testing Asynchronous Pipeline Status Polling ===${NC}"

# Start YouTube pipeline - using a known working video
echo -e "${BLUE}Starting YouTube transcription pipeline...${NC}"
RESPONSE=$(curl -s -X POST "${API_BASE}/pipelines/run" \
    -H "Content-Type: application/json" \
    -d '{
        "base_pipeline": "youtube_transcribe",
        "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "whisperModel": "tiny"
    }')

# Extract task ID from response
TASK_ID=$(echo $RESPONSE | grep -o '"task_id":"[^"]*' | cut -d'"' -f4)

if [ -z "$TASK_ID" ]; then
    echo -e "${RED}Failed to start pipeline${NC}"
    echo "Response: $RESPONSE"
    exit 1
fi

echo -e "${GREEN}Pipeline started with task ID: ${TASK_ID}${NC}"

# Poll status every 2 seconds and display changes
echo -e "${BLUE}Polling status every 2 seconds...${NC}"
LAST_STATUS=""
POLL_COUNT=0
MAX_POLLS=60 # Max polling attempts (120 seconds)

while [ $POLL_COUNT -lt $MAX_POLLS ]; do
    # Get pipeline status
    STATUS_RESPONSE=$(curl -s -X GET "${API_BASE}/pipelines/status/${TASK_ID}" \
        -H "accept: application/json")
    
    # Extract overall status
    CURRENT_STATUS=$(echo $STATUS_RESPONSE | grep -o '"status":"[^"]*' | head -1 | cut -d'"' -f4)
    
    # Print status if changed
    if [ "$CURRENT_STATUS" != "$LAST_STATUS" ]; then
        echo -e "${GREEN}Task status changed to: ${CURRENT_STATUS}${NC}"
        LAST_STATUS=$CURRENT_STATUS
    fi
    
    # Print current steps with statuses
    echo -e "${BLUE}Current step statuses (poll #$POLL_COUNT):${NC}"
    STEP_INFO=$(echo $STATUS_RESPONSE | grep -o '"steps":\[.*\]' | sed 's/"steps":\[//g' | sed 's/\]//g')
    
    # Cleaner extraction of step info
    echo $STEP_INFO | sed 's/},{/}\n{/g' | while read -r step; do
        STEP_NAME=$(echo $step | grep -o '"name":"[^"]*' | head -1 | cut -d'"' -f4)
        STEP_STATUS=$(echo $step | grep -o '"status":"[^"]*' | head -1 | cut -d'"' -f4)
        echo -e "  - ${BLUE}Step ${STEP_NAME}: ${STEP_STATUS}${NC}"
    done
    
    # Exit when status is completed or failed
    if [ "$CURRENT_STATUS" == "completed" ] || [ "$CURRENT_STATUS" == "failed" ]; then
        echo -e "${GREEN}Pipeline finished with status: ${CURRENT_STATUS}${NC}"
        break
    fi
    
    # Wait longer between polls to avoid too much output
    sleep 2
    ((POLL_COUNT++))
done

if [ $POLL_COUNT -ge $MAX_POLLS ]; then
    echo -e "${RED}Polling timed out after ${MAX_POLLS} seconds${NC}"
fi

echo -e "${GREEN}Test completed. Final status: ${CURRENT_STATUS}${NC}"

# If completed, verify the results are available by getting artifacts
if [ "$CURRENT_STATUS" == "completed" ]; then
    echo -e "${BLUE}Getting pipeline results...${NC}"
    RESULTS_RESPONSE=$(curl -s -X GET "${API_BASE}/pipelines/results/${TASK_ID}" \
        -H "accept: application/json")
    
    # Count artifacts
    ARTIFACT_COUNT=$(echo $RESULTS_RESPONSE | grep -o '"path":"[^"]*"' | wc -l)
    echo -e "${GREEN}Pipeline produced ${ARTIFACT_COUNT} artifacts${NC}"
else
    echo -e "${RED}Pipeline did not complete successfully. Skipping results check.${NC}"
fi

echo -e "${GREEN}Status polling test completed!${NC}" 