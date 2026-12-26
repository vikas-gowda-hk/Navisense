import { useQuery } from "@tanstack/react-query";
import { useI18n } from "../context/I18n";
import { get } from "../lib/api";
import type { Place, Road, VehicleType } from "../lib/types";
import { VEHICLES, VehicleIcon } from "./VehicleIcon";

const HOUR = 3_600_000;
export const usePlaces = () => useQuery({ queryKey: ["places"], queryFn: () => get<Place[]>("/places"), staleTime: HOUR });
export const useRoads = () => useQuery({ queryKey: ["roads"], queryFn: () => get<Road[]>("/roads"), staleTime: HOUR });

export function PlaceSelect({ value, onChange, optional, ...rest }: { value: string; onChange: (slug: string) => void; optional?: boolean; id?: string }) {
  const { t, pick } = useI18n();
  const places = usePlaces().data?.filter((p) => p.selectable) ?? [];
  return (
    <select {...rest} className="input" value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">{optional ? t("no_stop") : t("choose_place")}</option>
      {[...places].sort((a, b) => pick(a.name).localeCompare(pick(b.name))).map((p) => <option key={p.slug} value={p.slug}>{pick(p.name)}</option>)}
    </select>
  );
}

export function VehiclePicker({ value, onChange }: { value: VehicleType; onChange: (v: VehicleType) => void }) {
  const { t } = useI18n();
  return (
    <fieldset>
      <legend className="mb-1 font-semibold">{t("vehicle")}</legend>
      <div className="grid grid-cols-4 gap-2">
        {VEHICLES.map((v) => (
          <label key={v} className={`flex min-h-16 cursor-pointer flex-col items-center justify-center gap-1 rounded-md border text-center text-xs font-semibold has-focus-visible:outline-3 has-focus-visible:outline-signlight sm:text-sm ${value === v ? "border-signlight bg-sign text-white" : "border-line bg-night text-soft hover:text-ink"}`}>
            <input type="radio" name="vehicle" className="sr-only" checked={value === v} onChange={() => onChange(v)} />
            <VehicleIcon type={v} className="size-6" />{t(`v_${v}`)}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
