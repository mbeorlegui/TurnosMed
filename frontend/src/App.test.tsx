import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import App from "./App";
import * as api from "./lib/api";
import type { HealthResponse } from "./types/api";

const MOCK_HEALTH_OK: HealthResponse = {
  service: "TurnosMed",
  version: "0.1.0",
  environment: "test",
  status: "ok",
  demo_mode: true,
  llm_provider: "groq",
  llm_model: "llama-3.3-70b-versatile",
  timestamp: "2026-11-30T15:00:00Z",
  domains: ["security_admin", "scheduling_whatsapp", "clinical_hce"],
  dependencies: {
    postgresql: { status: "ok", latency_ms: 1.4 },
    object_storage: {
      status: "ok",
      latency_ms: 2.1,
      buckets: { attachments: "ok", backups: "ok" },
    },
  },
};

describe("TurnosMed App startup & health diagnostics", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    window.localStorage.clear();
    document.documentElement.classList.remove("dark");
  });

  it("renders operational health status, dependencies, and modular domains", async () => {
    vi.spyOn(api, "fetchHealth").mockResolvedValueOnce(MOCK_HEALTH_OK);

    render(<App />);

    expect(screen.getByText("TurnosMed")).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getAllByText("Operativo").length).toBeGreaterThanOrEqual(3);
    });

    expect(screen.getByText("security_admin")).toBeInTheDocument();
    expect(screen.getByText("scheduling_whatsapp")).toBeInTheDocument();
    expect(screen.getByText("clinical_hce")).toBeInTheDocument();
    expect(screen.getByText(/adjuntos: ok/i)).toBeInTheDocument();
  });

  it("displays accessible error alert when backend is unreachable and retries on click", async () => {
    const spy = vi
      .spyOn(api, "fetchHealth")
      .mockRejectedValueOnce(new Error("Fallo de red simulado"))
      .mockResolvedValueOnce(MOCK_HEALTH_OK);

    render(<App />);

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Backend inaccesible");
    expect(alert).toHaveTextContent("Fallo de red simulado");

    fireEvent.click(screen.getByRole("button", { name: /verificar estado/i }));

    await waitFor(() => {
      expect(screen.getByText("security_admin")).toBeInTheDocument();
    });
    expect(spy).toHaveBeenCalledTimes(2);
  });

  it("toggles dark mode and persists theme preference in localStorage", async () => {
    vi.spyOn(api, "fetchHealth").mockResolvedValueOnce(MOCK_HEALTH_OK);

    render(<App />);

    const toggleBtn = screen.getByRole("button", { name: /cambiar a modo nocturno/i });
    expect(toggleBtn).toHaveAttribute("aria-pressed", "false");
    expect(document.documentElement.classList.contains("dark")).toBe(false);

    fireEvent.click(toggleBtn);

    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(window.localStorage.getItem("turnosmed-theme")).toBe("dark");
    expect(screen.getByRole("button", { name: /cambiar a modo claro/i })).toHaveAttribute(
      "aria-pressed",
      "true"
    );
  });
});
