import { BusFront, Car, Motorbike, Truck, type LucideProps } from "lucide-react";
import type { VehicleType } from "../lib/types";

const ICONS = { motorcycle: Motorbike, car: Car, bus: BusFront, truck: Truck };
export const VEHICLES: VehicleType[] = ["motorcycle", "car", "bus", "truck"];
export function VehicleIcon({ type, ...rest }: { type: VehicleType } & LucideProps) {
  const Icon = ICONS[type];
  return <Icon aria-hidden {...rest} />;
}
