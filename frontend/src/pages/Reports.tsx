import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Marker } from "react-leaflet";
import { Link } from "react-router-dom";
import { MapView, pinIcon, RoadLayer } from "../components/MapView";
import { useRoads } from "../components/pickers";
import { ReportLocation } from "../components/ReportLocation";
import { CATEGORY_ICON, Empty, ErrorNote, Field, Loading, PageTitle, SubmitButton, Tabs, Tag } from "../components/ui";
import { useAuth } from "../context/Auth";
import { useI18n, type StringKey } from "../context/I18n";
import { api, API_BASE, get } from "../lib/api";
import { ago } from "../lib/format";
import type { LatLon, RoadReport } from "../lib/types";

export const REPORT_KINDS = ["accident", "breakdown", "blockage", "closure", "diversion", "construction", "restriction", "hazard"] as const;
const COLOR: Record<string, string> = { approved: "#3cc783", pending: "#f5b13d" };

export function ReportItem({ report, showStatus }: { report: RoadReport; showStatus?: boolean }) {
  const { t } = useI18n();
  return (
    <article className="flex gap-3 border-b border-line py-3 last:border-0">
      {report.image && <a href={API_BASE + report.image} target="_blank" rel="noreferrer"><img src={API_BASE + report.image} alt={t("report_photo")} className="size-20 rounded object-cover" loading="lazy" /></a>}
      <div className="min-w-0"><h3 className="flex flex-wrap items-center gap-2">{t(`k_${report.category}` as StringKey)}{showStatus && <Tag color={COLOR[report.status]}>{t(`rs_${report.status}` as StringKey)}</Tag>}{report.duplicate_of && <Tag>{t("maybe_duplicate", { n: report.duplicate_of })}</Tag>}</h3>
        <p className="break-words">{report.description}</p><p className="text-sm text-soft">{report.road_name ? `${report.road_name}, km ${report.km}. ` : ""}{ago(report.created_at, t)}</p></div>
    </article>
  );
}

export function Reports() {
  const { t } = useI18n();
  const { user } = useAuth();
  const queries = useQueryClient();
  const roads = useRoads().data ?? [];
  const [tab, setTab] = useState<"list" | "report" | "mine">("list");
  const list = useQuery({ queryKey: ["reports"], queryFn: () => get<RoadReport[]>("/reports"), refetchInterval: 60_000 });
  const mine = useQuery({ queryKey: ["reports", "mine"], queryFn: () => get<RoadReport[]>("/reports/mine"), enabled: !!user && tab === "mine" });
  const [category, setCategory] = useState("accident");
  const [description, setDescription] = useState("");
  const [at, setAt] = useState<LatLon | null>(null);
  const [image, setImage] = useState<File | null>(null);
  const [tried, setTried] = useState(false);
  const tooBig = !!image && image.size > 5 * 1024 * 1024;
  const short = description.trim().length < 5;
  const send = useMutation({
    mutationFn: () => {
      const data = new FormData();
      data.set("category", category); data.set("description", description.trim()); data.set("lat", String(at![0])); data.set("lon", String(at![1]));
      if (image) data.set("image", image);
      return api.post<RoadReport>("/reports", data);
    }, onSuccess: () => { void queries.invalidateQueries({ queryKey: ["reports"] }); setDescription(""); setAt(null); setImage(null); setTried(false); } });
  const submit = (e: FormEvent) => { e.preventDefault(); setTried(true); if (at && !short && !tooBig) send.mutate(); };
  const Icon = CATEGORY_ICON.traffic;
  return (
    <div className="page"><PageTitle title={t("nav_reports")}>{t("reports_intro")}</PageTitle>
      <Tabs label={t("nav_reports")} value={tab} onChange={setTab} tabs={[{ id: "list", label: t("approved_reports") }, { id: "report", label: t("report_problem") }, ...(user ? [{ id: "mine" as const, label: t("my_reports") }] : [])]} />
      {tab === "list" && <div className="grid gap-5 lg:grid-cols-[1fr_360px]"><div className="h-[46vh] overflow-hidden rounded-lg border border-line lg:h-[60vh]"><MapView><RoadLayer roads={roads} faint />{list.data?.map((r) => <Marker key={r.id} position={[r.lat, r.lon]} title={t(`k_${r.category}` as StringKey)} icon={pinIcon(<Icon size={16} />, "#ff8f4a")} />)}</MapView></div>
        <div>{list.error ? <ErrorNote error={list.error} retry={list.refetch} /> : !list.data ? <Loading /> : list.data.length ? list.data.map((r) => <ReportItem key={r.id} report={r} />) : <Empty>{t("no_road_reports")}</Empty>}</div></div>}
      {tab === "report" && (!user ? <p><Link className="link" to="/login?next=/reports">{t("login")}</Link> {t("to_report")}</p> : (
        <form onSubmit={submit} className="grid max-w-xl gap-4" noValidate>
          <Field label={t("what_happened")}><select className="input" value={category} onChange={(e) => setCategory(e.target.value)}>{REPORT_KINDS.map((k) => <option key={k} value={k}>{t(`k_${k}`)}</option>)}</select></Field>
          <Field label={t("description")} error={tried && short ? t("err_too_short") : undefined}><textarea className="input" rows={3} maxLength={500} value={description} onChange={(e) => setDescription(e.target.value)} placeholder={t("description_example")} /></Field>
          <ReportLocation value={at} onChange={setAt} error={tried && !at} />
          <Field label={t("photo_optional")} hint={t("photo_hint")} error={tooBig ? t("err_image_too_large") : undefined}><input key={send.data?.data.id} type="file" accept="image/jpeg,image/png,image/webp" className="input file:mr-3 file:rounded file:border-0 file:bg-raised file:px-3 file:py-1 file:text-ink" onChange={(e) => setImage(e.target.files?.[0] ?? null)} /></Field>
          {send.error && <ErrorNote error={send.error} />}
          {send.isSuccess && <p role="status" className="rounded-md border border-safe p-3">{t("road_report_sent")}</p>}
          <SubmitButton busy={send.isPending}>{t("send_report")}</SubmitButton>
        </form>))}
      {tab === "mine" && (mine.error ? <ErrorNote error={mine.error} /> : !mine.data ? <Loading /> : mine.data.length ? mine.data.map((r) => <ReportItem key={r.id} report={r} showStatus />) : <Empty>{t("no_reports_yet")}</Empty>)}
    </div>
  );
}
