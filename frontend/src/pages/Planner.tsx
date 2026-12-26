import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarClock, Check, MapPinned, Save } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { JourneyStrip } from "../components/JourneyStrip";
import { MapView } from "../components/MapView";
import { PlaceSelect, VehiclePicker } from "../components/pickers";
import { CATEGORY_ICON, Empty, ErrorNote, Field, Loading, PageTitle, SimTag, SubmitButton, Tabs, Tag } from "../components/ui";
import { useAuth } from "../context/Auth";
import { useI18n, type StringKey } from "../context/I18n";
import { api, get } from "../lib/api";
import { clock, dayClock, istInput, LEVEL_COLOR } from "../lib/format";
import { CHART } from "../lib/chart";
import type { Category, Plan, Preference, Segment, Trip, VehicleType } from "../lib/types";
import { RouteLines } from "./RouteAdvisor";

const SECTION_ICON: Record<string, typeof CalendarClock> = { ...CATEGORY_ICON, route: MapPinned, time: CalendarClock };

export function Planner() {
  const { t, pick, locale, lang } = useI18n();
  const { user } = useAuth();
  const queries = useQueryClient();
  const [params] = useSearchParams();
  const tomorrow = () => { const d = new Date(Date.now() + 86_400_000); d.setMinutes(0); return istInput(d).slice(0, 11) + "07:00"; };
  const [tab, setTab] = useState<"plan" | "trips">("plan");
  const [form, setForm] = useState({ origin: params.get("from") ?? "mysuru", destination: params.get("to") ?? "ooty", stops: [params.get("stop") ?? "", ""], vehicle: (params.get("vehicle") ?? "car") as VehicleType, preference: "balanced" as Preference, depart_at: params.get("at") ?? tomorrow() });
  const [active, setActive] = useState<Segment | null>(null);
  const set = (patch: Partial<typeof form>) => setForm((f) => ({ ...f, ...patch }));
  const body = (at = form.depart_at) => ({ ...form, depart_at: at, stops: form.stops.filter(Boolean) });
  const plan = useMutation({ mutationFn: async (at?: string) => (await api.post<Plan>("/planner/plan", body(at))).data, onSuccess: () => { save.reset(); setActive(null); } });
  const save = useMutation({ mutationFn: () => api.post("/trips", body()), onSuccess: () => queries.invalidateQueries({ queryKey: ["trips"] }) });
  const same = form.origin === form.destination;
  const submit = (e: FormEvent) => { e.preventDefault(); if (!same && form.origin && form.destination && form.depart_at) plan.mutate(undefined); };
  const p = plan.data;
  const useTime = (iso: string) => { const at = istInput(new Date(iso)); set({ depart_at: at }); plan.mutate(at); };
  return (
    <div className="page"><PageTitle title={t("nav_planner")}>{t("planner_intro")}</PageTitle>
      <Tabs label={t("nav_planner")} value={tab} onChange={setTab} tabs={[{ id: "plan", label: t("plan_trip") }, ...(user ? [{ id: "trips" as const, label: t("my_trips") }] : [])]} />
      {tab === "trips" ? <Trips /> : (
        <div className="grid items-start gap-6 lg:grid-cols-[340px_1fr]">
          <form onSubmit={submit} className="grid gap-4" noValidate>
            <Field label={t("from")}><PlaceSelect value={form.origin} onChange={(origin) => set({ origin })} /></Field>
            <Field label={t("to")} error={same ? t("err_same_place") : undefined}><PlaceSelect value={form.destination} onChange={(destination) => set({ destination })} /></Field>
            {form.stops.map((s, i) => (i === 0 || form.stops[0]) && <Field key={i} label={`${t("stop")} ${i + 1}`}><PlaceSelect optional value={s} onChange={(v) => set({ stops: form.stops.map((x, j) => (j === i ? v : x)) })} /></Field>)}
            <Field label={t("leave_at")}><input type="datetime-local" className="input" value={form.depart_at} onChange={(e) => set({ depart_at: e.target.value })} /></Field>
            <VehiclePicker value={form.vehicle} onChange={(vehicle) => set({ vehicle })} />
            <Field label={t("preference")}><select className="input" value={form.preference} onChange={(e) => set({ preference: e.target.value as Preference })}>{(["balanced", "safest", "fastest"] as const).map((x) => <option key={x} value={x}>{t(`pref_${x}`)}</option>)}</select></Field>
            <SubmitButton busy={plan.isPending} disabled={same}>{t("make_plan")}</SubmitButton>
            {plan.error && <ErrorNote error={plan.error} />}
          </form>
          {!p ? (plan.isPending ? <Loading label={t("checking_routes")} /> : <Empty>{t("planner_empty")}</Empty>) : (
            <article className="grid min-w-0 gap-6">
              <header className="flex flex-wrap items-center gap-3"><h2 className="text-2xl">{pick(p.names.origin)} – {pick(p.names.destination)}</h2>{p.route.includes_simulated && <SimTag />}
                <span className="flex-1" />{user ? <button type="button" className="btn-quiet" onClick={() => save.mutate()} disabled={save.isPending || save.isSuccess}>{save.isSuccess ? <Check className="size-4" aria-hidden /> : <Save className="size-4" aria-hidden />}{t(save.isSuccess ? "trip_saved" : "save_trip")}</button> : <Link className="link" to="/login?next=/planner">{t("login_to_save")}</Link>}</header>
              {save.error && <ErrorNote error={save.error} />}
              {save.isSuccess && <p role="status" className="text-soft">{t("trip_saved_hint")}</p>}
              {p.ai_summary && <div className="panel p-4"><p>{p.ai_summary}</p><p className="mt-2 text-sm text-soft">{t("ai_note")}</p></div>}
              <ul className="grid gap-3">{p.sections.map((s, i) => { const Icon = SECTION_ICON[s.kind] ?? MapPinned; return <li key={i} className="flex gap-3"><Icon className="mt-0.5 size-5 shrink-0 text-signlight" aria-hidden /><p className="max-w-[70ch]">{pick(s.text)}{s.kind === "time" && p.better_departure && <button type="button" className="link ml-2" onClick={() => useTime(p.better_departure!.depart_at)}>{t("use_this_time")}</button>}</p></li>; })}</ul>
              <div className="h-72 overflow-hidden rounded-lg border border-line"><MapView fit={p.route.segments.flatMap((s) => [s.line[0], s.line[s.line.length - 1]])}><RouteLines options={[p.route]} chosen={0} active={active} /></MapView></div>
              <JourneyStrip route={p.route} onHover={setActive} />
              <figure><figcaption className="mb-2"><span className="font-semibold">{t("departure_chart")}</span><span className="block text-sm text-soft">{t("departure_hint")}</span></figcaption>
                <ResponsiveContainer width="100%" height={190}><BarChart data={p.departures.map((d) => ({ ...d, time: clock(d.depart_at, locale) }))} margin={{ top: 6, right: 4, left: -22, bottom: 0 }} onClick={(s) => { const d = p.departures[Number(s?.activeTooltipIndex)]; if (d) useTime(d.depart_at); }}>
                  <CartesianGrid stroke={CHART.grid} vertical={false} /><XAxis dataKey="time" tickLine={false} axisLine={{ stroke: CHART.grid }} interval="preserveStartEnd" /><YAxis domain={[0, 100]} tickLine={false} axisLine={false} />
                  <Tooltip {...CHART.tooltip} cursor={{ fill: "#264270", opacity: 0.4 }} formatter={(v, _n, item) => [(item.payload as { blocked: boolean }).blocked ? t("closed_then") : String(v), t("risk")]} />
                  <Bar dataKey="risk" radius={[4, 4, 0, 0]} isAnimationActive={false}>{p.departures.map((d) => <Cell key={d.depart_at} fill={d.blocked ? "#5b3040" : "#4C8DF6"} stroke={d.chosen ? "#eaf1fb" : d.blocked ? "#f5696d" : "none"} strokeWidth={d.chosen ? 2.5 : 1} strokeDasharray={d.blocked && !d.chosen ? "4 3" : undefined} />)}</Bar></BarChart></ResponsiveContainer>
                <p className="mt-1 flex flex-wrap gap-x-5 text-sm text-soft"><span className="flex items-center gap-2"><span className="size-3 rounded-sm bg-[#4C8DF6]" aria-hidden />{t("open_then")}</span><span className="flex items-center gap-2"><span className="size-3 rounded-sm border border-dashed border-danger bg-[#5b3040]" aria-hidden />{t("closed_then")}</span><span className="flex items-center gap-2"><span className="size-3 rounded-sm border-2 border-ink" aria-hidden />{t("your_time")}</span></p></figure>
              <section><h3 className="mb-2 text-lg">{t("before_you_go")}</h3><ul className="grid gap-1">{p.checklist.map((c) => <li key={c.en}><label className="flex min-h-9 cursor-pointer items-start gap-3 pt-1"><input type="checkbox" className="mt-1 size-4.5 shrink-0 accent-sign" />{c[lang]}</label></li>)}</ul></section>
            </article>
          )}
        </div>
      )}
    </div>
  );
}

function Trips() {
  const { t, pick, locale } = useI18n();
  const queries = useQueryClient();
  const { data, error } = useQuery({ queryKey: ["trips"], queryFn: () => get<Trip[]>("/trips") });
  const [links, setLinks] = useState<Record<number, string>>({});
  const [copied, setCopied] = useState(0);
  const reload = () => queries.invalidateQueries({ queryKey: ["trips"] });
  const act = useMutation({ mutationFn: ({ id, what }: { id: number; what: string }) => (what === "delete" ? api.delete(`/trips/${id}`) : what === "unshare" ? api.delete(`/trips/${id}/share`) : api.post(`/trips/${id}/${what}`)), onSuccess: reload });
  const share = useMutation({
    mutationFn: async (id: number) => {
      const { data: s } = await api.put<{ token: string }>(`/trips/${id}/share`, { hours: 12 });
      navigator.geolocation?.getCurrentPosition((p) => void api.put(`/trips/${id}/location`, { lat: p.coords.latitude, lon: p.coords.longitude }).catch(() => undefined));
      return { id, url: `${location.origin}/shared/${s.token}` };
    }, onSuccess: ({ id, url }) => { setLinks((l) => ({ ...l, [id]: url })); void reload(); } });
  const copy = async (id: number) => { try { await navigator.clipboard.writeText(links[id]); setCopied(id); } catch { /* the link stays visible to copy by hand */ } };
  const update = (id: number) => navigator.geolocation?.getCurrentPosition((p) => void api.put(`/trips/${id}/location`, { lat: p.coords.latitude, lon: p.coords.longitude }));
  if (error) return <ErrorNote error={error} />;
  if (!data) return <Loading />;
  if (!data.length) return <Empty>{t("no_trips")}</Empty>;
  return (
    <ul className="grid gap-3">{(act.error || share.error) && <ErrorNote error={act.error ?? share.error} />}
      {data.map((trip) => (
        <li key={trip.id} className="panel p-4"><div className="flex flex-wrap items-center gap-3"><h2 className="text-lg">{pick(trip.names.origin)} – {pick(trip.names.destination)}</h2><Tag>{t(`trip_${trip.status}` as StringKey)}</Tag><span className="ml-auto flex items-center gap-2"><span className="size-2.5 rounded-full" style={{ background: LEVEL_COLOR[trip.risk >= 55 ? "high" : trip.risk >= 30 ? "moderate" : "low"] }} aria-hidden />{t("risk_n", { n: trip.risk })}</span></div>
          <p className="text-soft">{dayClock(trip.depart_at, locale)}, {trip.km} km, {t(`v_${trip.vehicle}`)}</p>
          <details className="mt-2"><summary className="link">{t("summary")}</summary><ul className="mt-2 grid gap-2">{trip.sections.map((s, i) => { const Icon = SECTION_ICON[s.kind as Category] ?? MapPinned; return <li key={i} className="flex gap-2"><Icon className="mt-0.5 size-4.5 shrink-0 text-signlight" aria-hidden />{pick(s.text)}</li>; })}</ul></details>
          <div className="mt-3 flex flex-wrap gap-2">
            {trip.status === "planned" && <button type="button" className="btn-main" onClick={() => act.mutate({ id: trip.id, what: "start" })}>{t("start_trip")}</button>}
            {trip.status === "active" && <button type="button" className="btn-main" onClick={() => act.mutate({ id: trip.id, what: "complete" })}>{t("finish_trip")}</button>}
            {(trip.status === "planned" || trip.status === "active") && !trip.shared && <button type="button" className="btn-quiet" onClick={() => share.mutate(trip.id)}>{t("share_trip")}</button>}
            {trip.shared && <><button type="button" className="btn-quiet" onClick={() => update(trip.id)}>{t("update_location")}</button><button type="button" className="btn-quiet" onClick={() => act.mutate({ id: trip.id, what: "unshare" })}>{t("stop_share")}</button></>}
            <button type="button" className="btn text-soft hover:text-danger" onClick={() => act.mutate({ id: trip.id, what: "delete" })}>{t("delete")}</button></div>
          {links[trip.id] && trip.shared && <div className="mt-3 flex flex-wrap items-center gap-2 rounded bg-night p-2.5"><code className="min-w-0 flex-1 text-sm break-all">{links[trip.id]}</code><button type="button" className="btn-quiet" onClick={() => copy(trip.id)}>{t(copied === trip.id ? "copied" : "copy_link")}</button><p className="w-full text-sm text-soft">{t("share_note")}</p></div>}
        </li>))}</ul>
  );
}
