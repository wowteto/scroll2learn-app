import { cn } from "@/lib/utils";

export function Progress({ value, className }: { value: number; className?: string }) {
  const safe = Math.max(0, Math.min(100, value));
  return (
    <div
      className={cn("h-2 w-full overflow-hidden rounded-full bg-surface-2", className)}
      role="progressbar"
      aria-valuenow={safe}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <div
        className="h-full rounded-full transition-[width] duration-500"
        style={{
          width: `${safe}%`,
          background:
            safe >= 80
              ? "linear-gradient(90deg, var(--success), color-mix(in srgb, var(--success) 55%, var(--primary)))"
              : safe >= 40
                ? "linear-gradient(90deg, var(--primary), var(--accent))"
                : "var(--primary)",
        }}
      />
    </div>
  );
}
