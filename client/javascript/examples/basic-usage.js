/**
 * Basic usage examples for the Zapier Triggers API JavaScript client.
 *
 * This script demonstrates common use cases including:
 * - Sending events
 * - Retrieving inbox events
 * - Acknowledging events
 * - Error handling
 * - Batch processing
 *
 * Prerequisites:
 *     npm install zapier-triggers
 *
 * Usage:
 *     export ZAPIER_API_KEY="your-api-key-here"
 *     export ZAPIER_BASE_URL="https://api.zapier.com/v1/triggers"
 *     node basic-usage.js
 */

const {
  ZapierTriggersClient,
  AuthenticationError,
  ValidationError,
  RateLimitError,
  NotFoundError,
  ServerError,
  NetworkError,
} = require('zapier-triggers');

/**
 * Example 1: Send a single event to Zapier
 */
async function exampleSendEvent() {
  console.log('\n=== Example 1: Send Event ===');

  const client = new ZapierTriggersClient({
    apiKey: process.env.ZAPIER_API_KEY,
    baseUrl: process.env.ZAPIER_BASE_URL || 'https://api.zapier.com/v1/triggers',
  });

  try {
    // Send a user.created event
    const eventId = await client.sendEvent(
      'conn_example_123',
      'user.created',
      {
        userId: 'user_12345',
        email: 'newuser@example.com',
        name: 'John Doe',
        createdAt: new Date().toISOString(),
        plan: 'pro',
      },
      `user-created-${Date.now()}` // Idempotency key
    );

    console.log('✓ Event sent successfully!');
    console.log(`  Event ID: ${eventId}`);
    return eventId;
  } catch (error) {
    if (error instanceof AuthenticationError) {
      console.error('✗ Authentication failed:', error.message);
      console.error('  Please check your API key');
    } else if (error instanceof ValidationError) {
      console.error('✗ Validation error:', error.message);
      console.error('  Details:', error.responseData);
    } else if (error instanceof RateLimitError) {
      console.error('✗ Rate limit exceeded');
      console.error(`  Retry after ${error.retryAfter} seconds`);
    } else {
      console.error('✗ Error:', error.message);
    }
  }
}

/**
 * Example 2: Send event with HMAC signature verification
 */
async function exampleSendEventWithHMAC() {
  console.log('\n=== Example 2: Send Event with HMAC Signature ===');

  const hmacSecret = process.env.ZAPIER_HMAC_SECRET;
  if (!hmacSecret) {
    console.log('Skipping: ZAPIER_HMAC_SECRET not set');
    return;
  }

  const client = new ZapierTriggersClient({
    apiKey: process.env.ZAPIER_API_KEY,
    baseUrl: process.env.ZAPIER_BASE_URL || 'https://api.zapier.com/v1/triggers',
    hmacSecret: hmacSecret, // Enable HMAC signatures
  });

  try {
    const eventId = await client.sendEvent(
      'conn_example_123',
      'order.created',
      {
        orderId: 'ORD-98765',
        customerEmail: 'customer@example.com',
        total: 199.99,
        itemsCount: 3,
      }
    );

    console.log('✓ Event sent with HMAC signature!');
    console.log(`  Event ID: ${eventId}`);
  } catch (error) {
    console.error('✗ Error:', error.message);
  }
}

/**
 * Example 3: Retrieve inbox events with pagination
 */
async function exampleGetInboxEvents() {
  console.log('\n=== Example 3: Get Inbox Events ===');

  const client = new ZapierTriggersClient({
    apiKey: process.env.ZAPIER_API_KEY,
    baseUrl: process.env.ZAPIER_BASE_URL || 'https://api.zapier.com/v1/triggers',
  });

  try {
    console.log('Fetching pending events...');

    const events = await client.getInbox('conn_example_123', {
      status: 'pending',
      limit: 10,
    });

    if (events.length === 0) {
      console.log('  No pending events found');
      return;
    }

    const displayCount = Math.min(events.length, 5);
    for (let i = 0; i < displayCount; i++) {
      const event = events[i];
      console.log(`\n  Event #${i + 1}:`);
      console.log(`    ID: ${event.eventId}`);
      console.log(`    Status: ${event.status}`);
      console.log(`    Created: ${event.createdAt}`);
      console.log(`    Data: ${JSON.stringify(event.eventData)}`);
    }

    if (events.length > 5) {
      console.log('\n  (Showing first 5 events only...)');
    }

    console.log(`\n✓ Retrieved ${events.length} events`);
  } catch (error) {
    console.error('✗ Error:', error.message);
  }
}

/**
 * Example 4: Acknowledge events after processing
 */
async function exampleAcknowledgeEvents() {
  console.log('\n=== Example 4: Acknowledge Events ===');

  const client = new ZapierTriggersClient({
    apiKey: process.env.ZAPIER_API_KEY,
    baseUrl: process.env.ZAPIER_BASE_URL || 'https://api.zapier.com/v1/triggers',
  });

  try {
    // Get pending events
    console.log('Fetching events to acknowledge...');
    const events = await client.getInbox('conn_example_123', {
      status: 'pending',
      limit: 5,
    });

    if (events.length === 0) {
      console.log('  No events to acknowledge');
      return;
    }

    const eventIds = events.map(event => {
      console.log(`  - ${event.eventId}`);
      return event.eventId;
    });

    // Acknowledge events
    console.log(`\nAcknowledging ${eventIds.length} events...`);
    const result = await client.acknowledgeEvents(eventIds);

    console.log('✓ Acknowledgment complete!');
    console.log(`  Acknowledged: ${result.acknowledged}`);
    console.log(`  Failed: ${result.failed.length}`);

    if (result.failed.length > 0) {
      console.log(`  Failed IDs: ${result.failed}`);
    }
  } catch (error) {
    console.error('✗ Error:', error.message);
  }
}

/**
 * Example 5: Get detailed information about an event
 */
async function exampleGetEventDetails() {
  console.log('\n=== Example 5: Get Event Details ===');

  const client = new ZapierTriggersClient({
    apiKey: process.env.ZAPIER_API_KEY,
    baseUrl: process.env.ZAPIER_BASE_URL || 'https://api.zapier.com/v1/triggers',
  });

  try {
    // First, get an event ID from the inbox
    console.log('Finding an event...');
    const events = await client.getInbox('conn_example_123', { limit: 1 });

    if (events.length === 0) {
      console.log('  No events found in inbox');
      return;
    }

    const eventId = events[0].eventId;

    // Get detailed information
    console.log(`Fetching details for event: ${eventId}`);
    const event = await client.getEventDetails(eventId);

    console.log('\n✓ Event Details:');
    console.log(`  Event ID: ${event.eventId}`);
    console.log(`  Connection ID: ${event.connectionId}`);
    console.log(`  Status: ${event.status}`);
    console.log(`  Created: ${event.createdAt}`);
    console.log(`  Updated: ${event.updatedAt}`);
    console.log(`  Data: ${JSON.stringify(event.eventData)}`);

    if (event.idempotencyKey) {
      console.log(`  Idempotency Key: ${event.idempotencyKey}`);
    }
  } catch (error) {
    if (error instanceof NotFoundError) {
      console.error('✗ Event not found');
    } else {
      console.error('✗ Error:', error.message);
    }
  }
}

/**
 * Example 6: Process and acknowledge events in batches
 */
async function exampleBatchProcessing() {
  console.log('\n=== Example 6: Batch Processing ===');

  const client = new ZapierTriggersClient({
    apiKey: process.env.ZAPIER_API_KEY,
    baseUrl: process.env.ZAPIER_BASE_URL || 'https://api.zapier.com/v1/triggers',
  });

  const batchSize = 10;
  let batch = [];
  let totalProcessed = 0;

  try {
    console.log(`Processing events in batches of ${batchSize}...`);

    const events = await client.getInbox('conn_example_123', {
      status: 'pending',
      limit: batchSize,
    });

    for (const event of events) {
      // Simulate processing the event
      console.log(`  Processing event: ${event.eventId}`);
      await processEvent(event);

      // Add to batch
      batch.push(event.eventId);
      totalProcessed++;

      // Acknowledge when batch is full
      if (batch.length >= batchSize) {
        console.log(`  Acknowledging batch of ${batch.length} events...`);
        const result = await client.acknowledgeEvents(batch);
        console.log(`    Acknowledged: ${result.acknowledged}`);
        batch = [];
      }
    }

    // Acknowledge remaining events
    if (batch.length > 0) {
      console.log(`  Acknowledging final batch of ${batch.length} events...`);
      const result = await client.acknowledgeEvents(batch);
      console.log(`    Acknowledged: ${result.acknowledged}`);
    }

    console.log(`\n✓ Batch processing complete!`);
    console.log(`  Total processed: ${totalProcessed} events`);
  } catch (error) {
    console.error('✗ Error:', error.message);
  }
}

/**
 * Simulate processing an event
 */
async function processEvent(event) {
  // Simulate some processing time
  await new Promise(resolve => setTimeout(resolve, 100));
}

/**
 * Example 7: Comprehensive error handling
 */
async function exampleErrorHandling() {
  console.log('\n=== Example 7: Error Handling ===');

  const client = new ZapierTriggersClient({
    apiKey: process.env.ZAPIER_API_KEY,
    baseUrl: process.env.ZAPIER_BASE_URL || 'https://api.zapier.com/v1/triggers',
  });

  const maxRetries = 3;
  let retryCount = 0;

  while (retryCount < maxRetries) {
    try {
      const eventId = await client.sendEvent(
        'conn_example_123',
        'retry.test',
        { attempt: retryCount + 1 }
      );

      console.log(`✓ Event sent successfully: ${eventId}`);
      break;
    } catch (error) {
      if (error instanceof AuthenticationError) {
        console.error('✗ Authentication failed:', error.message);
        console.error('  Cannot retry - check your API key');
        break;
      } else if (error instanceof ValidationError) {
        console.error('✗ Validation error:', error.message);
        console.error('  Cannot retry - fix the request data');
        break;
      } else if (error instanceof RateLimitError) {
        retryCount++;
        const waitTime = error.retryAfter || Math.pow(2, retryCount);
        console.error(`✗ Rate limit exceeded (attempt ${retryCount}/${maxRetries})`);
        console.error(`  Waiting ${waitTime} seconds before retry...`);
        await new Promise(resolve => setTimeout(resolve, waitTime * 1000));
      } else if (error instanceof ServerError) {
        retryCount++;
        const waitTime = Math.pow(2, retryCount);
        console.error(`✗ Server error (attempt ${retryCount}/${maxRetries})`);
        console.error(`  Waiting ${waitTime} seconds before retry...`);
        await new Promise(resolve => setTimeout(resolve, waitTime * 1000));
      } else if (error instanceof NetworkError) {
        retryCount++;
        const waitTime = Math.pow(2, retryCount);
        console.error(`✗ Network error (attempt ${retryCount}/${maxRetries})`);
        console.error(`  Waiting ${waitTime} seconds before retry...`);
        await new Promise(resolve => setTimeout(resolve, waitTime * 1000));
      } else {
        console.error('✗ Unexpected error:', error.message);
        break;
      }
    }
  }

  if (retryCount >= maxRetries) {
    console.error(`✗ Failed after ${maxRetries} retries`);
  }
}

/**
 * Main function to run all examples
 */
async function main() {
  console.log('='.repeat(60));
  console.log('Zapier Triggers API - JavaScript Client Examples');
  console.log('='.repeat(60));

  // Check for required environment variables
  if (!process.env.ZAPIER_API_KEY) {
    console.error('\nError: ZAPIER_API_KEY environment variable not set');
    console.error("Set it with: export ZAPIER_API_KEY='your-api-key-here'");
    process.exit(1);
  }

  // Run examples
  await exampleSendEvent();
  await exampleSendEventWithHMAC();
  await exampleGetInboxEvents();
  await exampleAcknowledgeEvents();
  await exampleGetEventDetails();
  await exampleBatchProcessing();
  await exampleErrorHandling();

  console.log('\n' + '='.repeat(60));
  console.log('All examples completed!');
  console.log('='.repeat(60));
}

// Run the examples
main().catch(error => {
  console.error('Fatal error:', error);
  process.exit(1);
});
