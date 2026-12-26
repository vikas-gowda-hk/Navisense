import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type FormEvent, type ReactNode } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { ErrorNote, Field, SubmitButton } from "../components/ui";
import { useAuth } from "../context/Auth";
import { useI18n } from "../context/I18n";
import { api, get } from "../lib/api";
import type { Role, User } from "../lib/types";

type Session = { token: string; user: User };
const strong = (p: string) => p.length >= 8 && /[a-zA-Z]/.test(p) && /\d/.test(p);
/** Only paths inside this site, so a link cannot send people somewhere else after login. */
const safeNext = (next: string | null) => (next && /^\/(?![/\\])/.test(next) ? next : "/");

const Card = ({ title, children }: { title: string; children: ReactNode }) => <div className="mx-auto w-full max-w-md px-4 py-8"><h1 className="mb-5 text-3xl">{title}</h1>{children}</div>;

export function Login() {
  const { t } = useI18n();
  const { user, signIn } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const next = safeNext(params.get("next"));
  const [email, setEmail] = useState(""), [password, setPassword] = useState("");
  const demo = useQuery({ queryKey: ["demo"], queryFn: () => get<{ email: string; password: string; role: Role }[]>("/auth/demo-accounts"), staleTime: Infinity });
  const login = useMutation({ mutationFn: async (body: { email: string; password: string }) => (await api.post<Session>("/auth/login", body)).data, onSuccess: (s) => { signIn(s); navigate(next !== "/" ? next : s.user.role === "administrator" ? "/admin" : s.user.role === "fleet_operator" ? "/fleet" : "/"); } });
  if (user && !login.isPending && !login.isSuccess) return <Navigate to={next} replace />;
  return (
    <Card title={t("login")}>
      <form className="grid gap-4" onSubmit={(e: FormEvent) => { e.preventDefault(); login.mutate({ email, password }); }}>
        <Field label={t("email")}><input type="email" autoComplete="email" className="input" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
        <Field label={t("password")}><input type="password" autoComplete="current-password" className="input" required value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
        {login.error && <ErrorNote error={login.error} />}
        <SubmitButton busy={login.isPending}>{t("login")}</SubmitButton>
      </form>
      <p className="mt-4 flex flex-wrap justify-between gap-3"><Link className="link" to="/register">{t("create_account")}</Link><Link className="link" to="/forgot-password">{t("forgot")}</Link></p>
      {!!demo.data?.length && <section className="mt-8 border-t border-line pt-5"><h2 className="text-lg">{t("try_demo")}</h2><p className="mb-3 text-soft">{t("try_demo_body")}</p>
        <div className="grid gap-2">{demo.data.map((d) => <button key={d.email} type="button" className="btn-quiet justify-start" disabled={login.isPending} onClick={() => login.mutate({ email: d.email, password: d.password })}>{t("continue_as", { role: t(`role_${d.role}`) })}</button>)}</div></section>}
    </Card>
  );
}

export function Register() {
  const { t, lang } = useI18n();
  const { signIn } = useAuth();
  const navigate = useNavigate();
  const [f, setF] = useState({ name: "", email: "", password: "", role: "traveller" });
  const [tried, setTried] = useState(false);
  const join = useMutation({ mutationFn: async () => (await api.post<Session>("/auth/register", { ...f, language: lang })).data, onSuccess: (s) => { signIn(s); navigate("/"); } });
  const badName = f.name.trim().length < 2, badEmail = !/^\S+@\S+\.\S+$/.test(f.email), badPassword = !strong(f.password);
  return (
    <Card title={t("create_account")}>
      <form noValidate className="grid gap-4" onSubmit={(e: FormEvent) => { e.preventDefault(); setTried(true); if (!badName && !badEmail && !badPassword) join.mutate(); }}>
        <Field label={t("name")} error={tried && badName ? t("err_name") : undefined}><input className="input" autoComplete="name" value={f.name} maxLength={80} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
        <Field label={t("email")} error={tried && badEmail ? t("err_email") : undefined}><input type="email" className="input" autoComplete="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
        <Field label={t("password")} hint={t("password_hint")} error={tried && badPassword ? t("password_hint") : undefined}><input type="password" className="input" autoComplete="new-password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></Field>
        <fieldset className="grid gap-2"><legend className="mb-1 font-semibold">{t("i_want_to")}</legend>{(["traveller", "vehicle_contributor"] as const).map((r) => <label key={r} className="flex min-h-11 cursor-pointer items-center gap-3 rounded-md border border-line px-3 py-2"><input type="radio" name="role" className="size-4.5 accent-sign" checked={f.role === r} onChange={() => setF({ ...f, role: r })} />{t(`join_${r}`)}</label>)}</fieldset>
        {join.error && <ErrorNote error={join.error} />}
        <SubmitButton busy={join.isPending}>{t("create_account")}</SubmitButton>
      </form>
      <p className="mt-4">{t("have_account")} <Link className="link" to="/login">{t("login")}</Link></p>
    </Card>
  );
}

export function ForgotPassword() {
  const { t } = useI18n();
  const [email, setEmail] = useState("");
  const ask = useMutation({ mutationFn: async () => (await api.post<{ email_configured: boolean }>("/auth/forgot-password", { email })).data });
  return (
    <Card title={t("forgot")}>{ask.data ? <p role="status">{t(ask.data.email_configured ? "reset_sent" : "reset_no_email")}</p> : (
      <form className="grid gap-4" onSubmit={(e: FormEvent) => { e.preventDefault(); ask.mutate(); }}><Field label={t("email")}><input type="email" className="input" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>{ask.error && <ErrorNote error={ask.error} />}<SubmitButton busy={ask.isPending}>{t("send_link")}</SubmitButton></form>)}
      <p className="mt-4"><Link className="link" to="/login">{t("login")}</Link></p></Card>
  );
}

export function ResetPassword() {
  const { t } = useI18n();
  const [params] = useSearchParams();
  const [password, setPassword] = useState(""), [tried, setTried] = useState(false);
  const save = useMutation({ mutationFn: () => api.post("/auth/reset-password", { token: params.get("token"), password }) });
  if (!params.get("token")) return <Card title={t("new_password")}><p>{t("err_bad_reset_link")}</p><Link className="link" to="/forgot-password">{t("forgot")}</Link></Card>;
  return (
    <Card title={t("new_password")}>{save.isSuccess ? <p role="status">{t("password_changed")} <Link className="link" to="/login">{t("login")}</Link></p> : (
      <form noValidate className="grid gap-4" onSubmit={(e: FormEvent) => { e.preventDefault(); setTried(true); if (strong(password)) save.mutate(); }}><Field label={t("new_password")} hint={t("password_hint")} error={tried && !strong(password) ? t("password_hint") : undefined}><input type="password" autoComplete="new-password" className="input" value={password} onChange={(e) => setPassword(e.target.value)} /></Field>{save.error && <ErrorNote error={save.error} />}<SubmitButton busy={save.isPending}>{t("save")}</SubmitButton></form>)}</Card>
  );
}
