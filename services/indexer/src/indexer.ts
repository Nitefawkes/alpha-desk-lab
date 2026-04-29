import fs from 'fs/promises';
import path from 'path';
import type { TransactionEvent } from '@core/event-schemas/TransactionEvent';
import { BlockFileSchema, RawBlock, RawTransaction } from './schemas';
import { pushToRedisStream, disconnectRedis } from './redisService';

// --- Configuration ---
const BLOCKS_DIR = process.env.BLOCKS_DIR || '../../data/blocks';
const BATCH_SIZE = 100;
const CHAINS: ('eth' | 'arb' | 'bsc')[] = ['eth', 'arb', 'bsc'];

// --- Helper Functions ---

export function normalizeTransaction(
    tx: RawTransaction,
    blockNumberFromBlock: number,
    blockTimestamp: number,
    chain: 'eth' | 'arb' | 'bsc'
): TransactionEvent {
    return {
        chain: chain,
        blockNumber: tx.blockNumber ?? blockNumberFromBlock,
        hash: tx.hash,
        from: tx.from,
        to: tx.to,
        value: tx.value,
        gasPrice: tx.gasPrice ?? null,
        maxFeePerGas: tx.maxFeePerGas === null ? undefined : tx.maxFeePerGas,
        maxPriorityFeePerGas: tx.maxPriorityFeePerGas === null ? undefined : tx.maxPriorityFeePerGas,
        timestamp: blockTimestamp,
    };
}

// --- Main Indexing Logic ---
export async function processBlockFile(filePath: string, chain: 'eth' | 'arb' | 'bsc') {
    console.log(`Processing ${filePath}...`);
    try {
        const fileContent = await fs.readFile(filePath, 'utf-8');
        const parsedJson = JSON.parse(fileContent);

        const validationResult = BlockFileSchema.safeParse(parsedJson);

        if (!validationResult.success) {
            console.error(`Invalid block file structure in ${filePath}:`, validationResult.error.issues);
            return;
        }

        const blocks: RawBlock[] = validationResult.data;
        let eventsBatch: TransactionEvent[] = [];
        let totalTxCount = 0;
        let batchesPushed = 0;

        for (const block of blocks) {
            if (!block || !block.transactions) continue;

            for (const tx of block.transactions) {
                const event = normalizeTransaction(tx, block.number, block.timestamp, chain);
                eventsBatch.push(event);
                totalTxCount += 1;

                if (eventsBatch.length >= BATCH_SIZE) {
                    await pushToRedisStream(eventsBatch);
                    batchesPushed += 1;
                    eventsBatch = [];
                }
            }
        }

        if (eventsBatch.length > 0) {
            await pushToRedisStream(eventsBatch);
            batchesPushed += 1;
        }
        // #region agent log
        fetch('http://127.0.0.1:7242/ingest/6c65a4d9-da9b-409a-9aa1-3cbcdea28dd0',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({sessionId:'debug-session',runId:'run1',hypothesisId:'D',location:'indexer.ts:69',message:'indexer_file_processed',data:{filePath,chain,totalTxCount,batchesPushed},timestamp:Date.now()})}).catch(()=>{});
        // #endregion
        console.log(`Finished processing ${filePath}.`);

    } catch (error) {
        console.error(`Error processing file ${filePath}:`, error);
    }
}

async function startIndexing() {
    console.log(`Starting indexer. Reading blocks from: ${BLOCKS_DIR}`);
    // #region agent log
    fetch('http://127.0.0.1:7242/ingest/6c65a4d9-da9b-409a-9aa1-3cbcdea28dd0',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({sessionId:'debug-session',runId:'run1',hypothesisId:'D',location:'indexer.ts:80',message:'indexer_start',data:{blocksDir:BLOCKS_DIR,chains:CHAINS},timestamp:Date.now()})}).catch(()=>{});
    // #endregion

    for (const chain of CHAINS) {
        const chainDir = path.join(BLOCKS_DIR, chain);
        try {
            const dateFiles = (await fs.readdir(chainDir))
                .filter(file => file.endsWith('.json'))
                .sort();

            console.log(`Found ${dateFiles.length} daily block files for ${chain.toUpperCase()}.`);

            for (const dateFile of dateFiles) {
                const filePath = path.join(chainDir, dateFile);
                await processBlockFile(filePath, chain);
            }
            console.log(`Completed indexing for chain: ${chain.toUpperCase()}`);
        } catch (error: any) {
            if (error.code === 'ENOENT') {
                console.warn(`Directory not found: ${chainDir}. Skipping chain ${chain.toUpperCase()}.`);
            } else {
                console.error(`Error processing chain ${chain.toUpperCase()}:`, error);
            }
        }
    }

    console.log('Indexer finished processing all chains.');
    await disconnectRedis();
}

startIndexing().catch(async err => {
    console.error("Unhandled error during indexing:", err);
    try {
        await disconnectRedis();
    } catch (qErr: any) {
        console.error("Error quitting redis during error handling:", qErr);
    }
    process.exit(1);
}); 