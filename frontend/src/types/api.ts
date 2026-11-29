export interface DependencyHealth {
  status: "ok" | "degraded" | "unavailable";
  latency_ms: number;
  buckets?: Record<string, string>;
  error?: string;
}

export interface HealthResponse {
  service: string;
  version: string;
  environment: string;
  status: "ok" | "degraded";
  demo_mode: boolean;
  llm_provider: string;
  llm_model: string;
  timestamp: string;
  domains: string[];
  dependencies: {
    postgresql: DependencyHealth;
    object_storage: DependencyHealth;
  };
}
