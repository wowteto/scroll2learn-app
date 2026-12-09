import { cn, hashHue } from "@/lib/utils";

interface AvatarProps {
  name: string;
  emoji?: string;
  seed?: string;
  size?: "sm" | "md" | "lg";
  isAi?: boolean;
  className?: string;
}

const sizes = {
  sm: "h-6 w-6 text-[11px]",
  md: "h-9 w-9 text-sm",
  lg: "h-14 w-14 text-xl",
};

export function Avatar({ name, emoji, seed, size = "md", isAi, className }: AvatarProps) {
  const hue = hashHue(seed || name);
  return (
    <span
      className={cn(
        "relative inline-flex shrink-0 items-center justify-center rounded-full font-semibold text-white ring-1 ring-black/10",
        sizes[size],
        className,
      )}
      style={{
        background: `linear-gradient(135deg, hsl(${hue} 72% 58%), hsl(${(hue + 48) % 360} 78% 46%))`,
      }}
      aria-label={name}
    >
      {emoji || name.slice(0, 1).toUpperCase()}
      {isAi ? (
        <span className="absolute -bottom-1 -right-1 rounded-full bg-surface px-1 text-[8px] font-bold text-primary ring-1 ring-line">
          AI
        </span>
      ) : null}
    </span>
  );
}
