import type { SVGProps } from "react";

export type TurnosMedMarkVariant = "auto" | "on-dark" | "on-light" | "tile" | "mono";

// Audited 100/100 master paths — Concept C ("Custodia")
const SHIELD_LIGHT =
  "M 56 22 H 108 A 8 8 0 0 1 116 30 V 48 A 8 8 0 0 1 108 56 H 74 A 6 6 0 0 0 68 62 V 134 C 68 168 92 190 123 201 Q 128 203 133 201 C 164 190 188 168 188 134 A 8 8 0 0 1 196 126 H 214 A 8 8 0 0 1 222 134 C 222 182 186 216 134 234 Q 128 236.5 122 234 C 70 216 34 182 34 134 V 44 A 22 22 0 0 1 56 22 Z";
const CROSS_LIGHT =
  "M 165 30 A 8 8 0 0 1 173 22 H 187 A 8 8 0 0 1 195 30 V 49 H 214 A 8 8 0 0 1 222 57 V 71 A 8 8 0 0 1 214 79 H 195 V 98 A 8 8 0 0 1 187 106 H 173 A 8 8 0 0 1 165 98 V 79 H 146 A 8 8 0 0 1 138 71 V 57 A 8 8 0 0 1 146 49 H 165 Z";

// Optically thinned white-on-dark paths (counters irradiation on dark backgrounds)
const SHIELD_DARK =
  "M 57 23 H 107 A 8 8 0 0 1 115 31 V 47 A 8 8 0 0 1 107 55 H 73 A 6 6 0 0 0 67 61 V 134 C 67 169 91 191 123 202 Q 128 204 133 202 C 165 191 189 169 189 134 A 8 8 0 0 1 197 126 H 213 A 8 8 0 0 1 221 134 C 221 181 185 215 134 233 Q 128 235.5 122 233 C 71 215 35 181 35 134 V 45 A 22 22 0 0 1 57 23 Z";
const CROSS_DARK =
  "M 166 31 A 8 8 0 0 1 174 23 H 186 A 8 8 0 0 1 194 31 V 50 H 213 A 8 8 0 0 1 221 58 V 70 A 8 8 0 0 1 213 78 H 194 V 97 A 8 8 0 0 1 186 105 H 174 A 8 8 0 0 1 166 97 V 78 H 147 A 8 8 0 0 1 139 70 V 58 A 8 8 0 0 1 147 50 H 166 Z";

// Small-size optical cut (<= 28 px): bolder strokes for crisp pixel alignment
const SHIELD_SMALL =
  "M 54 20 H 110 A 8 8 0 0 1 118 28 V 50 A 8 8 0 0 1 110 58 H 74 A 6 6 0 0 0 68 64 V 134 C 68 166 91 188 123 199 Q 128 201 133 199 C 165 188 188 166 188 134 A 8 8 0 0 1 196 126 H 218 A 8 8 0 0 1 226 134 C 226 184 188 218 134 236 Q 128 238.5 122 236 C 68 218 30 184 30 134 V 44 A 24 24 0 0 1 54 20 Z";
const CROSS_SMALL =
  "M 166 28 A 8 8 0 0 1 174 20 H 192 A 8 8 0 0 1 200 28 V 46 H 218 A 8 8 0 0 1 226 54 V 72 A 8 8 0 0 1 218 80 H 200 V 98 A 8 8 0 0 1 192 106 H 174 A 8 8 0 0 1 166 98 V 80 H 148 A 8 8 0 0 1 140 72 V 54 A 8 8 0 0 1 148 46 H 166 Z";

export interface TurnosMedMarkProps extends Omit<SVGProps<SVGSVGElement>, "width" | "height"> {
  size?: number;
  variant?: TurnosMedMarkVariant;
  decorative?: boolean;
}

export function TurnosMedMark({
  size = 32,
  variant = "auto",
  decorative = false,
  className = "",
  ...rest
}: TurnosMedMarkProps) {
  const isSmall = size <= 28;
  const shieldPath = isSmall ? SHIELD_SMALL : variant === "on-dark" ? SHIELD_DARK : SHIELD_LIGHT;
  const crossPath = isSmall ? CROSS_SMALL : variant === "on-dark" ? CROSS_DARK : CROSS_LIGHT;

  const accessibilityProps = decorative
    ? { "aria-hidden": true as const }
    : { role: "img" as const, "aria-label": "TurnosMed" };

  if (variant === "tile") {
    return (
      <svg
        xmlns="http://www.w3.org/2000/svg"
        viewBox="0 0 256 256"
        width={size}
        height={size}
        className={`shrink-0 ${className}`.trim()}
        {...accessibilityProps}
        {...rest}
      >
        <rect width="256" height="256" rx="56" fill="#0F172A" />
        <g transform="translate(27.5 23.5) scale(0.785)">
          <path d={SHIELD_SMALL} fill="#FFFFFF" />
          <path d={CROSS_SMALL} fill="#2DD4BF" />
        </g>
      </svg>
    );
  }

  const shieldClass =
    variant === "auto"
      ? "fill-clinical-navy dark:fill-white"
      : variant === "on-dark"
        ? "fill-white"
        : variant === "on-light"
          ? "fill-clinical-navy"
          : "fill-current";

  const crossClass =
    variant === "auto"
      ? "fill-clinical-teal dark:fill-teal-400"
      : variant === "on-dark"
        ? "fill-teal-300"
        : variant === "on-light"
          ? "fill-clinical-teal"
          : "fill-current";

  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 256 256"
      width={size}
      height={size}
      className={`shrink-0 ${className}`.trim()}
      {...accessibilityProps}
      {...rest}
    >
      <path d={shieldPath} className={shieldClass} />
      <path d={crossPath} className={crossClass} />
    </svg>
  );
}

export interface TurnosMedLogoProps {
  tone?: "on-dark" | "on-light" | "auto";
  size?: "sm" | "md" | "lg";
  subtitle?: string;
  className?: string;
}

const SIZE_MAP = {
  sm: { icon: 24, text: "text-sm", gap: "gap-2" },
  md: { icon: 30, text: "text-[15px]", gap: "gap-2.5" },
  lg: { icon: 38, text: "text-xl", gap: "gap-3" },
} as const;

export function TurnosMedLogo({
  tone = "on-dark",
  size = "md",
  subtitle,
  className = "",
}: TurnosMedLogoProps) {
  const cfg = SIZE_MAP[size];

  const primaryTextClass =
    tone === "on-dark"
      ? "text-white"
      : tone === "on-light"
        ? "text-clinical-navy"
        : "text-clinical-navy dark:text-white";

  const accentTextClass =
    tone === "on-dark"
      ? "text-teal-300"
      : tone === "on-light"
        ? "text-clinical-teal"
        : "text-clinical-teal dark:text-teal-300";

  const subtitleClass =
    tone === "on-dark"
      ? "text-slate-300"
      : tone === "on-light"
        ? "text-slate-500"
        : "text-slate-500 dark:text-slate-400";

  return (
    <span className={`inline-flex min-w-0 items-center ${cfg.gap} ${className}`.trim()}>
      <TurnosMedMark size={cfg.icon} variant={tone} decorative />
      <span className={`truncate tracking-tight leading-none ${cfg.text}`}>
        <span className={`font-bold ${primaryTextClass}`}>Turnos</span>
        <span className={`font-semibold ${accentTextClass}`}>Med</span>
        {subtitle && (
          <span className={`hidden font-medium sm:inline ${subtitleClass}`}> · {subtitle}</span>
        )}
      </span>
    </span>
  );
}
