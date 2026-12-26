import { CloudFog, CloudRain, Mountain, PawPrint, TrafficCone } from "lucide-react";
import { useState } from "react";
import { useI18n } from "../context/I18n";
import { clock, LEVEL_COLOR } from "../lib/format";
import type { RouteOption, Segment } from "../lib/types";
import { LevelMark } from "./ui";

const PART_NAMES = ["traffic", "weather", "wildlife", "restriction", "ghat"] as const;

/** The whole journey as one line: width is distance, colour is risk, icons say why. */
export function JourneyStrip({ route, onHover }: { route: RouteOption; onHover?: (s: Segment | null) => void }) {
  const { t, locale } = useI18n();
  const [active, setActive] = useState<number | null>(null);
  const choose = (i: number | null) => { setActive(i); onHover?.(i === null ? null : route.segments[i]); };
  const segment = active === null ? null : route.segments[active];
  const share = (km: number) => `${(km / route.km) * 100}%`;
  const reasons = (s: Segment) => [
    s.parts.ghat > 0 && Mountain, s.parts.wildlife >= 20 && PawPrint,
    s.weather.condition === "fog" ? CloudFog : s.parts.weather >= 20 && CloudRain, s.parts.traffic >= 60 && TrafficCone,
  ].filter(Boolean) as (typeof Mountain)[];

  // one icon group for each run of neighbouring segments with the same reasons
  const groups: { from: number; to: number; icons: (typeof Mountain)[] }[] = [];
  for (const s of route.segments) {
    const icons = reasons(s), last = groups[groups.length - 1];
    if (last && last.icons.length === icons.length && last.icons.every((x, i) => x === icons[i])) last.to = s.km_to;
    else groups.push({ from: s.km_from, to: s.km_to, icons });
  }
  const step = route.km > 250 ? 100 : route.km > 120 ? 50 : route.km > 50 ? 20 : 10;
  const ticks = Array.from({ length: Math.floor(route.km / step) }, (_, i) => (i + 1) * step).filter((k) => k < route.km * 0.84);

  return (
    <figure>
      <figcaption className="mb-2 flex items-baseline justify-between gap-3"><span className="font-semibold">{t("journey_strip")}</span>
        <span className="text-sm text-soft">{t("strip_hint")}</span></figcaption>
      <div className="relative h-6" aria-hidden>
        {groups.filter((g) => g.icons.length && (g.to - g.from) / route.km > 0.025).map((g) => (
          <span key={g.from} className="absolute flex -translate-x-1/2 gap-0.5 text-soft" style={{ left: share((g.from + g.to) / 2) }}>
            {g.icons.slice(0, (g.to - g.from) / route.km > 0.1 ? 3 : 1).map((Icon, i) => <Icon key={i} className="size-4.5" />)}
          </span>
        ))}
      </div>
      <div className="flex h-9 gap-px overflow-hidden rounded-md" onMouseLeave={() => choose(null)}>
        {route.segments.map((s, i) => (
          <button key={i} type="button" onMouseEnter={() => choose(i)} onFocus={() => choose(i)} onClick={() => choose(i)}
            aria-label={`km ${s.km_from}–${s.km_to}: ${t(`level_${s.level}`)}, ${s.risk}`}
            className={`h-full min-w-0 ${active === i ? "brightness-125" : ""}`} style={{ flex: `${s.km_to - s.km_from} 0 0`, background: LEVEL_COLOR[s.level], opacity: 0.45 + (0.55 * Math.min(s.risk, 80)) / 80 }} />
        ))}
      </div>
      <div className="relative mt-1 h-5 text-xs text-soft">
        <span className="absolute left-0">0 km</span>
        {ticks.map((k) => <span key={k} className="absolute -translate-x-1/2" style={{ left: share(k) }}>{k}</span>)}
        <span className="absolute right-0">{route.km} km</span>
      </div>
      <div className="mt-2 min-h-24 rounded-md bg-night p-3 text-sm sm:min-h-18" aria-live="polite">
        {segment ? (
          <>
            <p className="flex flex-wrap gap-x-4 gap-y-1"><strong>km {segment.km_from}–{segment.km_to}</strong><LevelMark level={segment.level} />
              <span>{t("risk_n", { n: segment.risk })}</span><span>{t("reach_at", { time: clock(segment.eta, locale) })}</span></p>
            <p className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-soft">
              {PART_NAMES.filter((p) => segment.parts[p] > 0).map((p) => <span key={p}>{t(`part_${p}`)} {segment.parts[p]}</span>)}
              <span>{Math.round(segment.weather.temperature_c)} °C, {t(`w_${segment.weather.condition}`)}</span></p>
          </>
        ) : <p className="text-soft">{t("strip_empty")}</p>}
      </div>
    </figure>
  );
}
