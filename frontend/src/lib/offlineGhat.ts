import { get } from "./api";
import type { LatLon, Text } from "./types";

interface OfflineTurn { ghat: Text; lat: number; lon: number; severity: string; warn_m: number }
interface Pack { made_at: string; turns: OfflineTurn[] }
const KEY = "navisense.ghatpack";

/** Saves every marked bend on the phone, for places without signal. */
export async function refreshOfflinePack(): Promise<Pack> {
  const pack = await get<Pack>("/ghats/offline-pack");
  try { localStorage.setItem(KEY, JSON.stringify(pack)); } catch { /* storage is full or blocked */ }
  return pack;
}
export function readOfflinePack(): Pack | null {
  try { return JSON.parse(localStorage.getItem(KEY) ?? "null"); } catch { return null; }
}
export function metres(a: LatLon, b: LatLon): number {
  const mLon = 111_320 * Math.cos((a[0] * Math.PI) / 180);
  return Math.hypot((a[0] - b[0]) * 110_574, (a[1] - b[1]) * mLon);
}
/** Works with GPS alone. It can only say "a bend is near", never who is behind it. */
export function nearestBend(at: LatLon): { turn: OfflineTurn; distance: number } | null {
  let best: { turn: OfflineTurn; distance: number } | null = null;
  for (const turn of readOfflinePack()?.turns ?? []) {
    const distance = metres(at, [turn.lat, turn.lon]);
    if (distance <= turn.warn_m && (!best || distance < best.distance)) best = { turn, distance };
  }
  return best;
}
