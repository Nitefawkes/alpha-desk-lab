import type { NextApiRequest, NextApiResponse } from 'next'
import calculateMetrics from "@/lib/calculateMetrics";

export default async function handler(
  req: NextApiRequest,
  res: NextApiResponse
) {
  if (req.method === 'GET') {
    const metrics = await calculateMetrics();
    if (metrics.error) {
        // Send a 500 error if the file couldn't be processed
        res.status(500).json({ error: metrics.error });
    } else {
        res.status(200).json(metrics);
    }
  } else {
    // Handle any other HTTP method
    res.setHeader('Allow', ['GET']);
    res.status(405).end(`Method ${req.method} Not Allowed`);
  }
} 