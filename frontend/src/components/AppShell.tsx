import { useQuery } from "@tanstack/react-query";
import { Bell, CloudSun, House, Info, LogIn, Map, Megaphone, Menu, Mountain, PawPrint, Route, ShieldCheck, Siren, TrafficCone, Truck, UserRound, Volume2, VolumeX, X, CalendarClock, type LucideIcon } from "lucide-react";
import { Suspense, useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../context/Auth";
import { useI18n, type StringKey } from "../context/I18n";
import { useLive } from "../context/Live";
import { api, get } from "../lib/api";
import { ago, SEVERITY_COLOR } from "../lib/format";
import type { Notice } from "../lib/types";
import { setVoice, voiceOn } from "../lib/voice";
import { AlertItem, CATEGORY_ICON, Empty, Loading, SimTag } from "./ui";

interface NavItem { to: string; key: StringKey; icon: LucideIcon }
const MAIN: NavItem[] = [
  { to: "/", key: "nav_home", icon: House }, { to: "/map", key: "nav_map", icon: Map }, { to: "/routes", key: "nav_routes", icon: Route },
  { to: "/ghats", key: "nav_ghats", icon: Mountain }, { to: "/wildlife", key: "nav_wildlife", icon: PawPrint },
  { to: "/traffic", key: "nav_traffic", icon: TrafficCone }, { to: "/weather", key: "nav_weather", icon: CloudSun },
  { to: "/planner", key: "nav_planner", icon: CalendarClock }, { to: "/reports", key: "nav_reports", icon: Megaphone },
];
const BOTTOM = ["/", "/routes", "/ghats", "/planner"];

function NavLinks({ items, onClick }: { items: NavItem[]; onClick?: () => void }) {
  const { t } = useI18n();
  return items.map(({ to, key, icon: Icon }) => (
    <NavLink key={to} to={to} end={to === "/"} onClick={onClick}
      className={({ isActive }) => `flex min-h-11 items-center gap-3 rounded-md px-3 font-semibold ${isActive ? "bg-sign text-white" : "text-soft hover:bg-raised hover:text-ink"}`}>
      <Icon className="size-5 shrink-0" aria-hidden />{t(key)}
    </NavLink>
  ));
}

export function LanguageSwitch() {
  const { lang, setLang } = useI18n();
  const { user, setUser } = useAuth();
  const next = lang === "en" ? "kn" : "en";
  const change = () => {
    setLang(next);
    if (user) api.patch("/users/me", { language: next }).then((r) => setUser(r.data)).catch(() => undefined);
  };
  return <button type="button" onClick={change} lang={next} className="min-h-10 rounded-md border border-line px-3 font-semibold hover:border-signlight">{next === "kn" ? "ಕನ್ನಡ" : "English"}</button>;
}

function Notifications() {
  const { t, pick } = useI18n();
  const [open, setOpen] = useState(false);
  const { data, refetch } = useQuery({ queryKey: ["notifications"], queryFn: () => get<{ unread: number; items: Notice[] }>("/notifications") });
  useEffect(() => {
    if (!open) return;
    const close = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("keydown", close);
    return () => document.removeEventListener("keydown", close);
  }, [open]);
  const readAll = async () => { await api.post("/notifications/read"); await refetch(); };
  return (
    <>
      <button type="button" onClick={() => setOpen(!open)} aria-expanded={open} aria-label={`${t("notifications")}${data?.unread ? `, ${data.unread}` : ""}`} className="relative grid size-10 place-items-center rounded-md hover:bg-raised">
        <Bell className="size-5" aria-hidden />
        {!!data?.unread && <span className="absolute top-0.5 right-0.5 min-w-4.5 rounded-full bg-danger px-1 text-center text-[11px] leading-4.5 font-bold text-night">{data.unread > 99 ? "99+" : data.unread}</span>}
      </button>
      {open && (
        <section aria-label={t("notifications")} className="panel fixed inset-x-3 top-16 z-[2000] flex max-h-[70vh] flex-col shadow-2xl sm:left-auto sm:w-96">
          <header className="flex items-center justify-between border-b border-line px-4 py-2"><h2 className="text-lg">{t("notifications")}</h2>
            <div className="flex items-center gap-3">{!!data?.unread && <button type="button" className="link" onClick={readAll}>{t("mark_read")}</button>}
              <button type="button" aria-label={t("close")} className="grid size-10 place-items-center" onClick={() => setOpen(false)}><X className="size-5" aria-hidden /></button></div></header>
          <div className="overflow-y-auto px-4">
            {data?.items.length ? data.items.map((n) => <div key={n.id} className={n.read ? "opacity-65" : ""}>
              <AlertItem category={n.category} severity={n.severity} title={pick(n.title)} body={pick(n.body)} simulated={n.is_simulated} footer={ago(n.created_at, t)} /></div>)
              : <div className="py-4"><Empty>{t("no_notifications")}</Empty></div>}
          </div>
        </section>
      )}
    </>
  );
}

function Toasts() {
  const { toasts, dismiss } = useLive();
  const { t, pick } = useI18n();
  return (
    <div aria-live="assertive" className="pointer-events-none fixed inset-x-3 top-16 z-[2100] flex flex-col gap-2 sm:left-auto sm:w-96">
      {toasts.map((n) => {
        const Icon = CATEGORY_ICON[n.category];
        return (
          <div key={n.id} className="pointer-events-auto flex gap-3 rounded-lg border-2 bg-panel p-3 shadow-2xl" style={{ borderColor: SEVERITY_COLOR[n.severity] }}>
            <Icon className="mt-0.5 size-6 shrink-0" style={{ color: SEVERITY_COLOR[n.severity] }} aria-hidden />
            <div className="min-w-0 flex-1"><p className="flex flex-wrap items-center gap-2 font-bold">{pick(n.title)}{n.is_simulated && <SimTag />}</p><p className="text-[15px]">{pick(n.body)}</p></div>
            <button type="button" aria-label={t("close")} className="grid size-9 shrink-0 place-items-center" onClick={() => dismiss(n.id)}><X className="size-5" aria-hidden /></button>
          </div>
        );
      })}
    </div>
  );
}

export function AppShell() {
  const { t } = useI18n();
  const { user } = useAuth();
  const { simulation, connected } = useLive();
  const { pathname } = useLocation();
  const [menu, setMenu] = useState(false);
  const [voice, setVoiceState] = useState(voiceOn);
  useEffect(() => { setMenu(false); window.scrollTo(0, 0); }, [pathname]);
  const extra: NavItem[] = [
    ...(user?.role === "administrator" ? [{ to: "/admin", key: "nav_admin", icon: ShieldCheck } as const] : []),
    ...(user?.role === "fleet_operator" ? [{ to: "/fleet", key: "nav_fleet", icon: Truck } as const] : []),
    { to: "/profile", key: "nav_profile", icon: UserRound },
    { to: "/about", key: "nav_about", icon: Info },
  ];
  const running = simulation && simulation.status !== "stopped";
  return (
    <div className="flex h-full flex-col lg:flex-row">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[3000] focus:bg-sign focus:p-2">{t("skip")}</a>
      <aside className="hidden w-56 shrink-0 flex-col border-r border-line bg-panel p-3 lg:flex">
        <Link to="/" className="mb-4 flex items-center gap-2.5 px-2 pt-1"><img src="/icon.svg" alt="" className="size-9" /><span className="text-xl font-extrabold">Navisense</span></Link>
        <nav aria-label={t("main_menu")} className="flex flex-1 flex-col gap-0.5 overflow-y-auto"><NavLinks items={MAIN} /><div className="my-2 border-t border-line" /><NavLinks items={extra} /></nav>
        <Link to="/emergency" className="btn-danger mt-3"><Siren className="size-5" aria-hidden />{t("nav_emergency")}</Link>
      </aside>

      <div className="flex min-h-0 min-w-0 flex-1 flex-col">
        <header className="z-[1500] flex h-14 shrink-0 items-center gap-1.5 border-b border-line bg-panel px-3 sm:px-4">
          <Link to="/" className="mr-auto flex items-center gap-2 lg:hidden"><img src="/icon.svg" alt="" className="size-8" /><span className="text-lg font-extrabold">Navisense</span></Link>
          <p className="mr-auto hidden text-soft lg:block">{t("tagline")}</p>
          {!connected && <span role="status" className="hidden text-sm text-caution sm:block">{t("reconnecting")}</span>}
          <button type="button" onClick={() => { setVoice(!voice); setVoiceState(!voice); }} aria-pressed={voice} aria-label={t("voice_alerts")} title={t("voice_alerts")} className="grid size-10 place-items-center rounded-md hover:bg-raised">
            {voice ? <Volume2 className="size-5" aria-hidden /> : <VolumeX className="size-5 text-soft" aria-hidden />}
          </button>
          {user && <Notifications />}
          <LanguageSwitch />
          {!user && <Link to="/login" className="btn-main min-h-10 px-3 py-1"><LogIn className="hidden size-4 sm:block" aria-hidden />{t("login")}</Link>}
        </header>
        {running && <p role="status" className="border-b border-[#d9a6e6]/50 bg-[#3a2350] px-3 py-1.5 text-center text-sm font-semibold text-[#f0d9f6]">{t(simulation.status === "paused" ? "sim_banner_paused" : "sim_banner")}</p>}
        <main id="main" tabIndex={-1} className="min-h-0 flex-1 overflow-y-auto outline-none"><Suspense fallback={<Loading />}><Outlet /></Suspense></main>
        <nav aria-label={t("main_menu")} className="grid shrink-0 grid-cols-6 border-t border-line bg-panel pb-[env(safe-area-inset-bottom)] lg:hidden">
          {MAIN.filter((i) => BOTTOM.includes(i.to)).map(({ to, key, icon: Icon }) => (
            <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => `flex min-h-14 flex-col items-center justify-center gap-0.5 px-0.5 text-center text-[11px] leading-tight font-semibold ${isActive ? "text-signlight" : "text-soft"}`}>
              <Icon className="size-5" aria-hidden />{t(key)}</NavLink>
          ))}
          <NavLink to="/emergency" className="flex min-h-14 flex-col items-center justify-center gap-0.5 bg-[#c9343b] text-[11px] font-bold text-white"><Siren className="size-5" aria-hidden />SOS</NavLink>
          <button type="button" onClick={() => setMenu(true)} aria-expanded={menu} className="flex min-h-14 flex-col items-center justify-center gap-0.5 text-[11px] font-semibold text-soft"><Menu className="size-5" aria-hidden />{t("more")}</button>
        </nav>
      </div>

      {menu && (
        <div className="fixed inset-0 z-[2500] bg-night/80 lg:hidden" onClick={() => setMenu(false)}>
          <div role="dialog" aria-label={t("main_menu")} className="absolute inset-x-0 bottom-0 max-h-[85vh] overflow-y-auto rounded-t-xl border-t border-line bg-panel p-4" onClick={(e) => e.stopPropagation()}>
            <div className="mb-2 flex justify-between"><h2 className="text-lg">{t("main_menu")}</h2><button type="button" aria-label={t("close")} className="grid size-10 place-items-center" onClick={() => setMenu(false)}><X className="size-5" aria-hidden /></button></div>
            <nav className="grid grid-cols-2 gap-1"><NavLinks items={[...MAIN, ...extra]} /></nav>
          </div>
        </div>
      )}
      <Toasts />
    </div>
  );
}
