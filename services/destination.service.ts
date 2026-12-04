import { destinations } from '@/data/mock-data/destinations'
import type { Destination } from '@/types'
// Mock implementation. Swap the body for api<Destination[]>('/destinations') later.
export async function listDestinations(): Promise<Destination[]> { return destinations }
