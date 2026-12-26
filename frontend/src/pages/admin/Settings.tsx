import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { CircleMarker, Polyline } from "react-leaflet";
import { MapView } from "../../components/MapView";
import { Empty, ErrorNote, Field, Loading, SubmitButton, Tag } from "../../components/ui";
import { useI18n, type StringKey } from "../../context/I18n";
import { api, get } from "../../lib/api";
import { dayClock } from "../../lib/format";
import type { GhatDetail, GhatSummary, Role, Text, VehicleType } from "../../lib/types";

interface AdminTurn { id: number; chainage_m: number; severity: "moderate" | "sharp" | "hairpin"; warn_m: number; source: string; is_active: boolean; lat: number; lon: number }
export function Bends() {
  const { t, pick } = useI18n();
  const queries = useQueryClient();
  const [slug, setSlug] = useState("charmadi");
  const [form, setForm] = useState({ km: "", severity: "sharp", warn_m: 200 });
  const [size, setSize] = useState(1000);
  const ghats = useQuery({ queryKey: ["ghats"], queryFn: () => get<GhatSummary[]>("/ghats") });
  const detail = useQuery({ queryKey: ["ghats", slug], queryFn: () => get<GhatDetail>(`/ghats/${slug}`) });
  const turns = useQuery({ queryKey: ["admin", "turns", slug], queryFn: () => get<AdminTurn[]>(`/admin/ghats/${slug}/turns`) });
  const reload = () => { void queries.invalidateQueries({ queryKey: ["admin", "turns"] }); void queries.invalidateQueries({ queryKey: ["ghats"] }); };
  const add = useMutation({ mutationFn: () => api.post(`/admin/ghats/${slug}/turns`, { chainage_m: +form.km * 1000, severity: form.severity, warn_m: form.warn_m }), onSuccess: () => { setForm({ ...form, km: "" }); reload(); } });
  const edit = useMutation({ mutationFn: ({ id, ...body }: { id: number; is_active?: boolean; severity?: string; warn_m?: number }) => api.patch(`/admin/turns/${id}`, body), onSuccess: reload });
  const resize = useMutation({ mutationFn: () => api.put(`/admin/ghats/${slug}/segments`, { size_m: size }), onSuccess: reload });
  return <div className="grid gap-5"><p className="max-w-[70ch] text-soft">{t("bends_intro")}</p>
    <div className="flex flex-wrap items-end gap-4"><Field label={t("ghat")}><select className="input" value={slug} onChange={(e) => setSlug(e.target.value)}>{ghats.data?.map((g) => <option key={g.slug} value={g.slug}>{pick(g.name)}</option>)}</select></Field><Field label={t("segment_length")}><select className="input" value={size} onChange={(e) => setSize(+e.target.value)}>{[250, 500, 1000, 2000].map((s) => <option key={s} value={s}>{s} m</option>)}</select></Field><button type="button" className="btn-quiet" onClick={() => resize.mutate()}>{t("apply")}</button>{resize.isSuccess && <span role="status" className="text-safe">{t("saved")}</span>}</div>
    <div className="grid gap-5 lg:grid-cols-2"><div className="h-80 overflow-hidden rounded-lg border border-line lg:h-[480px]"><MapView fit={detail.data?.line}>{detail.data && <Polyline positions={detail.data.line} pathOptions={{ color: "#5f86c4", weight: 5 }} />}{turns.data?.map((x) => <CircleMarker key={x.id} center={[x.lat, x.lon]} radius={6} pathOptions={{ color: "#0a1730", weight: 1, fillColor: x.is_active ? "#ff8f4a" : "#64748b", fillOpacity: 1 }} />)}</MapView></div>
      <div><form className="mb-4 grid grid-cols-3 items-end gap-3" onSubmit={(e: FormEvent) => { e.preventDefault(); add.mutate(); }}><Field label={t("at_km")}><input type="number" step="0.01" min={0} max={detail.data?.length_km} required className="input" value={form.km} onChange={(e) => setForm({ ...form, km: e.target.value })} /></Field><Field label={t("bend_type")}><select className="input" value={form.severity} onChange={(e) => setForm({ ...form, severity: e.target.value })}>{(["moderate", "sharp", "hairpin"] as const).map((s) => <option key={s} value={s}>{t(`turn_${s}`)}</option>)}</select></Field><SubmitButton busy={add.isPending}>{t("add_bend")}</SubmitButton></form>{(add.error || edit.error) && <ErrorNote error={add.error ?? edit.error} />}
        {!turns.data ? <Loading /> : <div className="max-h-96 overflow-y-auto"><table className="w-full text-left text-sm"><thead className="sticky top-0 bg-night"><tr className="border-b border-line"><th className="py-2">km</th><th>{t("bend_type")}</th><th>{t("warn_from")}</th><th className="text-right">{t("in_use")}</th></tr></thead><tbody>{turns.data.map((x) => <tr key={x.id} className="border-b border-line/60"><td className="py-1.5">{(x.chainage_m / 1000).toFixed(2)}</td><td>{t(`turn_${x.severity}`)}{x.source === "admin" && <span className="ml-1"><Tag>{t("edited")}</Tag></span>}</td><td><select aria-label={t("warn_from")} className="rounded border border-line bg-night px-1 py-1" value={x.warn_m} onChange={(e) => edit.mutate({ id: x.id, warn_m: +e.target.value })}>{[...new Set([100, 150, 200, 250, 300, 400, x.warn_m])].sort((a, b) => a - b).map((m) => <option key={m} value={m}>{m} m</option>)}</select></td><td className="text-right"><input type="checkbox" aria-label={`km ${(x.chainage_m / 1000).toFixed(2)}`} className="size-5 accent-sign" checked={x.is_active} onChange={(e) => edit.mutate({ id: x.id, is_active: e.target.checked })} /></td></tr>)}</tbody></table></div>}</div></div></div>;
}

interface AdminRule { id: number; road: string; vehicles: VehicleType[]; effect: string; start_time: string | null; end_time: string | null; months: number[] | null; text: Text; source_name: string; source_url: string | null; source_date: string | null; verification: string; last_checked: string | null; is_active: boolean }
export function Rules() {
  const { t, pick, locale } = useI18n();
  const queries = useQueryClient();
  const { data, error } = useQuery({ queryKey: ["admin", "rules"], queryFn: () => get<AdminRule[]>("/admin/rules") });
  const edit = useMutation({ mutationFn: ({ id, ...body }: { id: number; is_active?: boolean; checked_now?: boolean; verification?: string }) => api.patch(`/admin/rules/${id}`, body), onSuccess: () => { void queries.invalidateQueries({ queryKey: ["admin", "rules"] }); void queries.invalidateQueries({ queryKey: ["roads"] }); } });
  if (error) return <ErrorNote error={error} />;
  if (!data) return <Loading />;
  return <div><p className="mb-3 max-w-[70ch] text-soft">{t("rules_intro")}</p>{edit.error && <ErrorNote error={edit.error} />}{data.map((r) => <article key={r.id} className={`border-b border-line py-4 ${r.is_active ? "" : "opacity-60"}`}><h3 className="flex flex-wrap items-center gap-2">{r.road}<Tag color={r.effect === "closed" ? "#f5696d" : "#f5b13d"}>{t(r.effect === "closed" ? "closed" : "restricted")}</Tag>{r.start_time && <span className="text-soft">{r.start_time}–{r.end_time}</span>}</h3><p>{pick(r.text)}</p><p className="text-sm text-soft">{r.vehicles.map((v) => t(`v_${v}`)).join(", ")}. {t("source")}: {r.source_url ? <a className="link" href={r.source_url} target="_blank" rel="noreferrer">{r.source_name}</a> : r.source_name}{r.source_date && `, ${r.source_date}`}. {t(`verify_${r.verification as "official"}`)}{r.last_checked && ` ${t("last_checked", { at: dayClock(r.last_checked, locale) })}`}</p>
    <div className="mt-2 flex flex-wrap gap-2"><button type="button" className="btn-quiet" onClick={() => edit.mutate({ id: r.id, verification: "official", checked_now: true })}>{t("confirmed_office")}</button><button type="button" className="btn-quiet" onClick={() => edit.mutate({ id: r.id, is_active: !r.is_active })}>{t(r.is_active ? "switch_off" : "switch_on")}</button></div></article>)}</div>;
}

interface RiskConfig { strengths: Record<"traffic" | "weather" | "wildlife" | "restriction" | "ghat", number>; average_share: number; levels: { moderate: number; high: number } }
export function RiskWeights() {
  const { t } = useI18n();
  const saved = useQuery({ queryKey: ["risk-config"], queryFn: () => get<RiskConfig>("/routes/risk-config") });
  const [c, setC] = useState<RiskConfig | null>(null);
  useEffect(() => { if (saved.data) setC(saved.data); }, [saved.data]);
  const save = useMutation({ mutationFn: () => api.put("/admin/risk-config", c), onSuccess: () => saved.refetch() });
  if (!c) return <Loading />;
  const slider = (label: string, value: number, onChange: (v: number) => void, max = 100) => <label key={label} className="grid grid-cols-[9rem_1fr_3rem] items-center gap-3 py-2"><span>{label}</span><input type="range" className="h-8 accent-signlight" min={0} max={max} value={value} onChange={(e) => onChange(+e.target.value)} /><span className="text-right font-semibold">{value}</span></label>;
  return <form className="grid max-w-xl gap-4" onSubmit={(e: FormEvent) => { e.preventDefault(); save.mutate(); }}><p className="text-soft">{t("risk_intro")}</p><div>{(Object.keys(c.strengths) as (keyof RiskConfig["strengths"])[]).map((k) => slider(t(`part_${k}`), Math.round(c.strengths[k] * 100), (v) => setC({ ...c, strengths: { ...c.strengths, [k]: v / 100 } })))}</div><div className="border-t border-line pt-3">{slider(t("average_share"), Math.round(c.average_share * 100), (v) => setC({ ...c, average_share: v / 100 }))}{slider(t("moderate_from"), c.levels.moderate, (v) => setC({ ...c, levels: { ...c.levels, moderate: v } }), 98)}{slider(t("high_from"), c.levels.high, (v) => setC({ ...c, levels: { ...c.levels, high: v } }), 99)}</div>{save.error && <ErrorNote error={save.error} />}<div className="flex items-center gap-3"><SubmitButton busy={save.isPending}>{t("save")}</SubmitButton>{save.isSuccess && <span role="status" className="text-safe">{t("saved")}</span>}</div></form>;
}

const ROLES: Role[] = ["traveller", "vehicle_contributor", "verified_reporter", "fleet_operator", "administrator"];
export function Users() {
  const { t } = useI18n();
  const [q, setQ] = useState("");
  const { data, error, refetch } = useQuery({ queryKey: ["admin", "users", q], queryFn: () => get<{ total: number; items: { id: number; name: string; email: string; role: Role; is_active: boolean; is_demo: boolean }[] }>("/admin/users", { q }), placeholderData: (p) => p });
  const edit = useMutation({ mutationFn: async ({ id, role, is_active }: { id: number; role?: Role; is_active?: boolean }) => { await api.put(`/admin/users/${id}/${role ? "role" : "active"}`, role ? { role } : { is_active }); }, onSettled: () => refetch() });
  if (error) return <ErrorNote error={error} />;
  return <div className="grid gap-4"><div className="max-w-sm"><Field label={t("find_user")}><input type="search" className="input" value={q} maxLength={80} onChange={(e) => setQ(e.target.value)} /></Field></div>{edit.error && <ErrorNote error={edit.error} />}{!data ? <Loading /> : !data.items.length ? <Empty>{t("no_users")}</Empty> : <ul>{data.items.map((u) => <li key={u.id} className="flex flex-wrap items-center gap-3 border-b border-line py-3"><div className="min-w-52 flex-1"><p className="font-semibold">{u.name} {!u.is_active && <Tag color="#f5696d">{t("disabled")}</Tag>}</p><p className="text-sm break-all text-soft">{u.email}</p></div><select aria-label={`${t("role")}: ${u.name}`} className="input w-auto" value={u.role} onChange={(e) => edit.mutate({ id: u.id, role: e.target.value as Role })}>{ROLES.map((r) => <option key={r} value={r}>{t(`role_${r}`)}</option>)}</select><button type="button" className="btn-quiet" onClick={() => edit.mutate({ id: u.id, is_active: !u.is_active })}>{t(u.is_active ? "disable" : "enable")}</button></li>)}</ul>}</div>;
}

export function AuditLog() {
  const { t, locale } = useI18n();
  const { data, error } = useQuery({ queryKey: ["admin", "audit"], queryFn: () => get<{ id: number; at: string; who: string | null; action: string; target: string | null }[]>("/admin/audit") });
  if (error) return <ErrorNote error={error} />;
  if (!data) return <Loading />;
  return <div className="overflow-x-auto"><table className="w-full min-w-xl text-left"><thead><tr className="border-b border-line text-soft">{(["time", "who", "action", "target"] as StringKey[]).map((k) => <th key={k} className="py-2 pr-4 font-semibold">{t(k)}</th>)}</tr></thead><tbody>{data.map((a) => <tr key={a.id} className="border-b border-line/60"><td className="py-2 pr-4 whitespace-nowrap">{dayClock(a.at, locale)}</td><td className="pr-4">{a.who ?? t("system")}</td><td className="pr-4">{a.action}</td><td className="text-soft">{a.target}</td></tr>)}</tbody></table></div>;
}
