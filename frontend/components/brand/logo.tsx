import { cn } from "@/lib/utils";

export function LogoMark({ className, size = 34 }: { className?: string; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
      className={cn("shrink-0", className)}
      aria-hidden
    >
      <rect x="8" y="11" width="22" height="26" rx="7" transform="rotate(-9 8 11)" fill="var(--primary)" opacity="0.35" />
      <rect x="12" y="8" width="22" height="26" rx="7" transform="rotate(6 12 8)" fill="var(--primary)" />
      <path d="M18 20.5h10M18 25h7" stroke="var(--primary-ink)" strokeWidth="2.4" strokeLinecap="round" />
      <path
        d="M32.5 9.5l1.2 3.1 3.1 1.2-3.1 1.2-1.2 3.1-1.2-3.1-3.1-1.2 3.1-1.2 1.2-3.1z"
        fill="var(--accent)"
      />
    </svg>
  );
}

export function Wordmark({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <LogoMark />
      <div className="leading-none">
        <div className="text-lg font-bold tracking-tight">刷学</div>
        {compact ? null : <div className="mt-1 text-[10px] font-medium uppercase tracking-[0.18em] text-muted">Scroll2Learn</div>}
      </div>
    </div>
  );
}
