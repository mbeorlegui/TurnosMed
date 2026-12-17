import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { TurnosMedLogo, TurnosMedMark } from "./TurnosMedLogo";

describe("TurnosMedLogo & TurnosMedMark (Custodia)", () => {
  it("renders accessible standalone mark with role img and TurnosMed label", () => {
    render(<TurnosMedMark size={32} variant="on-light" />);
    const img = screen.getByRole("img", { name: "TurnosMed" });
    expect(img).toBeInTheDocument();
    expect(img).toHaveAttribute("width", "32");
  });

  it("renders horizontal lockup with brand text and optional subtitle", () => {
    render(<TurnosMedLogo tone="on-dark" size="md" subtitle="Reserva Online" />);
    expect(screen.getByText("Turnos")).toBeInTheDocument();
    expect(screen.getByText("Med")).toBeInTheDocument();
    expect(screen.getByText(/Reserva Online/)).toBeInTheDocument();
  });

  it("renders rounded tile variant for favicons and WhatsApp assistant avatar", () => {
    const { container } = render(<TurnosMedMark size={24} variant="tile" decorative />);
    const rect = container.querySelector("rect");
    expect(rect).not.toBeNull();
    expect(rect).toHaveAttribute("fill", "#0F172A");
  });
});
