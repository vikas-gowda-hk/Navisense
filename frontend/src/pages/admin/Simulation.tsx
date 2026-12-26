import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeftRight, Pause, Play, Square } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { MapView, RoadLayer, VehicleLayer } from "../../components/MapView";
import { useRoads } from "../../components/pickers";
import { ErrorNote, Field, Loading } from "../../components/ui";
import { VehicleIcon, VEHICLES } from "../../components/VehicleIcon";
import { useI18n } from "../../context/I18n";
import { useLive } from "../../context/Live";
import { api, get } from "../../lib/api";
import type { SimState, Species } from "../../lib/types";

export function Simulation() {
  const { t, pick } = useI18n();
  const live = useLive();
  const queries = useQueryClient();
  const roads = useRoads().data ?? [];
  const { data, error } = useQuery({ queryKey: ["admin", "simulation"], queryFn: () => get<SimState>("/simulation") });
  const species = useQuery({ queryKey: ["species"], queryFn: () => get<Species[]>("/wildlife/species") });
  const [road, setRoad] = useState("charmadi-ghat");
  const [km, setKm] = useState(8);
  const [animal, setAnimal] = useState("elephant"), [weather, setWeather] = useState("heavy_rain"), [vehicle, setVehicle] = useState("bus"), [done, setDone] = useState("");
  const call = useMutation({
    mutationFn: ({ method = "post", url, body }: { method?: "post" | "put" | "patch"; url: string; body?: object; note?: string }) => api[method](`/simulation${url}`, body),
    onSuccess: (_r, v) => { setDone(v.note ?? ""); void queries.invalidateQueries({ queryKey: ["admin", "simulation"] }); } });
  if (error) return <ErrorNote error={error} />;
  if (!data) return <Loading />;
  const state = live.simulation ?? data;
  const current = data.scenarios?.find((s) => s.code === state.scenario);
  const place = roads.find((r) => r.slug === road);
  const maxKm = Math.floor(place?.length_km ?? 20);
  const focus = roads.find((r) => r.slug === (state.road ?? road));
  const send = (url: string, body: object, note: string) => call.mutate({ url, body, note });
  return (
    <div className="grid gap-6"><p className="max-w-[70ch] text-soft">{t("sim_intro")}</p>
      {call.error && <ErrorNote error={call.error} />}
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{data.scenarios?.map((s) => <button key={s.code} type="button" disabled={call.isPending} onClick={() => call.mutate({ url: "/start", body: { scenario: s.code } })} className={`flex gap-3 rounded-lg border p-4 text-left ${state.scenario === s.code ? "border-signlight bg-raised" : "border-line bg-panel hover:border-soft"}`}><Play className="mt-1 size-5 shrink-0 text-signlight" aria-hidden /><span><strong className="block leading-snug">{pick(s.name)}</strong><span className="text-[15px] text-soft">{pick(s.description)}</span></span></button>)}</div>
      {state.status !== "stopped" && <div className="grid gap-5 lg:grid-cols-2"><div>
        <div className="mb-3 flex flex-wrap items-center gap-2">{state.status === "running" ? <button type="button" className="btn-quiet" onClick={() => call.mutate({ url: "/pause" })}><Pause className="size-4" aria-hidden />{t("pause")}</button> : <button type="button" className="btn-main" onClick={() => call.mutate({ url: "/resume" })}><Play className="size-4" aria-hidden />{t("resume")}</button>}<button type="button" className="btn-quiet" onClick={() => call.mutate({ url: "/stop" })}><Square className="size-4" aria-hidden />{t("stop_sim")}</button>
          <label className="flex items-center gap-2"><span className="text-soft">{t("pace")}</span><select className="input w-auto" value={state.time_scale} onChange={(e) => call.mutate({ method: "put", url: "/speed", body: { time_scale: +e.target.value } })}>{[0.5, 1, 2, 5].map((x) => <option key={x} value={x}>{x}×</option>)}</select></label><span className="text-soft">{t("seconds_n", { n: state.elapsed_s })}</span></div>
        {focus?.ghat && <p className="mb-3"><Link className="link" to={`/ghats/${focus.ghat}`}>{t("open_ghat")}</Link></p>}{current?.code === "highway_accident" && <p className="mb-3"><Link className="link" to="/traffic">{t("open_traffic")}</Link></p>}{current?.code === "elephant_crossing" && <p className="mb-3"><Link className="link" to="/wildlife">{t("open_wildlife")}</Link></p>}
        <ul className="max-h-96 overflow-y-auto">{state.vehicles.map((v) => <li key={v.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-line py-2"><VehicleIcon type={v.category} className="size-6 text-soft" /><span className="min-w-28 flex-1"><strong>{v.id}</strong><span className="block text-sm text-soft">km {v.km}, {v.current_kmh} km/h</span></span><input type="range" className="w-24 accent-signlight" aria-label={`${t("speed")} ${v.id}`} min={0} max={100} step={5} defaultValue={v.speed_kmh} onPointerUp={(e) => call.mutate({ method: "patch", url: `/vehicles/${v.id}`, body: { speed_kmh: +e.currentTarget.value } })} onKeyUp={(e) => call.mutate({ method: "patch", url: `/vehicles/${v.id}`, body: { speed_kmh: +e.currentTarget.value } })} /><button type="button" className="btn-quiet px-3" aria-label={`${t("turn_round")} ${v.id}`} title={t("turn_round")} onClick={() => call.mutate({ method: "patch", url: `/vehicles/${v.id}`, body: { reverse: true } })}><ArrowLeftRight className="size-4" aria-hidden /></button></li>)}</ul></div>
        <div className="h-80 overflow-hidden rounded-lg border border-line lg:h-[440px]"><MapView fit={focus?.line}><RoadLayer roads={focus ? [focus] : []} /><VehicleLayer vehicles={live.vehicles.filter((v) => v.is_simulated)} /></MapView></div></div>}
      <section className="panel p-4 sm:p-5"><h2 className="mb-1 text-lg">{t("trigger_title")}</h2><p className="mb-4 text-soft">{t("trigger_intro")}</p>
        <div className="mb-4 grid gap-3 sm:grid-cols-[1fr_8rem]"><Field label={t("road")}><select className="input" value={road} onChange={(e) => { setRoad(e.target.value); setKm(1); }}>{[...roads].filter((r) => r.coverage === "full").sort((a, b) => a.name.localeCompare(b.name)).map((r) => <option key={r.slug} value={r.slug}>{r.name} ({r.slug})</option>)}</select></Field><Field label={t("at_km")} hint={`0–${maxKm}`}><input type="number" className="input" min={0} max={maxKm} step={0.1} value={km} onChange={(e) => setKm(Math.min(maxKm, Math.max(0, +e.target.value)))} /></Field></div>
        <div className="grid gap-3 md:grid-cols-2">
          <div className="flex items-end gap-2"><div className="flex-1"><Field label={t("animal")}><select className="input" value={animal} onChange={(e) => setAnimal(e.target.value)}>{species.data?.map((s) => <option key={s.code} value={s.code}>{pick(s.name)}</option>)}</select></Field></div><button type="button" className="btn-quiet" onClick={() => send("/wildlife", { species: animal, road, km }, t("nav_wildlife"))}>{t("trigger")}</button></div>
          <div className="flex items-end gap-2"><div className="flex-1"><Field label={t("nav_weather")}><select className="input" value={weather} onChange={(e) => setWeather(e.target.value)}>{(["heavy_rain", "fog", "storm", "clear"] as const).map((w) => <option key={w} value={w}>{t(`w_${w}`)}</option>)}</select></Field></div><button type="button" className="btn-quiet" onClick={() => send("/weather", { road, kind: weather }, t("nav_weather"))}>{t("trigger")}</button></div>
          <div className="flex items-end gap-2"><div className="flex-1"><Field label={t("vehicle")}><select className="input" value={vehicle} onChange={(e) => setVehicle(e.target.value)}>{VEHICLES.map((v) => <option key={v} value={v}>{t(`v_${v}`)}</option>)}</select></Field></div><button type="button" className="btn-quiet" onClick={() => send("/vehicles", { category: vehicle, road, km, direction: -1, speed_kmh: 25 }, t("vehicle"))}>{t("add")}</button></div>
          <div className="flex flex-wrap items-end gap-2"><button type="button" className="btn-quiet" onClick={() => send("/incident", { road, km, kind: "accident" }, t("k_accident"))}>{t("trigger_accident")}</button><button type="button" className="btn-quiet" onClick={() => send("/incident/clear", {}, t("reopen_lanes"))}>{t("reopen_lanes")}</button></div></div>
        {done && <p role="status" className="mt-3 text-safe">{t("triggered", { what: done })}</p>}</section>
    </div>
  );
}
