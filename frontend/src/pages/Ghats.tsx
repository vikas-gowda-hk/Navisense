import { useQuery } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, Navigation, Radio, WifiOff } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { CircleMarker, Polyline, Popup } from "react-leaflet";
import { Link, useParams } from "react-router-dom";
import { BendView } from "../components/BendView";
import { MapView, VehicleLayer } from "../components/MapView";
import { Milestone } from "../components/Milestone";
import { Empty, ErrorNote, Loading, PageTitle, SimTag } from "../components/ui";
import { VehicleIcon } from "../components/VehicleIcon";
import { useAuth } from "../context/Auth";
import { useI18n } from "../context/I18n";
import { useLive } from "../context/Live";
import { get } from "../lib/api";
import { SEVERITY_COLOR } from "../lib/format";
import { readOfflinePack, refreshOfflinePack } from "../lib/offlineGhat";
import type { Advice, GhatDetail, GhatSummary, LatLon, LiveVehicle, Turn } from "../lib/types";
import { speak } from "../lib/voice";

const TURN_COLOR = { moderate: "#f5b13d", sharp: "#ff8f4a", hairpin: "#f5696d" };

export function Ghats() {
  const { t, pick } = useI18n();
  const { data, error, refetch } = useQuery({ queryKey: ["ghats"], queryFn: () => get<GhatSummary[]>("/ghats"), refetchInterval: 15_000 });
  const [saved, setSaved] = useState(() => readOfflinePack()?.turns.length ?? 0);
  useEffect(() => { refreshOfflinePack().then((p) => setSaved(p.turns.length)).catch(() => undefined); }, []);
  return (
    <div className="page">
      <PageTitle title={t("nav_ghats")}>{t("ghats_intro")}</PageTitle>
      <div className="mb-5 flex flex-wrap items-center gap-3 rounded-lg border border-line bg-panel p-4">
        <WifiOff className="size-5 shrink-0 text-soft" aria-hidden /><p className="min-w-48 flex-1">{saved ? t("offline_saved", { n: saved }) : t("offline_none")}</p>
        <Link to="/drive" className="btn-main"><Navigation className="size-4" aria-hidden />{t("drive_mode")}</Link>
      </div>
      {error ? <ErrorNote error={error} retry={refetch} /> : !data ? <Loading /> : (
        <ul className="grid gap-3 md:grid-cols-2">
          {data.map((g) => (
            <li key={g.slug}><Link to={`/ghats/${g.slug}`} className="flex h-full gap-4 rounded-lg border border-line bg-panel p-4 hover:border-signlight">
              <Milestone name={g.road_name} />
              <div className="min-w-0 flex-1"><h2 className="text-xl">{pick(g.name)}</h2><p className="text-soft">{pick(g.from)} – {pick(g.to)}, {g.length_km} km</p>
                <p className="mt-2">{t("bends_n", { n: g.turns, h: g.hairpins })}</p>
                <p className={`mt-1 flex items-center gap-2 ${g.status.vehicles ? "text-signlight" : "text-soft"}`}><Radio className="size-4 shrink-0" aria-hidden />{g.status.vehicles ? t("sharing_n", { n: g.status.vehicles }) : t("sharing_none")}</p></div>
            </Link></li>
          ))}
        </ul>
      )}
      <p className="mt-5 max-w-[70ch] text-soft">{t("ghat_limits")}</p>
    </div>
  );
}

/** What one driver sees. The colours and words change with the advice; it never turns green. */
export function AdvicePanel({ advice, me, line, vehicles, silent }: { advice: Advice | undefined; me: LiveVehicle; line?: LatLon[]; vehicles: LiveVehicle[]; silent?: boolean }) {
  const { t, pick, lang } = useI18n();
  const spoken = useRef("");
  useEffect(() => {
    const key = advice ? `${advice.turn.id}-${advice.state}-${advice.severity}` : "";
    if (!silent && advice && advice.severity !== "caution" && key !== spoken.current) speak(advice.text.body, lang);
    if (advice) spoken.current = key;
  }, [advice, lang, silent]);
  if (!advice) return <div className="rounded-lg border-2 border-line bg-panel p-4"><p className="text-lg font-bold">{t("no_bend_near")}</p><p className="text-soft">{me.direction ? t("keep_watch") : t("direction_unknown")}</p></div>;
  const color = SEVERITY_COLOR[advice.severity];
  return (
    <div className="overflow-hidden rounded-lg border-3 bg-panel" style={{ borderColor: color }}>
      <div className="px-4 py-3 text-night" style={{ background: color }}><p className="flex items-center justify-between gap-3 text-xl leading-tight font-extrabold"><span>{pick(advice.text.title)}</span><span className="shrink-0">{Math.max(0, Math.round(advice.distance_m / 10) * 10)} m</span></p></div>
      {line && <div className="h-56 bg-night/50"><BendView line={line} advice={advice} me={me} others={vehicles.filter((v) => v.id !== me.id)} /></div>}
      <div className="p-4">
        <p className="text-lg leading-snug">{pick(advice.text.body)}</p>
        {advice.wait && <p className="mt-2 rounded bg-raised p-2.5">{pick(advice.wait.body)}</p>}
        {advice.opposing ? (
          <dl className="mt-3 grid grid-cols-3 gap-2 text-sm">
            <div><dt className="text-soft">{t("other_vehicle")}</dt><dd className="flex items-center gap-1.5 font-semibold"><VehicleIcon type={advice.opposing.category} className="size-4" />{t(`v_${advice.opposing.category}`)}</dd></div>
            <div><dt className="text-soft">{t("data_age_label")}</dt><dd className="font-semibold">{t("seconds_n", { n: advice.data_age_s ?? 0 })}</dd></div>
            <div><dt className="text-soft">{t("data_confidence")}</dt><dd className="font-semibold">{advice.confidence}%</dd></div>
          </dl>
        ) : <p className="mt-3 text-sm text-soft">{t("no_data_other_side")}</p>}
        {advice.opposing?.is_simulated && <p className="mt-2"><SimTag /></p>}
      </div>
    </div>
  );
}

export function GhatPage() {
  const { slug = "" } = useParams();
  const { t, pick } = useI18n();
  const { user } = useAuth();
  const { vehicles: all, advice, simulation } = useLive();
  const { data, error, refetch } = useQuery({ queryKey: ["ghats", slug], queryFn: () => get<GhatDetail>(`/ghats/${slug}`), refetchInterval: 10_000 });
  const [picked, setPicked] = useState<string | null>(null);
  const here = useMemo(() => all.filter((v) => v.road === data?.road), [all, data?.road]);
  const me = here.find((v) => v.id === picked) ?? here.find((v) => v.category === "motorcycle") ?? here[0];
  const roadLine = data?.line;
  const fit = useMemo(() => {
    if (!roadLine) return undefined;
    // When vehicles are moving, open close to them; otherwise show the whole ghat.
    if (me) { const pad = 0.006; return [[me.lat - pad, me.lon - pad], [me.lat + pad, me.lon + pad]] as LatLon[]; }
    return roadLine;
  }, [roadLine, me?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  if (error) return <div className="page"><ErrorNote error={error} retry={refetch} /></div>;
  if (!data) return <Loading />;
  const live = { total: here.length, up: here.filter((v) => v.direction === 1).length, down: here.filter((v) => v.direction === -1).length };
  return (
    <div className="flex flex-col lg:h-full lg:flex-row">
      <div className="flex min-w-0 flex-1 flex-col lg:overflow-y-auto">
        <header className="flex items-center gap-4 p-4 sm:px-5"><Milestone name={data.road_name} /><div className="min-w-0"><h1 className="text-2xl">{pick(data.name)}</h1><p className="text-soft">{pick(data.from)} – {pick(data.to)}, {data.length_km} km</p></div></header>
        <div className="h-[48vh] shrink-0 lg:h-auto lg:min-h-80 lg:flex-1">
          <MapView fit={fit}>
            <Polyline positions={data.line} pathOptions={{ color: "#5f86c4", weight: 7 }} />
            {data.turns.map((turn) => <TurnDot key={turn.id} turn={turn} />)}
            <VehicleLayer vehicles={here} selected={me?.id} onSelect={setPicked} />
          </MapView>
        </div>
        <section className="p-4 sm:px-5"><h2 className="mb-1 text-lg">{t("occupancy_title")}</h2><p className="mb-3 text-sm text-soft">{t("occupancy_hint")}</p><Occupancy ghat={data} vehicles={here} />
          <p className="mt-3 text-sm text-soft">{data.geometry_source === "sample" ? t("shape_sample") : t("shape_osm")}</p></section>
      </div>
      <aside className="border-line p-4 sm:p-5 lg:w-[400px] lg:shrink-0 lg:overflow-y-auto lg:border-l">
        <h2 className="mb-1 text-lg">{t("ride_along")}</h2>
        {me ? (
          <>
            <p className="mb-3 text-soft">{t("ride_along_hint")}</p>
            <div className="mb-4 flex flex-wrap gap-2">
              {here.map((v) => <button key={v.id} type="button" aria-pressed={v.id === me.id} onClick={() => setPicked(v.id)} className={`flex min-h-11 items-center gap-1.5 rounded-md border px-2.5 text-sm font-semibold ${v.id === me.id ? "border-signlight bg-sign text-white" : "border-line bg-panel"}`}>
                <VehicleIcon type={v.category} className="size-5" />{v.direction === 1 ? <ArrowUp className="size-4" aria-label={t("uphill")} /> : v.direction === -1 ? <ArrowDown className="size-4" aria-label={t("downhill")} /> : "?"}{v.speed_kmh} km/h</button>)}
            </div>
            <AdvicePanel advice={advice[me.id]} me={me} line={data.line} vehicles={here} />
          </>
        ) : <Empty>{t("ghat_empty")} {user?.role === "administrator" ? <Link className="link" to="/admin?tab=simulation">{t("start_sim")}</Link> : simulation?.status !== "running" && t("ask_admin_sim")}</Empty>}
        <dl className="mt-5 grid grid-cols-3 gap-3 border-t border-line pt-4">
          {([["sharing_now", live.total], ["uphill", live.up], ["downhill", live.down]] as const).map(([k, n]) => <div key={k}><dt className="text-sm text-soft">{t(k)}</dt><dd className="text-2xl font-bold">{n}</dd></div>)}
        </dl>
        <p className="mt-4 text-sm text-soft">{t("ghat_limits")}</p>
      </aside>
    </div>
  );
}

function TurnDot({ turn }: { turn: Turn }) {
  const { t } = useI18n();
  return <CircleMarker center={[turn.lat, turn.lon]} radius={turn.severity === "hairpin" ? 6 : 4.5} pathOptions={{ color: "#0a1730", weight: 1.5, fillColor: TURN_COLOR[turn.severity], fillOpacity: 1 }}>
    <Popup><strong>{t(`turn_${turn.severity}`)}</strong><p>km {turn.km}. {t("warns_from", { n: turn.warn_m })}</p><p>{t(turn.source === "admin" ? "turn_admin" : "turn_detected")}</p></Popup></CircleMarker>;
}

/** One cell per segment, like looking along the road. A cell without data says so; it is never "clear". */
function Occupancy({ ghat, vehicles }: { ghat: GhatDetail; vehicles: LiveVehicle[] }) {
  const { t } = useI18n();
  return (
    <ol className="flex gap-1 overflow-x-auto pb-2">
      {ghat.status.segments.map((s) => {
        const inside = vehicles.filter((v) => v.chainage_m !== null && v.chainage_m / 1000 >= s.from_km && v.chainage_m / 1000 < s.to_km);
        const mixed = inside.some((v) => v.direction === 1) && inside.some((v) => v.direction === -1);
        return (
          <li key={s.from_km} className="flex w-13 shrink-0 flex-col items-center rounded border bg-panel p-1 text-xs" style={{ borderColor: mixed ? "#ff8f4a" : inside.length ? "#7db0ff" : "#264270" }}>
            <span className="flex h-11 flex-col items-center justify-center text-ink">{inside.length ? inside.slice(0, 2).map((v) => <span key={v.id} className="flex items-center">{v.direction === 1 ? <ArrowUp className="size-3.5" aria-hidden /> : <ArrowDown className="size-3.5" aria-hidden />}<VehicleIcon type={v.category} className="size-4.5" /></span>) : <span className="text-center text-[10px] leading-tight text-soft">{t("no_data_short")}</span>}</span>
            <span className="text-soft" title={t("bends_only", { n: s.turns })}>km {Math.round(s.from_km)}</span>
          </li>
        );
      })}
    </ol>
  );
}
