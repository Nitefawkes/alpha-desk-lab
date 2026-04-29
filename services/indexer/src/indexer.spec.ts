import { normalizeTransaction, processBlockFile } from './indexer';
import { RawTransaction, RawBlock, BlockFileSchema } from './schemas';
import { TransactionEvent } from '@core/event-schemas/TransactionEvent';
import * as fs from 'fs/promises';
import * as redisService from './redisService';

// Mock fs/promises
jest.mock('fs/promises');
const mockedFs = fs as jest.Mocked<typeof fs>;

// Mock redisService
// We want to mock specific functions, so we get the original module and then mock functions on it.
const actualRedisService = jest.requireActual('./redisService');
jest.mock('./redisService', () => ({
    __esModule: true,
    ...actualRedisService, // Preserve other exports if any, though we mainly care about pushToRedisStream
    pushToRedisStream: jest.fn(),
    disconnectRedis: jest.fn(), // Also mock disconnect if it's called in error paths we test
}));
const mockedRedisService = redisService as jest.Mocked<typeof redisService>;

// Spy on normalizeTransaction which is in the same module
// For this, we need to import the module itself to spy on its exports.
import * as indexerFunctions from './indexer';
const normalizeTransactionSpy = jest.spyOn(indexerFunctions, 'normalizeTransaction');

describe('Indexer normalizeTransaction', () => {
    const blockTimestamp = 1678886400; // Example timestamp
    const blockNumberFromBlock = 1000;
    const chain = 'eth';

    it('should correctly normalize a basic transaction', () => {
        const rawTx: RawTransaction = {
            hash: '0x123',
            from: '0xfrom',
            to: '0xto',
            value: '1000000000000000000', // 1 ETH in wei
            blockNumber: 1001, // tx.blockNumber is present
            gasPrice: '20000000000', // 20 Gwei
        };

        const expectedEvent: TransactionEvent = {
            chain,
            blockNumber: 1001,
            hash: '0x123',
            from: '0xfrom',
            to: '0xto',
            value: '1000000000000000000',
            gasPrice: '20000000000',
            maxFeePerGas: undefined,
            maxPriorityFeePerGas: undefined,
            timestamp: blockTimestamp,
        };

        const result = normalizeTransaction(rawTx, blockNumberFromBlock, blockTimestamp, chain);
        expect(result).toEqual(expectedEvent);
    });

    it('should use block.number if tx.blockNumber is not present', () => {
        const rawTx: RawTransaction = {
            hash: '0x456',
            from: '0xfrom2',
            to: '0xto2',
            value: '500000000000000000',
            // blockNumber is missing
            gasPrice: '25000000000',
        };

        const result = normalizeTransaction(rawTx, blockNumberFromBlock, blockTimestamp, chain);
        expect(result.blockNumber).toBe(blockNumberFromBlock);
    });

    it('should handle contract creation (to is null)', () => {
        const rawTx: RawTransaction = {
            hash: '0x789',
            from: '0xfrom3',
            to: null,
            value: '0',
            gasPrice: '30000000000',
        };

        const result = normalizeTransaction(rawTx, blockNumberFromBlock, blockTimestamp, chain);
        expect(result.to).toBeNull();
    });

    it('should correctly map EIP-1559 gas fields', () => {
        const rawTx: RawTransaction = {
            hash: '0xabc',
            from: '0xfrom4',
            to: '0xto4',
            value: '10000',
            maxFeePerGas: '100000000000', // 100 Gwei
            maxPriorityFeePerGas: '2000000000', // 2 Gwei
            // gasPrice would typically be null or missing for EIP-1559
        };

        const expectedEvent: Partial<TransactionEvent> = {
            maxFeePerGas: '100000000000',
            maxPriorityFeePerGas: '2000000000',
            gasPrice: null, // Explicitly null if rawTx.gasPrice is missing/null
        };

        const result = normalizeTransaction(rawTx, blockNumberFromBlock, blockTimestamp, chain);
        expect(result).toMatchObject(expectedEvent);
        expect(result.gasPrice).toBeNull(); // Ensure gasPrice is null if not present in rawTx
    });

    it('should handle null for optional gas fields (maxFeePerGas, maxPriorityFeePerGas)', () => {
        const rawTx: RawTransaction = {
            hash: '0xdef',
            from: '0xfrom5',
            to: '0xto5',
            value: '20000',
            gasPrice: '20000000000',
            maxFeePerGas: null, // Explicitly null
            maxPriorityFeePerGas: null, // Explicitly null
        };

        const result = normalizeTransaction(rawTx, blockNumberFromBlock, blockTimestamp, chain);
        expect(result.maxFeePerGas).toBeUndefined();
        expect(result.maxPriorityFeePerGas).toBeUndefined();
    });

     it('should prefer tx.blockNumber even if it is 0', () => {
        const rawTx: RawTransaction = {
            hash: '0x123zero',
            from: '0xfrom',
            to: '0xto',
            value: '100',
            blockNumber: 0, // tx.blockNumber is 0
            gasPrice: '200',
        };
        const result = normalizeTransaction(rawTx, blockNumberFromBlock, blockTimestamp, chain);
        expect(result.blockNumber).toBe(0);
    });

    it('should use block.number if tx.blockNumber is null', () => {
        const rawTx: RawTransaction = {
            hash: '0x456null',
            from: '0xfrom2',
            to: '0xto2',
            value: '500',
            blockNumber: null, // blockNumber is null
            gasPrice: '250',
        };

        const result = normalizeTransaction(rawTx, blockNumberFromBlock, blockTimestamp, chain);
        expect(result.blockNumber).toBe(blockNumberFromBlock);
    });

    it('should correctly handle gasPrice being null', () => {
        const rawTx: RawTransaction = {
            hash: '0xabcnullgas',
            from: '0xfrom4',
            to: '0xto4',
            value: '10000',
            gasPrice: null
        };
        const result = normalizeTransaction(rawTx, blockNumberFromBlock, blockTimestamp, chain);
        expect(result.gasPrice).toBeNull();
    });
});

describe('Indexer processBlockFile', () => {
    const mockFilePath = 'test/blocks.json';
    const mockChain = 'eth';

    beforeEach(() => {
        // Reset mocks before each test
        mockedFs.readFile.mockReset();
        mockedRedisService.pushToRedisStream.mockReset();
        normalizeTransactionSpy.mockReset();
        // Restore console.error/warn mocks if needed for specific tests, or spy globally
        jest.spyOn(console, 'error').mockImplementation(() => {}); // Suppress error logs during tests
        jest.spyOn(console, 'log').mockImplementation(() => {}); // Suppress normal logs
    });

    afterEach(() => {
        // Restore original implementations
        jest.restoreAllMocks();
    });

    const createMockRawBlock = (blockNumber: number, txCount: number): RawBlock => ({
        number: blockNumber,
        timestamp: 1600000000 + blockNumber,
        transactions: Array(txCount).fill(null).map((_, i) => ({
            hash: `0xblock${blockNumber}tx${i}`,
            from: `0xfrom${i}`,
            to: `0xto${i}`,
            value: '100',
            blockNumber: blockNumber, // for simplicity, assume tx.blockNumber matches block.number
            gasPrice: '20000',
        })),
    });

    const mockTransactionEvent: TransactionEvent = {
        chain: mockChain,
        blockNumber: 1,
        hash: '0xmocktx',
        from: '0xmockfrom',
        to: '0xmockto',
        value: '100',
        gasPrice: '20000',
        timestamp: 1600000001,
    };

    it('should process a valid block file and push events to Redis', async () => {
        const mockBlocks: RawBlock[] = [createMockRawBlock(1, 2), createMockRawBlock(2, 1)];
        mockedFs.readFile.mockResolvedValue(JSON.stringify(mockBlocks));
        normalizeTransactionSpy.mockReturnValue(mockTransactionEvent); // Each call to normalize returns this

        await processBlockFile(mockFilePath, mockChain);

        expect(mockedFs.readFile).toHaveBeenCalledWith(mockFilePath, 'utf-8');
        expect(normalizeTransactionSpy).toHaveBeenCalledTimes(3); // 2 tx in block 1, 1 in block 2
        expect(mockedRedisService.pushToRedisStream).toHaveBeenCalledTimes(1);
        expect(mockedRedisService.pushToRedisStream).toHaveBeenCalledWith([
            mockTransactionEvent, mockTransactionEvent, mockTransactionEvent
        ]);
    });

    it('should handle batching correctly when BATCH_SIZE is exceeded', async () => {
        // BATCH_SIZE is 100 in indexer.ts
        const txCount = 150;
        const mockBlock = createMockRawBlock(1, txCount);
        mockedFs.readFile.mockResolvedValue(JSON.stringify([mockBlock]));
        normalizeTransactionSpy.mockReturnValue(mockTransactionEvent);

        await processBlockFile(mockFilePath, mockChain);

        expect(normalizeTransactionSpy).toHaveBeenCalledTimes(txCount);
        expect(mockedRedisService.pushToRedisStream).toHaveBeenCalledTimes(2); // 100, then 50
        expect(mockedRedisService.pushToRedisStream.mock.calls[0][0].length).toBe(100);
        expect(mockedRedisService.pushToRedisStream.mock.calls[1][0].length).toBe(50);
    });

    it('should skip processing if block file is invalid JSON', async () => {
        mockedFs.readFile.mockResolvedValue('invalid json');
        // const errorSpy = jest.spyOn(console, 'error'); // Already spied in beforeEach

        await processBlockFile(mockFilePath, mockChain);

        expect(normalizeTransactionSpy).not.toHaveBeenCalled();
        expect(mockedRedisService.pushToRedisStream).not.toHaveBeenCalled();
        expect(console.error).toHaveBeenCalledWith(
            expect.stringContaining(`Error processing file ${mockFilePath}`),
            expect.any(SyntaxError) // Check for JSON parsing error
        );
        // errorSpy.mockRestore();
    });

    it('should skip processing if block file fails schema validation', async () => {
        const invalidData = [{ invalid_structure: true }];
        mockedFs.readFile.mockResolvedValue(JSON.stringify(invalidData));
        // const errorSpy = jest.spyOn(console, 'error');

        await processBlockFile(mockFilePath, mockChain);

        expect(normalizeTransactionSpy).not.toHaveBeenCalled();
        expect(mockedRedisService.pushToRedisStream).not.toHaveBeenCalled();
        expect(console.error).toHaveBeenCalledWith(
            expect.stringContaining(`Invalid block file structure in ${mockFilePath}`),
            expect.any(Array) // Zod errors are an array of issues
        );
        // errorSpy.mockRestore();
    });

    it('should handle readFile errors gracefully', async () => {
        mockedFs.readFile.mockRejectedValue(new Error('File read error'));
        // const errorSpy = jest.spyOn(console, 'error');

        await processBlockFile(mockFilePath, mockChain);

        expect(normalizeTransactionSpy).not.toHaveBeenCalled();
        expect(mockedRedisService.pushToRedisStream).not.toHaveBeenCalled();
        expect(console.error).toHaveBeenCalledWith(
            expect.stringContaining(`Error processing file ${mockFilePath}`),
            expect.any(Error)
        );
        // errorSpy.mockRestore();
    });

}); 