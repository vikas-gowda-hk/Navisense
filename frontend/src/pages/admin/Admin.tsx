import { useQuery } from "@tanstack/react-query";
import { Navigate, useSearchParams } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ErrorNote, Loading, PageTitle, Tabs } from "../../components/ui";
import { useAuth } from "../../context/Auth";
import { useI18n, type StringKey } from "../../context/I18n";
import { get } from "../../lib/api";
import { SERIES } from "../../lib/format";
import { CHART } from "../../lib/chart";
import { Emergencies, RoadReview, WildlifeReview } from "./Reviews";
import { AuditLog, Bends, RiskWeights, Rules, Users } from "./Settings";
import { Simulation } from "./Simulation";

interface OverviewData { users: number; vehicles: number; live_vehicles: number; trips: number; wildlife_waiting: number; reports_waiting: number; active_incidents: number; active_emergencies: number; reports_per_day: { day: string; wildlife: number; road: number }[]; by_category: { category: string; count: number }[] }
const TABS = ["overview", "simulation", "wildlife", "reports", "emergencies", "bends", "rules", "risk", "users", "audit"] as const;
type Tab = (typeof TABS)[number];

export function Admin() {
  const { t } = useI18n();
  const { user, loading } = useAuth();
  const [params, setParams] = useSearchParams();
  const isAdmin = user?.role === "administrator";
  const overview = useQuery({ queryKey: ["admin", "overview"], queryFn: () => get<OverviewData>("/admin/overview"), enabled: isAdmin, refetchInterval: 15_000 });
  if (loading) return <Loading />;
  if (!isAdmin) return <Navigate to="/login?next=/admin" replace />;
  const tab: Tab = TABS.find((x) => x === params.get("tab")) ?? "overview";
  const o = overview.data;
  const counts: Partial<Record<Tab, number>> = { wildlife: o?.wildlife_waiting, reports: o?.reports_waiting, emergencies: o?.active_emergencies };
  return (
    <div className="page"><PageTitle title={t("nav_admin")} />
      <Tabs label={t("nav_admin")} value={tab} onChange={(id) => setParams({ tab: id })} tabs={TABS.map((id) => ({ id, label: t(`adm_${id}`), count: counts[id] }))} />
      {tab === "overview" && (overview.error ? <ErrorNote error={overview.error} retry={overview.refetch} /> : !o ? <Loading /> : <Overview data={o} />)}
      {tab === "simulation" && <Simulation />}{tab === "wildlife" && <WildlifeReview />}{tab === "reports" && <RoadReview />}{tab === "emergencies" && <Emergencies />}
      {tab === "bends" && <Bends />}{tab === "rules" && <Rules />}{tab === "risk" && <RiskWeights />}{tab === "users" && <Users />}{tab === "audit" && <AuditLog />}
    </div>
  );
}

function Overview({ data }: { data: OverviewData }) {
  const { t, locale } = useI18n();
  const stats: [StringKey, number][] = [["live_vehicles", data.live_vehicles], ["incidents_now", data.active_incidents], ["wildlife_waiting", data.wildlife_waiting], ["reports_waiting", data.reports_waiting], ["active_emergencies", data.active_emergencies], ["users", data.users], ["my_vehicles", data.vehicles], ["trips_saved", data.trips]];
  const days = data.reports_per_day.map((d) => ({ ...d, label: new Date(`${d.day}T00:00:00`).toLocaleDateString(`${locale}-u-nu-latn`, { day: "numeric", month: "short" }) }));
  return (
    <div className="grid gap-7"><dl className="grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-4">{stats.map(([k, n]) => <div key={k} className="border-l-3 border-line pl-3"><dt className="text-soft">{t(k)}</dt><dd className="text-3xl font-bold">{n}</dd></div>)}</dl>
      <figure className="panel p-4 sm:p-5"><figcaption className="mb-3"><h2 className="text-lg">{t("reports_14")}</h2><p className="mt-1 flex gap-5 text-sm text-soft"><span className="flex items-center gap-2"><span className="size-3 rounded-sm" style={{ background: SERIES[0] }} aria-hidden />{t("nav_reports")}</span><span className="flex items-center gap-2"><span className="size-3 rounded-sm" style={{ background: SERIES[1] }} aria-hidden />{t("nav_wildlife")}</span></p></figcaption>
        <ResponsiveContainer width="100%" height={220}><BarChart data={days} margin={{ left: -26, right: 4 }}><CartesianGrid stroke={CHART.grid} vertical={false} /><XAxis dataKey="label" tickLine={false} axisLine={{ stroke: CHART.grid }} interval="preserveStartEnd" /><YAxis allowDecimals={false} tickLine={false} axisLine={false} /><Tooltip {...CHART.tooltip} cursor={{ fill: "#264270", opacity: 0.4 }} />
          <Bar dataKey="road" name={t("nav_reports")} stackId="a" fill={SERIES[0]} stroke="#0f2040" strokeWidth={1} isAnimationActive={false} /><Bar dataKey="wildlife" name={t("nav_wildlife")} stackId="a" fill={SERIES[1]} stroke="#0f2040" strokeWidth={1} radius={[4, 4, 0, 0]} isAnimationActive={false} /></BarChart></ResponsiveContainer></figure></div>
  );
}
