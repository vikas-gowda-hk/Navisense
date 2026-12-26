import type { Translate } from "../context/I18n";
import type { Level, Severity } from "./types";

const IST = "Asia/Kolkata";
/** Latin digits in both languages: they match road signs and the numbers in alert texts. */
const tag = (locale: string) => `${locale}-u-nu-latn`;

export const clock = (iso: string, locale: string) =>
  new Date(iso).toLocaleTimeString(tag(locale), { hour: "numeric", minute: "2-digit", timeZone: IST });
export const dayClock = (iso: string, locale: string) =>
  new Date(iso).toLocaleString(tag(locale), { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit", timeZone: IST });

export function duration(minutes: number, t: Translate): string {
  const h = Math.floor(minutes / 60), m = Math.round(minutes % 60);
  return h ? t("dur_hm", { h, m }) : t("dur_m", { m });
}
export function ago(iso: string, t: Translate): string {
  const minutes = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60_000));
  if (minutes < 1) return t("just_now");
  if (minutes < 60) return t("min_ago", { n: minutes });
  return minutes < 1440 ? t("hours_ago", { n: Math.round(minutes / 60) }) : t("days_ago", { n: Math.round(minutes / 1440) });
}
/** Value for <input type="datetime-local"> in Indian time. */
export function istInput(date: Date): string {
  return new Date(date.getTime() + 330 * 60_000).toISOString().slice(0, 16);
}

export const LEVEL_COLOR: Record<Level, string> = { low: "#3cc783", moderate: "#f5b13d", high: "#f5696d" };
export const SEVERITY_COLOR: Record<Severity, string> = { info: "#7db0ff", caution: "#f5b13d", warning: "#ff8f4a", critical: "#f5696d" };
export const SERIES = ["#4C8DF6", "#D97A1E", "#1FA383", "#C060C8"]; // checked for colour-blind readers on the panel colour
