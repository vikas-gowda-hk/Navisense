import { PageTitle } from "../components/ui";
import { useI18n, type StringKey } from "../context/I18n";

export function About() {
  const { t } = useI18n();
  const rows: [StringKey, StringKey][] = [["about_roads", "about_roads_b"], ["about_rules", "about_rules_b"], ["about_weather", "about_weather_b"], ["about_traffic", "about_traffic_b"], ["about_ghat", "about_ghat_b"], ["about_wildlife", "about_wildlife_b"], ["about_score", "about_score_b"], ["about_sos", "about_sos_b"]];
  return <div className="page max-w-3xl"><PageTitle title={t("nav_about")}>{t("about_intro")}</PageTitle><dl>{rows.map(([a, b]) => <div key={a} className="border-t border-line py-4"><dt className="text-lg font-bold">{t(a)}</dt><dd className="max-w-[70ch] text-soft">{t(b)}</dd></div>)}</dl>
    <p className="mt-4 text-sm text-soft">Map data © OpenStreetMap contributors. Weather by Open-Meteo.com (CC BY 4.0). Karnataka outline: DataMeet (CC BY 4.0).</p></div>;
}
