export function TableSkeleton({ rows = 5, cols = 5 }: { rows?: number; cols?: number }) {
  return (
    <div className="space-y-2.5 p-4" aria-busy="true" aria-label="Cargando datos">
      {Array.from({ length: rows }).map((_, rIdx) => (
        <div key={rIdx} className="grid gap-3" style={{ gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))` }}>
          {Array.from({ length: cols }).map((__, cIdx) => (
            <div
              key={cIdx}
              className="h-4 animate-pulse rounded bg-slate-200/80 dark:bg-slate-800"
            />
          ))}
        </div>
      ))}
    </div>
  );
}

export function PanelSkeleton({ lines = 4 }: { lines?: number }) {
  return (
    <div className="space-y-3 p-5" aria-busy="true" aria-label="Cargando sección">
      <div className="h-5 w-48 animate-pulse rounded bg-slate-200 dark:bg-slate-800" />
      {Array.from({ length: lines }).map((_, idx) => (
        <div
          key={idx}
          className="h-4 animate-pulse rounded bg-slate-200/75 dark:bg-slate-800/80"
          style={{ width: `${88 - idx * 10}%` }}
        />
      ))}
    </div>
  );
}
