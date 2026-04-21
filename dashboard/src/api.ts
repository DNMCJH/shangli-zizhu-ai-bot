import type { Stats, MessageLog, KeywordRule } from './types';

const BASE = '/api';

export async function getStats(): Promise<Stats> {
  const res = await fetch(`${BASE}/stats`);
  return res.json();
}

export async function getLogs(limit = 20, onlyLowScore = false): Promise<MessageLog[]> {
  const params = new URLSearchParams({ limit: String(limit) });
  if (onlyLowScore) params.set('low_score', 'true');
  const res = await fetch(`${BASE}/logs?${params}`);
  return res.json();
}

export async function getKeywords(): Promise<KeywordRule[]> {
  const res = await fetch(`${BASE}/keywords`);
  return res.json();
}

export async function reloadKeywords(): Promise<{ success: boolean }> {
  const res = await fetch(`${BASE}/keywords/reload`, { method: 'POST' });
  return res.json();
}

export async function getQQStatus(): Promise<{ connected: boolean; info: unknown }> {
  const res = await fetch(`${BASE}/qq/status`);
  return res.json();
}
