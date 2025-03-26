import React, { useEffect, useRef } from 'react';

// Ensure data loading is triggered when isComplete changes to true
useEffect(() => {
  if (isComplete && !dataLoaded.current) {
    console.log('🔄 [Overview] isComplete changed to true, ensuring data load starts', { taskId });
    // Setting this to false will force the effect that initiates loading to run again
    dataLoaded.current = false;
    // Force a re-render to start loading
    setJsonData(null);
  }
}, [isComplete, taskId, setJsonData]);

// ... existing code ... 