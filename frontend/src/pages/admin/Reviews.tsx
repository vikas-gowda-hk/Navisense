import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Empty, ErrorNote, Loading, SimTag, Tag } from "../../components/ui";
import { useI18n, type StringKey } from "../../context/I18n";
import { api, get } from "../../lib/api";
import { ago, clock } from "../../lib/format";
import type { Emergency, RoadReport, WildlifeReport } from "../../lib/types";
import { EventCard } from "../EmergencyPage";
import { ReportItem } from "../Reports";
import { STATUS_COLOR } from "../Wildlife";

function useReview(kind: "wildlife" | "reports") {
  const queries = useQueryClient();
  return useMutation({ mutationFn: async ({ id, ...body }: { id: number; status: string; expires_in_minutes?: number; expires_in_hours?: number }) => (await api.post<{ travellers_notified: number }>(`/admin/${kind}/${id}/review`, body)).data, onSuccess: () => queries.invalidateQueries({ predicate: (q) => ["admin", "wildlife", "reports", "dashboard"].includes(String(q.queryKey[0])) }) });
}
function ViewSwitch({ all, onChange }: { all: boolean; onChange: (all: boolean) => void }) {
  const { t } = useI18n();
  return <label className="mb-3 flex min-h-11 w-fit cursor-pointer items-center gap-3"><input type="checkbox" className="size-5 accent-sign" checked={all} onChange={(e) => onChange(e.target.checked)} />{t("show_all")}</label>;
}
function Told({ n }: { n?: number }) {
  const { t } = useI18n();
  return n === undefined ? null : <p role="status" className="mb-3 rounded-md border border-safe p-3">{t("travellers_told", { n })}</p>;
}

export function WildlifeReview() {
  const { t, pick, locale } = useI18n();
  const [all, setAll] = useState(false);
  const { data, error } = useQuery({ queryKey: ["admin", "wildlife", all], queryFn: () => get<WildlifeReport[]>("/admin/wildlife", { view: all ? "all" : "waiting" }) });
  const review = useReview("wildlife");
  if (error) return <ErrorNote error={error} />;
  if (!data) return <Loading />;
  return <div><ViewSwitch all={all} onChange={setAll} /><Told n={review.data?.travellers_notified} />{review.error && <ErrorNote error={review.error} />}{!data.length && <Empty>{t("nothing_waiting")}</Empty>}
    {data.map((r) => <article key={r.id} className="border-b border-line py-4"><h3 className="flex flex-wrap items-center gap-2 text-lg"><span className="first-letter:uppercase">{pick(r.animal)}</span><Tag color={STATUS_COLOR[r.status]}>{t(`ws_${r.status}`)}</Tag>{r.is_sensitive && <Tag>{t("sensitive")}</Tag>}{r.is_simulated && <SimTag />}</h3>
      <p className="text-soft">{r.place ? pick(r.place) : t("away_from_roads")}. {t(`role_${r.reporter_type as "traveller"}`)}. {t("trust_n", { n: Math.round(r.confidence * 100) })}. {t("alert_until", { time: clock(r.expires_at, locale) })}.</p>{r.note && <p>{r.note}</p>}
      <p className="text-sm"><a className="link" target="_blank" rel="noreferrer" href={`https://www.openstreetmap.org/?mlat=${r.lat}&mlon=${r.lon}#map=15/${r.lat}/${r.lon}`}>{t("exact_place")}</a></p>
      <div className="mt-2 flex flex-wrap gap-2">{r.status !== "verified" && <button type="button" className="btn-main" onClick={() => review.mutate({ id: r.id, status: "verified" })}>{t("verify")}</button>}{r.status === "verified" && <button type="button" className="btn-quiet" onClick={() => review.mutate({ id: r.id, status: "verified", expires_in_minutes: 60 })}>{t("keep_hour")}</button>}{r.status === "unverified" && <button type="button" className="btn-quiet" onClick={() => review.mutate({ id: r.id, status: "under_review" })}>{t("ws_under_review")}</button>}{r.status !== "rejected" && r.status !== "expired" && <><button type="button" className="btn-quiet" onClick={() => review.mutate({ id: r.id, status: "rejected" })}>{t("reject")}</button><button type="button" className="btn-quiet" onClick={() => review.mutate({ id: r.id, status: "expired" })}>{t("end_alert")}</button></>}</div></article>)}</div>;
}

export function RoadReview() {
  const { t, locale } = useI18n();
  const [all, setAll] = useState(false);
  const [hours, setHours] = useState<Record<number, string>>({});
  const { data, error } = useQuery({ queryKey: ["admin", "reports", all], queryFn: () => get<RoadReport[]>("/admin/reports", { view: all ? "all" : "waiting" }) });
  const review = useReview("reports");
  if (error) return <ErrorNote error={error} />;
  if (!data) return <Loading />;
  return <div><ViewSwitch all={all} onChange={setAll} /><Told n={review.data?.travellers_notified} />{review.error && <ErrorNote error={review.error} />}{!data.length && <Empty>{t("nothing_waiting")}</Empty>}
    {data.map((r) => <div key={r.id} className="border-b border-line pb-4"><ReportItem report={r} showStatus /><p className="mb-2 text-sm text-soft">#{r.id}. {r.reporter}. {t("alert_until", { time: clock(r.expires_at, locale) })}</p>
      <div className="flex flex-wrap items-center gap-2">{r.status === "pending" && <><select aria-label={t("valid_for")} className="input w-auto" value={hours[r.id] ?? ""} onChange={(e) => setHours({ ...hours, [r.id]: e.target.value })}><option value="">{t("usual_time")}</option>{[2, 6, 24, 72, 168].map((h) => <option key={h} value={h}>{t("hours_n", { n: h })}</option>)}</select><button type="button" className="btn-main" onClick={() => review.mutate({ id: r.id, status: "approved", ...(hours[r.id] ? { expires_in_hours: +hours[r.id] } : {}) })}>{t("approve")}</button><button type="button" className="btn-quiet" onClick={() => review.mutate({ id: r.id, status: "rejected" })}>{t("reject")}</button></>}{r.status === "approved" && <button type="button" className="btn-quiet" onClick={() => review.mutate({ id: r.id, status: "resolved" })}>{t("mark_resolved")}</button>}</div></div>)}</div>;
}

export function Emergencies() {
  const { t } = useI18n();
  const queries = useQueryClient();
  const { data, error } = useQuery({ queryKey: ["admin", "emergencies"], queryFn: () => get<Emergency[]>("/admin/emergencies") });
  const history = useQuery({ queryKey: ["admin", "reviews"], queryFn: () => get<{ type: string; report_id: number; from: string; to: string; by: string | null; at: string }[]>("/admin/reviews") });
  const close = useMutation({ mutationFn: ({ id, status }: { id: number; status: string }) => api.post(`/emergency/events/${id}/close`, { status }), onSuccess: () => queries.invalidateQueries({ queryKey: ["admin"] }) });
  if (error) return <ErrorNote error={error} />;
  if (!data) return <Loading />;
  return <div className="grid gap-6">{data.length ? <div className="grid gap-3 md:grid-cols-2">{data.map((e) => <div key={e.id}><EventCard event={e} />{e.status === "active" && <button type="button" className="btn-quiet mt-2" onClick={() => close.mutate({ id: e.id, status: "resolved" })}>{t("mark_resolved")}</button>}</div>)}</div> : <Empty>{t("no_emergencies")}</Empty>}
    {!!history.data?.length && <section><h2 className="mb-2 text-lg">{t("review_history")}</h2><ul>{history.data.slice(0, 15).map((h, i) => <li key={i} className="border-b border-line/60 py-2">{t(h.type === "wildlife" ? "nav_wildlife" : "nav_reports")} #{h.report_id}: {t(`${h.type === "wildlife" ? "ws" : "rs"}_${h.from}` as StringKey)} → {t(`${h.type === "wildlife" ? "ws" : "rs"}_${h.to}` as StringKey)} <span className="text-soft">{h.by}, {ago(h.at, t)}</span></li>)}</ul></section>}</div>;
}
