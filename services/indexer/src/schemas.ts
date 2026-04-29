import { z } from 'zod';

// Schema for the 'value' field, which is expected to be a string representation of a number (e.g., Wei)
// It could be a string or a number in the JSON, but we'll parse it as a string.
const StringifiedBigNumberSchema = z.union([z.string(), z.number()]).transform(String);

// Schema for a single raw transaction, based on fields accessed in indexer.ts
export const RawTransactionSchema = z.object({
  blockNumber: z.number().nullable().optional(), // tx.blockNumber might be null or missing
  hash: z.string(),
  from: z.string(),
  to: z.string().nullable(), // Can be null for contract creation
  value: StringifiedBigNumberSchema, // Expect string or number, will be string
  gasPrice: StringifiedBigNumberSchema.nullable().optional(),
  maxFeePerGas: StringifiedBigNumberSchema.nullable().optional(),
  maxPriorityFeePerGas: StringifiedBigNumberSchema.nullable().optional(),
  // Add any other fields if they are strictly necessary for the indexer from the raw tx
});

export type RawTransaction = z.infer<typeof RawTransactionSchema>;

// Schema for a single raw block
export const RawBlockSchema = z.object({
  number: z.number(), // block.number, used if tx.blockNumber is not present
  timestamp: z.number(), // Unix timestamp
  transactions: z.array(RawTransactionSchema),
  // Add any other fields if they are strictly necessary for the indexer from the raw block
});

export type RawBlock = z.infer<typeof RawBlockSchema>;

// Schema for the entire content of a block file (array of blocks)
export const BlockFileSchema = z.array(RawBlockSchema);

export type BlockFile = z.infer<typeof BlockFileSchema>; 