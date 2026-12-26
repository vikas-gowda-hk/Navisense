import { AlertTriangle, Ban, CarFront, CloudRain, Construction, LoaderCircle, Mountain, PawPrint, Siren, TrafficCone, type LucideIcon } from "lucide-react";
import { useId, type ButtonHTMLAttributes, type ReactElement, type ReactNode, cloneElement } from "react";
import { useI18n } from "../context/I18n";
import { errorText } from "../lib/api";
import { LEVEL_COLOR, SEVERITY_COLOR } from "../lib/format";
import type { Category, Level, Severity } from "../lib/types";

export const CATEGORY_ICON: Record<Category, LucideIcon> = {
  wildlife: PawPrint, ghat: Mountain, weather: CloudRain, traffic: TrafficCone, accident: CarFront, closure: Ban, emergency: Siren,
};
export const KIND_ICON: Record<string, LucideIcon> = { ...CATEGORY_ICON, construction: Construction };

export function Loading({ label }: { label?: string }) {
  const { t } = useI18n();
  return <p role="status" className="flex items-center gap-2 p-4 text-soft"><LoaderCircle className="size-5 animate-spin" aria-hidden />{label ?? t("loading")}</p>;
}

export function ErrorNote({ error, retry }: { error: unknown; retry?: () => void }) {
  const { t } = useI18n();
  return (
    <div role="alert" className="flex flex-wrap items-center gap-3 rounded-md border border-danger/60 bg-danger/10 p-3">
      <AlertTriangle className="size-5 shrink-0 text-danger" aria-hidden />
      <span className="min-w-0 flex-1">{errorText(error, t)}</span>
      {retry && <button type="button" className="btn-quiet" onClick={retry}>{t("try_again")}</button>}
    </div>
  );
}

export const Empty = ({ children }: { children: ReactNode }) => <p className="rounded-md border border-dashed border-line p-4 text-soft">{children}</p>;

export function Field({ label, hint, error, children }: { label: string; hint?: string; error?: string; children: ReactElement<Record<string, unknown>> }) {
  const id = useId();
  const note = error ? `${id}-error` : hint ? `${id}-hint` : undefined;
  return (
    <div>
      <label htmlFor={id} className="mb-1 block font-semibold">{label}</label>
      {cloneElement(children, { id, "aria-invalid": error ? true : undefined, "aria-describedby": note })}
      {error ? <p id={`${id}-error`} className="mt-1 text-sm text-danger">{error}</p>
        : hint && <p id={`${id}-hint`} className="mt-1 text-sm text-soft">{hint}</p>}
    </div>
  );
}

export function SubmitButton({ busy, children, className = "btn-main", ...rest }: { busy?: boolean } & ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button type="submit" {...rest} className={className} disabled={busy || rest.disabled}>{busy && <LoaderCircle className="size-4 animate-spin" aria-hidden />}{children}</button>;
}

/** Everything that did not really happen carries this label. */
export function SimTag() {
  const { t } = useI18n();
  return <span className="inline-block rounded-sm border border-[#d9a6e6] px-1.5 text-xs leading-5 font-semibold whitespace-nowrap text-[#e8c4f1]">{t("simulated")}</span>;
}
export const Tag = ({ children, color }: { children: ReactNode; color?: string }) =>
  <span className="inline-block rounded-sm border px-1.5 text-xs leading-5 font-semibold whitespace-nowrap" style={{ borderColor: color ?? "var(--color-line)", color: color ?? "var(--color-soft)" }}>{children}</span>;

export function LevelMark({ level }: { level: Level }) {
  const { t } = useI18n();
  return <span className="inline-flex items-center gap-1.5 font-semibold"><span className="size-2.5 rounded-full" style={{ background: LEVEL_COLOR[level] }} aria-hidden />{t(`level_${level}`)}</span>;
}

export function AlertItem({ category, severity, title, body, simulated, footer }: {
  category: Category; severity: Severity; title: string; body: string; simulated?: boolean; footer?: ReactNode;
}) {
  const Icon = CATEGORY_ICON[category];
  return (
    <article className="flex gap-3 border-b border-line py-3 last:border-0">
      <Icon className="mt-0.5 size-5 shrink-0" style={{ color: SEVERITY_COLOR[severity] }} aria-hidden />
      <div className="min-w-0">
        <h3 className="flex flex-wrap items-center gap-2 leading-snug">{title}{simulated && <SimTag />}</h3>
        <p className="mt-0.5 text-[15px] text-soft">{body}</p>
        {footer && <div className="mt-1 text-sm text-soft">{footer}</div>}
      </div>
    </article>
  );
}

export function PageTitle({ title, children }: { title: string; children?: ReactNode }) {
  return <header className="mb-5"><h1 className="text-2xl sm:text-3xl">{title}</h1>{children && <p className="mt-1 max-w-[68ch] text-soft">{children}</p>}</header>;
}

export function Tabs<T extends string>({ tabs, value, onChange, label }: { tabs: { id: T; label: string; count?: number }[]; value: T; onChange: (id: T) => void; label: string }) {
  return (
    <div role="tablist" aria-label={label} className="-mx-4 mb-5 flex gap-1 overflow-x-auto border-b border-line px-4 sm:mx-0 sm:px-0">
      {tabs.map((tab) => (
        <button key={tab.id} type="button" role="tab" aria-selected={value === tab.id} onClick={() => onChange(tab.id)}
          className={`min-h-11 border-b-3 px-3 font-semibold whitespace-nowrap ${value === tab.id ? "border-signlight text-ink" : "border-transparent text-soft hover:text-ink"}`}>
          {tab.label}{!!tab.count && <span className="ml-1.5 rounded-full bg-danger px-1.5 text-xs text-night">{tab.count}</span>}
        </button>
      ))}
    </div>
  );
}
