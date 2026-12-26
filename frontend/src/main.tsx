import "@fontsource/overpass/latin-400.css";
import "@fontsource/overpass/latin-600.css";
import "@fontsource/overpass/latin-700.css";
import "@fontsource/overpass/latin-800.css";
import "@fontsource/noto-sans-kannada/kannada-400.css";
import "@fontsource/noto-sans-kannada/kannada-600.css";
import "@fontsource/noto-sans-kannada/kannada-700.css";
import "./index.css";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { isAxiosError } from "axios";
import { lazy, StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { AuthProvider } from "./context/Auth";
import { I18nProvider, useI18n } from "./context/I18n";
import { LiveProvider } from "./context/Live";
import { ForgotPassword, Login, Register, ResetPassword } from "./pages/Auth";
import { Home } from "./pages/Home";

// Heavy pages (charts, admin) are loaded only when someone opens them.
const LiveMap = lazy(() => import("./pages/LiveMap").then((m) => ({ default: m.LiveMap })));
const RouteAdvisor = lazy(() => import("./pages/RouteAdvisor").then((m) => ({ default: m.RouteAdvisor })));
const Ghats = lazy(() => import("./pages/Ghats").then((m) => ({ default: m.Ghats })));
const GhatPage = lazy(() => import("./pages/Ghats").then((m) => ({ default: m.GhatPage })));
const Drive = lazy(() => import("./pages/Drive").then((m) => ({ default: m.Drive })));
const Wildlife = lazy(() => import("./pages/Wildlife").then((m) => ({ default: m.Wildlife })));
const Traffic = lazy(() => import("./pages/Traffic").then((m) => ({ default: m.Traffic })));
const WeatherPage = lazy(() => import("./pages/WeatherPage").then((m) => ({ default: m.WeatherPage })));
const Planner = lazy(() => import("./pages/Planner").then((m) => ({ default: m.Planner })));
const Reports = lazy(() => import("./pages/Reports").then((m) => ({ default: m.Reports })));
const EmergencyPage = lazy(() => import("./pages/EmergencyPage").then((m) => ({ default: m.EmergencyPage })));
const Profile = lazy(() => import("./pages/Profile").then((m) => ({ default: m.Profile })));
const Fleet = lazy(() => import("./pages/Fleet").then((m) => ({ default: m.Fleet })));
const Admin = lazy(() => import("./pages/admin/Admin").then((m) => ({ default: m.Admin })));
const Shared = lazy(() => import("./pages/Shared").then((m) => ({ default: m.Shared })));
const About = lazy(() => import("./pages/About").then((m) => ({ default: m.About })));

const queries = new QueryClient({ defaultOptions: { queries: {
  staleTime: 5000, refetchOnWindowFocus: false,
  retry: (count, error) => count < 2 && !(isAxiosError(error) && error.response && error.response.status < 500) } } });

function NotFound() {
  const { t } = useI18n();
  return <div className="page"><h1 className="mb-2 text-2xl">{t("page_missing")}</h1><Link className="link" to="/">{t("nav_home")}</Link></div>;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode><I18nProvider><QueryClientProvider client={queries}><AuthProvider><LiveProvider><BrowserRouter><Routes><Route element={<AppShell />}>
    <Route index element={<Home />} /><Route path="map" element={<LiveMap />} /><Route path="routes" element={<RouteAdvisor />} />
    <Route path="ghats" element={<Ghats />} /><Route path="ghats/:slug" element={<GhatPage />} /><Route path="drive" element={<Drive />} />
    <Route path="wildlife" element={<Wildlife />} /><Route path="traffic" element={<Traffic />} /><Route path="weather" element={<WeatherPage />} />
    <Route path="planner" element={<Planner />} /><Route path="reports" element={<Reports />} /><Route path="emergency" element={<EmergencyPage />} />
    <Route path="profile" element={<Profile />} /><Route path="fleet" element={<Fleet />} /><Route path="admin" element={<Admin />} />
    <Route path="shared/:token" element={<Shared />} /><Route path="about" element={<About />} /><Route path="login" element={<Login />} />
    <Route path="register" element={<Register />} /><Route path="forgot-password" element={<ForgotPassword />} />
    <Route path="reset-password" element={<ResetPassword />} /><Route path="*" element={<NotFound />} />
  </Route></Routes></BrowserRouter></LiveProvider></AuthProvider></QueryClientProvider></I18nProvider></StrictMode>);

if ("serviceWorker" in navigator && import.meta.env.PROD) void navigator.serviceWorker.register("/sw.js");
