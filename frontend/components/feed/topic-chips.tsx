"use client";

import { cn } from "@/lib/utils";
import type { TopicCount } from "@/lib/types";

export function TopicChips({
  topics,
  active,
  onChange,
}: {
  topics: TopicCount[];
  active: string | null;
  onChange: (topic: string | null) => void;
}) {
  return (
    <div className="no-scrollbar -mx-4 flex gap-2 overflow-x-auto px-4 pb-1 sm:-mx-0 sm:px-0">
      <button
        type="button"
        onClick={() => onChange(null)}
        className={cn(
          "shrink-0 rounded-full border px-3.5 py-1.5 text-xs font-medium transition",
          active === null
            ? "border-primary bg-primary text-primary-ink"
            : "border-line bg-surface text-muted hover:text-ink",
        )}
      >
        全部
      </button>
      {topics.map((item) => (
        <button
          key={item.topic}
          type="button"
          onClick={() => onChange(item.topic)}
          className={cn(
            "shrink-0 rounded-full border px-3.5 py-1.5 text-xs font-medium transition",
            active === item.topic
              ? "border-primary bg-primary text-primary-ink"
              : "border-line bg-surface text-muted hover:text-ink",
          )}
        >
          {item.topic}
          <span className={cn("ml-1.5 text-[10px]", active === item.topic ? "opacity-80" : "opacity-60")}>
            {item.count}
          </span>
        </button>
      ))}
    </div>
  );
}
