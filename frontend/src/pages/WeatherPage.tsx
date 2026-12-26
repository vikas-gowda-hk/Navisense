import { useQuery } from "@tanstack/react-query";
import { Cloud, CloudFog, CloudLightning, CloudRain, CloudRainWind, Sun, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { VehiclePicker } from "../components/pickers";
import { ErrorNote, LevelMark, Loading, PageTitle, SimTag, Tag } from "../components/ui";
import { useI18n } from "../context/I18n";
import { get } from "../lib/api";
import { clock, LEVEL_COLOR } from "../lib/format";
import type { Level, Text, VehicleType, Weather } from "../lib/types";

const ICON: Record<Weather["condition"], LucideIcon> = { clear: Sun, cloudy: Cloud, rain: CloudRain, heavy_rain: CloudRainWind, storm: CloudLightning, fog: CloudFog };
interface Row { road: string; kind: "ghat" | "forest"; name: Text; road_name: string; hours: (Weather & { at: string; risk: number; level: Level })[] }

export function WeatherPage() {
  const { t, pick, locale } = useI18n();
  const [vehicle, setVehicle] = useState<VehicleType>("motorcycle");
  const { data, error, refetch } = useQuery({ queryKey: ["weather", vehicle], queryFn: () => get<Row[]>("/weather/overview", { vehicle }), refetchInterval: 600_000, placeholderData: (p) => p });
  return (
    <div className="page"><PageTitle title={t("nav_weather")}>{t("weather_intro")}</PageTitle>
      <div className="mb-5 max-w-md"><VehiclePicker value={vehicle} onChange={setVehicle} /></div>
      {error ? <ErrorNote error={error} retry={refetch} /> : !data ? <Loading /> : (
        <><p className="mb-3 text-soft">{t(data.some((r) => r.hours[0].source === "sample") ? "src_sample" : "src_open-meteo")}</p>
          <ul className="grid gap-3">{data.map((row) => {
            const now = row.hours[0];
            return (
              <li key={row.road} className="panel p-4"><div className="flex flex-wrap items-center gap-x-4 gap-y-1"><h2 className="text-lg">{pick(row.name)}</h2><Tag>{t(row.kind === "ghat" ? "ghat_road" : "forest_road")}</Tag>{row.hours.some((h) => h.source === "simulated") && <SimTag />}<span className="text-soft">{row.road_name}</span><span className="sm:ml-auto"><LevelMark level={now.level} /></span></div>
                <p className="mt-1">{Math.round(now.temperature_c)} °C, {t(`w_${now.condition}`)}. {t("rain_n", { n: now.rain_mm })}. {t("wind_n", { n: Math.round(now.wind_kmh) })}. {t("visibility_n", { n: now.visibility_m >= 10_000 ? "10+" : (now.visibility_m / 1000).toFixed(1) })}.</p>
                <ol className="mt-3 flex gap-1 overflow-x-auto pb-1">{row.hours.map((h, i) => { const Icon = ICON[h.condition]; return <li key={h.at} className="flex min-w-18 flex-1 flex-col items-center gap-1 rounded bg-night px-1 py-2 text-sm" title={`${t(`w_${h.condition}`)}, ${t("risk_n", { n: h.risk })}`}><span className="text-soft">{i ? clock(h.at, locale) : t("now")}</span><Icon className="size-5" aria-label={t(`w_${h.condition}`)} /><span>{Math.round(h.temperature_c)}°</span><span className="h-1.5 w-full rounded-full" style={{ background: LEVEL_COLOR[h.level] }} /></li>; })}</ol></li>
            );
          })}</ul></>)}
    </div>
  );
}
