import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Area, CartesianGrid, ComposedChart, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { MapView, RoadLayer, pinIcon } from "../components/MapView";
import { useRoads } from "../components/pickers";
import { Empty, ErrorNote, Field, Loading, PageTitle, SimTag, SubmitButton, CATEGORY_ICON } from "../components/ui";
import { Marker } from "react-leaflet";
import { useI18n, type StringKey } from "../context/I18n";
import { api, get } from "../lib/api";
import { CHART } from "../lib/chart";
import { ago, SERIES } from "../lib/format";
import type { Forecast, Incident, ModelInfo, Text } from "../lib/types";

interface Overview {
  incidents: Incident[]; roads: { road: string; name: string; from: Text; to: Text; level: number }[]; pattern: Record<string, number>[];
  pattern_roads: { road: string; name: string; from: Text; to: Text }[]; model: ModelInfo;
}

function RecoveryRange({ forecast }: { forecast: Forecast }) {
  const { t } = useI18n();
  return <p className="text-xl font-bold">{t("range_min", { a: forecast.low_min, b: forecast.high_min })}</p>;
}

function IncidentCard({ incident }: { incident: Incident }) {
  const { t } = useI18n();
  const { data } = useQuery({ queryKey: ["traffic", "incident", incident.id], queryFn: () => get<Incident & { history: { minute: number; queue_m: number }[] }>(`/traffic/incidents/${incident.id}`) });
  return (
    <article className="panel p-4">
      <div className="flex flex-wrap items-start justify-between gap-3"><div><h3 className="flex flex-wrap items-center gap-2 text-lg">{t(`k_${incident.kind}` as StringKey)}{incident.is_simulated && <SimTag />}</h3><p className="text-soft">{incident.road_name}, km {incident.km}. {ago(incident.created_at, t)}</p></div>
        <div className="sm:text-right"><p className="text-sm text-soft">{t("may_improve_in")}</p><RecoveryRange forecast={incident.forecast} /></div></div>
      {incident.description && !incident.is_simulated && <p className="mt-2">{incident.description}</p>}
      <dl className="mt-3 grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
        {([["queue", `${(incident.queue_m / 1000).toFixed(1)} km`], ["speed", `${incident.speed_kmh} km/h`], ["arriving", `${incident.inflow_vph}/h`], ["leaving", `${incident.outflow_vph}/h`]] as const).map(([k, v]) => <div key={k}><dt className="text-soft">{t(k)}</dt><dd className="text-base font-semibold">{v}</dd></div>)}
      </dl>
      {data && data.history.length > 3 && (
        <figure className="mt-4"><figcaption className="mb-1 text-sm text-soft">{t("queue_chart")}</figcaption>
          <ResponsiveContainer width="100%" height={150}><ComposedChart data={data.history} margin={{ top: 6, right: 8, left: -12, bottom: 0 }}>
            <CartesianGrid stroke={CHART.grid} vertical={false} /><XAxis dataKey="minute" type="number" domain={["dataMin", "dataMax"]} tickLine={false} axisLine={{ stroke: CHART.grid }} /><YAxis tickLine={false} axisLine={false} width={52} />
            <Tooltip {...CHART.tooltip} labelFormatter={(m) => t("minute_n", { n: String(m) })} formatter={(v) => [`${v} m`, t("queue")]} />
            <Area type="monotone" dataKey="queue_m" stroke={SERIES[0]} strokeWidth={2} fill={SERIES[0]} fillOpacity={0.2} isAnimationActive={false} /></ComposedChart></ResponsiveContainer></figure>
      )}
    </article>
  );
}

function TryForecast() {
  const { t } = useI18n();
  const [f, setF] = useState({ incident: "accident", severity: 2, lanes_total: 3, lanes_blocked: 2, queue_m: 1200, inflow_vph: 2400, outflow_vph: 1300, hour: 9, rain_mm: 0 });
  const run = useMutation({ mutationFn: async () => (await api.post<Forecast & { model: ModelInfo }>("/traffic/forecast", { ...f, speed_kmh: 14 })).data });
  const badLanes = f.lanes_blocked > f.lanes_total;
  const number = (key: keyof typeof f, label: StringKey, max: number, step = 1) => (
    <Field label={t(label)} error={key === "lanes_blocked" && badLanes ? t("lanes_error") : undefined}><input type="number" className="input" min={0} max={max} step={step} value={f[key]} onChange={(e) => setF({ ...f, [key]: Math.min(max, Math.max(0, +e.target.value)) })} /></Field>);
  const submit = (e: FormEvent) => { e.preventDefault(); if (!badLanes) run.mutate(); };
  const errors = run.data?.model.mean_absolute_error_min;
  return (
    <section className="panel p-4 sm:p-5"><h2 className="text-xl">{t("try_title")}</h2><p className="mb-4 max-w-[65ch] text-soft">{t("try_intro")}</p>
      <form onSubmit={submit} className="grid grid-cols-2 gap-3 md:grid-cols-4" noValidate>
        <Field label={t("what_happened")}><select className="input" value={f.incident} onChange={(e) => setF({ ...f, incident: e.target.value })}>{(["accident", "breakdown", "congestion", "construction", "bottleneck"] as const).map((k) => <option key={k} value={k}>{t(`k_${k}`)}</option>)}</select></Field>
        <Field label={t("severity")}><select className="input" value={f.severity} onChange={(e) => setF({ ...f, severity: +e.target.value })}>{([1, 2, 3] as const).map((n) => <option key={n} value={n}>{t(`sev_${n}`)}</option>)}</select></Field>
        {number("lanes_total", "lanes_total", 4)}{number("lanes_blocked", "lanes_blocked", 4)}{number("queue_m", "queue_metres", 10_000, 50)}{number("inflow_vph", "arriving_h", 8000, 50)}{number("outflow_vph", "leaving_h", 8000, 50)}{number("hour", "hour_day", 23)}
        <div className="col-span-2 md:col-span-4"><SubmitButton busy={run.isPending}>{t("estimate")}</SubmitButton></div>
      </form>
      {run.error && <div className="mt-3"><ErrorNote error={run.error} /></div>}
      {run.data && <div className="mt-4 border-t border-line pt-4" role="status"><p className="text-soft">{t("may_improve_in")}</p><RecoveryRange forecast={run.data} />
        <p className="mt-1 text-soft">{t("formula_says", { n: run.data.formula_min })} {t(run.data.method === "ml_synthetic" ? "method_ml" : "method_formula")}</p>
        {errors && <details className="mt-3"><summary className="link">{t("model_details")}</summary>
          <table className="mt-2 w-full max-w-md text-left text-sm"><caption className="mb-1 text-left text-soft">{t("model_caption", { n: run.data.model.rows.toLocaleString("en-IN") })}</caption><thead><tr className="border-b border-line"><th className="py-1.5 font-semibold">{t("model")}</th><th className="py-1.5 text-right font-semibold">{t("avg_error")}</th></tr></thead>
            <tbody>{Object.entries(errors).sort((a, b) => b[1] - a[1]).map(([k, v]) => <tr key={k} className="border-b border-line/60"><td className="py-1.5">{t(`m_${k}` as StringKey)}</td><td className="py-1.5 text-right">{v} min</td></tr>)}</tbody></table></details>}</div>}
    </section>
  );
}

export function Traffic() {
  const { t, pick } = useI18n();
  const { data, error, refetch } = useQuery({ queryKey: ["traffic"], queryFn: () => get<Overview>("/traffic/overview"), refetchInterval: 60_000 });
  const roads = useRoads().data ?? [];
  if (error) return <div className="page"><ErrorNote error={error} retry={refetch} /></div>;
  if (!data) return <Loading />;
  const hour = Number(new Date().toLocaleString("en-GB", { hour: "2-digit", timeZone: "Asia/Kolkata" }));
  const Car = CATEGORY_ICON.accident;
  const busiest = [...data.roads].sort((a, b) => b.level - a.level).slice(0, 5);
  return (
    <div className="page"><PageTitle title={t("nav_traffic")}>{t("traffic_intro")}</PageTitle>
      <div className="grid gap-6">
        <section><h2 className="mb-3 text-xl">{t("incidents_now")}</h2>
          {data.incidents.length ? <div className="grid gap-4 lg:grid-cols-2"><div className="grid content-start gap-4">{data.incidents.map((i) => <IncidentCard key={i.id} incident={i} />)}</div>
            <div className="h-72 overflow-hidden rounded-lg border border-line lg:h-full lg:min-h-80"><MapView fit={data.incidents.flatMap((i) => [[i.lat - 0.12, i.lon - 0.12], [i.lat + 0.12, i.lon + 0.12]] as [number, number][])}><RoadLayer roads={roads} faint />{data.incidents.map((i) => <Marker key={i.id} position={[i.lat, i.lon]} icon={pinIcon(<Car size={16} />, "#ff8f4a", 32, true)} title={t(`k_${i.kind}` as StringKey)} />)}</MapView></div></div>
            : <Empty>{t("no_incidents")}</Empty>}</section>
        <section className="panel p-4 sm:p-5"><h2 className="text-xl">{t("pattern_title")}</h2><p className="mb-3 max-w-[65ch] text-soft">{t("pattern_intro")}</p>
          <ul className="mb-2 flex flex-wrap gap-x-5 gap-y-1 text-sm">{data.pattern_roads.map((r, i) => <li key={r.road} className="flex items-center gap-2"><span className="h-0.5 w-5" style={{ background: SERIES[i] }} aria-hidden />{pick(r.from)} – {pick(r.to)}</li>)}</ul>
          <ResponsiveContainer width="100%" height={260}><LineChart data={data.pattern} margin={{ top: 16, right: 12, left: -18, bottom: 0 }}><CartesianGrid stroke={CHART.grid} vertical={false} />
            <XAxis dataKey="hour" ticks={[0, 3, 6, 9, 12, 15, 18, 21]} tickFormatter={(h) => `${h}:00`} tickLine={false} axisLine={{ stroke: CHART.grid }} /><YAxis domain={[0, 100]} tickLine={false} axisLine={false} />
            <Tooltip {...CHART.tooltip} labelFormatter={(h) => `${h}:00`} /><ReferenceLine x={hour} stroke="#a3b6d4" strokeDasharray="3 3" label={{ value: t("now"), position: "top", fill: "#a3b6d4", fontSize: 12 }} />
            {data.pattern_roads.map((r, i) => <Line key={r.road} name={`${pick(r.from)} – ${pick(r.to)}`} dataKey={r.road} stroke={SERIES[i]} strokeWidth={2} dot={false} isAnimationActive={false} />)}</LineChart></ResponsiveContainer>
          <h3 className="mt-5 mb-1">{t("busiest_now")}</h3><table className="w-full max-w-xl text-left"><tbody>{busiest.map((r) => <tr key={r.road} className="border-b border-line/60"><td className="py-2">{pick(r.from)} – {pick(r.to)}<span className="block text-sm text-soft">{r.name}</span></td><td className="w-14 py-2 text-right font-semibold">{r.level}</td></tr>)}</tbody></table></section>
        <TryForecast />
      </div>
    </div>
  );
}
