import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { MapView, RoadLayer } from "../components/MapView";
import { useRoads } from "../components/pickers";
import { ReportLocation } from "../components/ReportLocation";
import { Empty, ErrorNote, Field, Loading, PageTitle, SimTag, SubmitButton, Tabs, Tag } from "../components/ui";
import { useAuth } from "../context/Auth";
import { useI18n } from "../context/I18n";
import { api, get } from "../lib/api";
import { clock } from "../lib/format";
import type { LatLon, Species, WildlifeReport } from "../lib/types";
import { WildlifeStretches } from "./LiveMap";

export const STATUS_COLOR: Record<string, string> = { verified: "#f5696d", under_review: "#f5b13d", unverified: "#f5b13d", expired: "#8b98ad", rejected: "#8b98ad" };

export function WildlifeItem({ report }: { report: WildlifeReport }) {
  const { t, pick, locale } = useI18n();
  return (
    <article className="border-b border-line py-3 last:border-0">
      <h3 className="flex flex-wrap items-center gap-2"><span className="first-letter:uppercase">{pick(report.animal)}</span><Tag color={STATUS_COLOR[report.status]}>{t(`ws_${report.status}`)}</Tag>{report.is_simulated && <SimTag />}</h3>
      <p className="text-soft">{report.place ? pick(report.place) : t("away_from_roads")}</p>
      <p className="text-sm text-soft">{report.seen_minutes_ago ? t("seen_about", { n: report.seen_minutes_ago }) : t("seen_now")}. {t("alert_until", { time: clock(report.expires_at, locale) })}. {t("trust_n", { n: Math.round(report.confidence * 100) })}.</p>
    </article>
  );
}

export function Wildlife() {
  const { t, pick } = useI18n();
  const { user } = useAuth();
  const queries = useQueryClient();
  const [tab, setTab] = useState<"alerts" | "report" | "mine">("alerts");
  const alerts = useQuery({ queryKey: ["wildlife"], queryFn: () => get<WildlifeReport[]>("/wildlife"), refetchInterval: 60_000 });
  const mine = useQuery({ queryKey: ["wildlife", "mine"], queryFn: () => get<WildlifeReport[]>("/wildlife/mine"), enabled: !!user && tab === "mine" });
  const species = useQuery({ queryKey: ["species"], queryFn: () => get<Species[]>("/wildlife/species"), staleTime: 3_600_000 });
  const forests = (useRoads().data ?? []).filter((r) => r.forest);
  const [form, setForm] = useState({ species: "elephant", heading: "", note: "" });
  const [at, setAt] = useState<LatLon | null>(null);
  const [tried, setTried] = useState(false);
  const send = useMutation({
    mutationFn: () => api.post<WildlifeReport>("/wildlife", { species: form.species, lat: at![0], lon: at![1], ...(form.heading ? { heading: form.heading } : {}), ...(form.note.trim() ? { note: form.note } : {}) }),
    onSuccess: () => { void queries.invalidateQueries({ queryKey: ["wildlife"] }); setTried(false); setAt(null); setForm({ ...form, note: "" }); } });
  const submit = (e: FormEvent) => { e.preventDefault(); setTried(true); if (at) send.mutate(); };
  return (
    <div className="page">
      <PageTitle title={t("nav_wildlife")}>{t("wildlife_intro")}</PageTitle>
      <Tabs label={t("nav_wildlife")} value={tab} onChange={setTab} tabs={[{ id: "alerts", label: t("active_alerts") }, { id: "report", label: t("report_animal") }, ...(user ? [{ id: "mine" as const, label: t("my_reports") }] : [])]} />
      {tab === "alerts" && (
        <div className="grid gap-5 lg:grid-cols-[1fr_360px]">
          <div className="h-[46vh] overflow-hidden rounded-lg border border-line lg:h-[60vh]"><MapView fit={forests.filter((f) => f.forest === "bandipur" || f.forest === "nagarahole").flatMap((f) => [f.line[0], f.line[f.line.length - 1]])}><RoadLayer roads={forests} faint /><WildlifeStretches reports={alerts.data ?? []} /></MapView></div>
          <div>{alerts.error ? <ErrorNote error={alerts.error} retry={alerts.refetch} /> : !alerts.data ? <Loading /> : alerts.data.length ? alerts.data.map((r) => <WildlifeItem key={r.id} report={r} />) : <Empty>{t("no_wildlife")}</Empty>}
            <h2 className="mt-5 mb-1 text-lg">{t("wild_rules_title")}</h2><ul className="list-disc space-y-1 pl-5 text-soft"><li>{t("wild_rule_1")}</li><li>{t("wild_rule_2")}</li><li>{t("wild_rule_3")}</li><li>{t("wild_rule_4")}</li></ul>
            <p className="mt-3 text-sm text-soft">{t("wildlife_privacy")}</p></div>
        </div>
      )}
      {tab === "report" && (!user ? <p><Link className="link" to="/login?next=/wildlife">{t("login")}</Link> {t("to_report")}</p> : (
        <form onSubmit={submit} className="grid max-w-xl gap-4" noValidate>
          <p className="rounded-md border border-caution/60 bg-caution/10 p-3">{t("report_safely")}</p>
          <Field label={t("animal")}><select className="input" value={form.species} onChange={(e) => setForm({ ...form, species: e.target.value })}>{species.data?.map((s) => <option key={s.code} value={s.code}>{pick(s.name)}</option>)}</select></Field>
          <ReportLocation value={at} onChange={setAt} error={tried && !at} />
          <Field label={t("what_doing")}><select className="input" value={form.heading} onChange={(e) => setForm({ ...form, heading: e.target.value })}><option value="">{t("not_sure")}</option>{(["crossing", "along_road", "away", "standing"] as const).map((h) => <option key={h} value={h}>{t(`heading_${h}`)}</option>)}</select></Field>
          <Field label={t("note_optional")}><textarea className="input" rows={2} maxLength={300} value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} /></Field>
          {send.error && <ErrorNote error={send.error} />}
          {send.isSuccess && <p role="status" className="rounded-md border border-safe p-3">{t("report_sent")} {t(`ws_${send.data.data.status}`)}.</p>}
          <SubmitButton busy={send.isPending}>{t("send_report")}</SubmitButton>
        </form>
      ))}
      {tab === "mine" && (mine.error ? <ErrorNote error={mine.error} /> : !mine.data ? <Loading /> : mine.data.length ? mine.data.map((r) => <WildlifeItem key={r.id} report={r} />) : <Empty>{t("no_reports_yet")}</Empty>)}
    </div>
  );
}
