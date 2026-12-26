import type { Advice, LatLon, LiveVehicle } from "../lib/types";
import { SEVERITY_COLOR } from "../lib/format";

const M_LAT = 110_574;
const REACH = 420;
/** A small drawing of the next bend from above, turned so that you always drive upwards. */
export function BendView({ line, advice, me, others }: { line: LatLon[]; advice: Advice; me: LiveVehicle; others: LiveVehicle[] }) {
  const mLon = 111_320 * Math.cos((advice.turn.lat * Math.PI) / 180);
  const local = ([lat, lon]: LatLon): [number, number] => [(lon - advice.turn.lon) * mLon, -(lat - advice.turn.lat) * M_LAT];
  const [mx, my] = local([me.lat, me.lon]);
  const angle = Math.hypot(mx, my) < 15 ? 0 : 90 - (Math.atan2(my, mx) * 180) / Math.PI;
  // Follow the road for REACH metres both ways from the bend, so other arms of the ghat do not confuse the picture.
  const points = line.map(local);
  const middle = points.reduce((best, p, i) => (Math.hypot(...p) < Math.hypot(...points[best]) ? i : best), 0);
  const along = (step: 1 | -1) => {
    const out: [number, number][] = [];
    for (let i = middle, gone = 0; points[i] && gone < REACH; i += step) { out.push(points[i]); if (points[i + step]) gone += Math.hypot(points[i + step][0] - points[i][0], points[i + step][1] - points[i][1]); }
    return out;
  };
  const near = [...along(-1).reverse(), ...along(1).slice(1)];
  const path = near.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join("");
  const shown = others.filter((v) => v.chainage_m !== null && Math.abs(v.chainage_m - advice.turn.chainage_m) < REACH);
  const color = SEVERITY_COLOR[advice.severity];
  return (
    <svg viewBox="-230 -200 460 430" className="h-full max-h-64 w-full" aria-hidden>
      <g transform={`rotate(${angle})`} style={{ transition: "transform 0.8s" }}>
        <path d={path} fill="none" stroke="#3a5688" strokeWidth="44" strokeLinejoin="round" strokeLinecap="round" />
        <path d={path} fill="none" stroke="#0f2040" strokeWidth="36" strokeLinejoin="round" strokeLinecap="round" />
        <path d={path} fill="none" stroke="#f7c62f" strokeWidth="2.5" strokeDasharray="12 12" />
        <circle r="30" fill="none" stroke={color} strokeWidth="5" strokeDasharray="8 6" />
        {shown.map((v) => { const [x, y] = local([v.lat, v.lon]); const heavy = v.category === "bus" || v.category === "truck";
          return <circle key={v.id} cx={x} cy={y} r={heavy ? 17 : 12} fill={v.direction === me.direction ? "#64748b" : "#ff8f4a"} stroke="#fff" strokeWidth="3" />; })}
        <circle cx={mx} cy={my} r="13" fill="#1f6feb" stroke="#fff" strokeWidth="4" />
      </g>
    </svg>
  );
}
