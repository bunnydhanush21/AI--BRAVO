/**
 * API Configuration — Single source of truth for backend URLs.
 * Uses Next.js NEXT_PUBLIC_ environment variables with localhost fallback.
 */

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
const WS_BASE = process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8000';

export const API = {
  /** Base HTTP URL for the FastAPI backend */
  base: API_BASE,

  /** WebSocket URL */
  ws: `${WS_BASE}/ws`,

  /** Build a full API endpoint URL */
  url: (path: string) => `${API_BASE}${path}`,
} as const;
