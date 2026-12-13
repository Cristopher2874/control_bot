import type { ComponentType } from "react";
import type { Today } from "@/lib/api";

/** Lo que una tarjeta de Today recibe: el día, y cómo avisar que guardó algo. */
export interface TodayCardProps {
  today: Today;
  /** Cambia cada vez que algo se guarda: las tarjetas vuelven a pedir sus datos. */
  version: number;
  onSaved: () => void;
}

/** El contrato de un módulo en el front. Espejo de ``Module`` en Python. */
export interface FrontModule {
  name: string;
  label: string;
  /** Ruta de su página propia, en minúsculas (aparece en el menú). */
  path?: string;
  Page?: ComponentType;
  TodayCard?: ComponentType<TodayCardProps>;
}
