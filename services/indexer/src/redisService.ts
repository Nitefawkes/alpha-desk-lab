import Redis from 'ioredis';
import { TransactionEvent } from '@core/event-schemas/TransactionEvent';

const REDIS_URL = process.env.REDIS_URL || 'redis://localhost:6379';
const REDIS_STREAM_KEY = process.env.REDIS_STREAM_KEY || 'historical-tx'; // Ensure this is also configurable if it varies

const redisClient = new Redis(REDIS_URL);

redisClient.on('error', (err: Error) => console.error('Redis Service Client Error', err));
redisClient.on('connect', () => console.log('Redis Service Connected to Redis'));

export async function pushToRedisStream(events: TransactionEvent[]): Promise<void> {
    if (!redisClient || redisClient.status !== 'ready') {
        console.error('Redis Service: Redis not connected or not ready. Skipping push.');
        // In a real scenario, might throw or implement retry/dead-letter queue
        return;
    }
    try {
        const pipeline = redisClient.pipeline();
        for (const event of events) {
            const redisEventArgs = Object.entries(event)
                .filter(([_, value]) => value !== undefined && value !== null)
                .flat() as string[];
            pipeline.xadd(REDIS_STREAM_KEY, '*', ...redisEventArgs);
        }
        await pipeline.exec();
    } catch (error) {
        console.error('Redis Service: Error pushing events to Redis:', error);
        // Consider re-throwing or handling more robustly
    }
}

export async function disconnectRedis(): Promise<void> {
    if (redisClient.status === 'ready' || redisClient.status === 'connecting' || redisClient.status === 'reconnecting') {
        await redisClient.quit();
        console.log('Redis Service: Connection closed.');
    }
}

// Optional: Export the client if direct access is needed elsewhere, but generally prefer specific service functions.
// export { redisClient }; 