import type { PostCover } from "@/lib/types";
import { cn } from "@/lib/utils";

const PATTERN_CLASS: Record<string, string> = {
  grid: "pattern-grid",
  dots: "pattern-dots",
  orbit: "pattern-orbit",
  waves: "pattern-waves",
  organic: "pattern-organic",
  rings: "pattern-rings",
};

export function Cover({
  cover,
  ratio = "aspect-[4/5]",
  large = false,
}: {
  cover: PostCover;
  ratio?: string;
  large?: boolean;
}) {
  const colors = cover.gradient && cover.gradient.length >= 2 ? cover.gradient : ["#6366F1", "#22D3EE"];
  return (
    <div
      className={cn("relative w-full overflow-hidden rounded-[14px]", ratio, large && "rounded-2xl")}
      style={{ background: `linear-gradient(135deg, ${colors[0]}, ${colors[1]})` }}
      aria-hidden
    >
      <div className={cn("absolute inset-0 opacity-70", PATTERN_CLASS[cover.pattern || "grid"] || "pattern-grid")} />
      <div className="absolute inset-0 bg-gradient-to-t from-black/35 via-transparent to-white/5" />
      <div className="absolute inset-0 flex items-center justify-center">
        <span
          className={cn(
            "drop-shadow-[0_6px_18px_rgba(0,0,0,.3)] transition-transform duration-500 group-hover:scale-110",
            large ? "text-6xl" : "text-5xl",
          )}
        >
          {cover.emoji || "📘"}
        </span>
      </div>
      <div className="absolute left-2.5 top-2.5 rounded-full bg-black/25 px-2 py-1 text-[10px] font-semibold text-white backdrop-blur">
        {cover.label || "AI 生成封面"}
      </div>
    </div>
  );
}
