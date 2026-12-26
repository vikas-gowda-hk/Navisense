import { useQuery } from "@tanstack/react-query";
import { ArrowUpDown, Ban, ExternalLink, Flag, Gauge, Scale, ShieldCheck } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Polyline } from "react-leaflet";
import { JourneyStrip } from "../components/JourneyStrip";
import { MapView, VehicleLayer } from "../components/MapView";
import { Milestone } from "../components/Milestone";
import { PlaceSelect, VehiclePicker } from "../components/pickers";
import { AlertItem, ErrorNote, Field, LevelMark, Loading, SimTag, SubmitButton } from "../components/ui";
import { useI18n } from "../context/I18n";
import { useLive } from "../context/Live";
import { api } from "../lib/api";
import { clock, duration, istInput, LEVEL_COLOR } from "../lib/format";
import type { Preference, RouteOption, Segment, VehicleType } from "../lib/types";

const PREFERENCES: { id: Preference; icon: typeof Gauge }[] = [{ id: "fastest", icon: Gauge }, { id: "safest", icon: ShieldCheck }, { id: "balanced", icon: Scale }];

export function SourceLine({ alert }: { alert: RouteOption["alerts"][number] }) {
  const { t } = useI18n();
  if (!alert.source) return null;
  return <>{t("source")}: {alert.source.url ? <a className="link" href={alert.source.url} target="_blank" rel="noreferrer">{alert.source.name}<ExternalLink className="ml-1 inline size-3" aria-hidden /></a> : alert.source.name}
    {alert.source.date && `, ${alert.source.date}`}. {t(`verify_${alert.source.verification as "press_report"}`)}</>;
}

export function RouteCard({ route, chosen, onChoose, name }: { route: RouteOption; chosen: boolean; onChoose: () => void; name: string }) {
  const { t, pick, locale } = useI18n();
  const signs = [...new Map(route.road_names.map((r) => [r.match(/(NH|SH)-?\d+[A-Z]?|Expressway/)?.[0] ?? "", r])).entries()].filter(([k]) => k).slice(0, 4);
  return (
    <label className={`block cursor-pointer rounded-lg border p-4 has-focus-visible:outline-3 has-focus-visible:outline-signlight ${chosen ? "border-signlight bg-raised" : "border-line bg-panel hover:border-soft"}`}>
      <input type="radio" name={name} className="sr-only" checked={chosen} onChange={onChoose} />
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xl leading-tight font-bold">{duration(route.minutes, t)}</p>
          <p className="text-soft">{route.km} km, {t("arrive_at", { time: clock(route.arrive_at, locale) })}</p>
        </div>
        <div className="shrink-0 text-right"><p className="text-xl leading-tight font-bold" style={{ color: route.blocked ? "#f5696d" : LEVEL_COLOR[route.level] }}>{route.blocked ? <Ban className="ml-auto size-6" aria-hidden /> : route.safety}</p>
          <p className="text-sm text-soft">{route.blocked ? t("not_possible") : t("safety_score")}</p></div>
      </div>
      <p className="mt-2 leading-snug">{t("via", { places: route.via.map(pick).join(", ") })}{route.ghats.length > 0 && <span className="text-caution"> {route.ghats.map(pick).join(", ")}</span>}</p>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        {signs.map(([k, full]) => <Milestone key={k} name={full} size="sm" />)}
        <span className="flex-1" />
        {route.best_for.map((p) => <span key={p} className="rounded-full bg-safe px-2.5 py-0.5 text-sm font-bold text-night">{t(`pref_${p}`)}</span>)}
        {route.includes_simulated && <SimTag />}
      </div>
    </label>
  );
}

export function RouteLines({ options, chosen, active }: { options: RouteOption[]; chosen: number; active: Segment | null }) {
  return (
    <>
      {options.map((o, i) => i !== chosen && o.segments.map((s, j) => <Polyline key={`${i}-${j}`} positions={s.line} pathOptions={{ color: "#7f93b5", weight: 4, opacity: 0.55, dashArray: o.blocked ? "2 8" : undefined }} />))}
      {options[chosen]?.segments.map((s, j) => <Polyline key={`${chosen}-${j}-c`} positions={s.line} pathOptions={{ color: LEVEL_COLOR[s.level], weight: s === active ? 11 : 6, opacity: 1 }} />)}
    </>
  );
}

export function RouteAdvisor() {
  const { t, pick } = useI18n();
  const { vehicles } = useLive();
  const [params, setParams] = useSearchParams();
  const [form, setForm] = useState({ from: params.get("from") ?? "bengaluru", to: params.get("to") ?? "mangaluru", stop: params.get("stop") ?? "", vehicle: (params.get("vehicle") ?? "car") as VehicleType, at: params.get("at") ?? istInput(new Date()) });
  const [wish, setWish] = useState<Preference>("balanced");
  const [picked, setPicked] = useState<number | null>(null);
  const [active, setActive] = useState<Segment | null>(null);
  const asked = params.get("from") && params.get("to");
  const set = (patch: Partial<typeof form>) => setForm((f) => ({ ...f, ...patch }));

  const { data, error, isFetching, refetch } = useQuery({
    queryKey: ["routes", params.toString()], enabled: !!asked, staleTime: 60_000, retry: false,
    queryFn: async () => (await api.post<{ options: RouteOption[]; all_blocked: boolean }>("/routes/search", {
      origin: params.get("from"), destination: params.get("to"), stops: params.get("stop") ? [params.get("stop")] : [], vehicle: params.get("vehicle") ?? "car", ...(params.get("at") ? { depart_at: params.get("at") } : {}) })).data });
  useEffect(() => { setPicked(null); setActive(null); }, [data, wish]);

  const options = data?.options ?? [];
  const preferred = Math.max(0, options.findIndex((o) => o.best_for.includes(wish)));
  const chosen = picked ?? preferred;
  const route = options[chosen];
  const same = form.from === form.to;
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!form.from || !form.to || same) return;
    setParams({ from: form.from, to: form.to, vehicle: form.vehicle, at: form.at, ...(form.stop ? { stop: form.stop } : {}) });
    if (asked) void refetch();
  };
  return (
    <div className="flex flex-col lg:h-full lg:flex-row">
      <div className="p-4 sm:p-5 lg:w-[430px] lg:shrink-0 lg:overflow-y-auto lg:border-r lg:border-line">
        <h1 className="mb-4 text-2xl">{t("nav_routes")}</h1>
        <form onSubmit={submit} className="grid gap-4" noValidate>
          <div className="grid grid-cols-[1fr_auto] items-end gap-2">
            <div className="grid gap-3"><Field label={t("from")}><PlaceSelect value={form.from} onChange={(from) => set({ from })} /></Field>
              <Field label={t("to")} error={same ? t("err_same_place") : undefined}><PlaceSelect value={form.to} onChange={(to) => set({ to })} /></Field></div>
            <button type="button" className="btn-quiet mb-10 px-3" aria-label={t("swap")} title={t("swap")} onClick={() => set({ from: form.to, to: form.from })}><ArrowUpDown className="size-5" aria-hidden /></button>
          </div>
          <VehiclePicker value={form.vehicle} onChange={(vehicle) => set({ vehicle })} />
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label={t("leave_at")}><input type="datetime-local" className="input" value={form.at} onChange={(e) => set({ at: e.target.value })} required /></Field>
            <Field label={t("stop")}><PlaceSelect optional value={form.stop} onChange={(stop) => set({ stop })} /></Field>
          </div>
          <SubmitButton busy={isFetching} disabled={!form.from || !form.to || same || !form.at}>{t("compare_routes")}</SubmitButton>
        </form>
        {error && <div className="mt-4"><ErrorNote error={error} retry={refetch} /></div>}
        {isFetching && !data && <Loading label={t("checking_routes")} />}
        {data && (
          <section className="mt-6" aria-label={t("route_options")}>
            {data.all_blocked ? <div role="alert" className="mb-3 rounded-md border border-danger bg-danger/10 p-3"><strong>{t("all_blocked")}</strong><p className="text-soft">{t("all_blocked_hint")}</p>
              <Link className="link" to={`/planner?${params}`}>{t("find_time")}</Link></div>
              : <div role="group" aria-label={t("preference")} className="mb-3 grid grid-cols-3 rounded-md border border-line p-1">
                {PREFERENCES.map(({ id, icon: Icon }) => <button key={id} type="button" aria-pressed={wish === id} onClick={() => { setWish(id); setPicked(null); }} className={`flex min-h-10 items-center justify-center gap-1.5 rounded text-sm font-semibold ${wish === id ? "bg-sign text-white" : "text-soft hover:text-ink"}`}><Icon className="size-4" aria-hidden />{t(`pref_${id}`)}</button>)}
              </div>}
            <div className="grid gap-3">{options.map((o, i) => <RouteCard key={i} name="route" route={o} chosen={i === chosen} onChoose={() => setPicked(i)} />)}</div>
            <p className="mt-3 text-sm text-soft">{t("score_note")}</p>
          </section>
        )}
      </div>
      <div className="flex min-w-0 flex-1 flex-col lg:overflow-y-auto">
        <div className="h-[46vh] shrink-0 lg:h-[52%]"><MapView fit={route?.segments.flatMap((s) => [s.line[0], s.line[s.line.length - 1]])}><RouteLines options={options} chosen={chosen} active={active} /><VehicleLayer vehicles={vehicles} /></MapView></div>
        {route ? (
          <div className="grid gap-6 p-4 sm:p-5 xl:grid-cols-2">
            <div><JourneyStrip route={route} onHover={setActive} />
              <p className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-sm text-soft">
                {route.sources.weather.map((s) => <span key={s}>{t(`src_${s as "sample"}`)}</span>)}<span>{t("src_typical")}</span>{route.sources.geometry.includes("sample") && <span>{t("src_shape")}</span>}</p></div>
            <section><h2 className="flex items-center gap-3 text-lg"><Flag className="size-5 text-soft" aria-hidden />{t("on_this_route")}<LevelMark level={route.level} /></h2>
              {route.alerts.length ? route.alerts.map((a, i) => <AlertItem key={i} category={a.category} severity={a.severity} title={pick(a.text.title)} body={pick(a.text.body)} simulated={a.is_simulated} footer={<SourceLine alert={a} />} />)
                : <p className="mt-2 text-soft">{t("no_route_alerts")}</p>}</section>
          </div>
        ) : <p className="p-5 text-soft">{t("routes_empty")}</p>}
      </div>
    </div>
  );
}
