export interface TransactionEvent {
  hash: string;
  blockNumber: number;
  timestamp: number;
  chain: string;
  value: string;
  gas?: number;
  gasPrice?: number;
  maxFeePerGas?: number;
  maxPriorityFeePerGas?: number;
  // Add additional fields as required by the canonical schema
}

// Removed redundant interfaces and deprecated types. 