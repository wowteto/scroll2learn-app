"use client";

import { RefreshCw } from "lucide-react";
import { useRef, useState, type ReactNode } from "react";

export function PullToRefresh({
  onRefresh,
  children,
}: {
  onRefresh: () => Promise<void>;
  children: ReactNode;
}) {
  const startY = useRef(0);
  const pulling = useRef(false);
  const [distance, setDistance] = useState(0);
  const [refreshing, setRefreshing] = useState(false);

  return (
    <div
      onTouchStart={(event) => {
        if (window.scrollY > 2) return;
        startY.current = event.touches[0].clientY;
        pulling.current = true;
      }}
      onTouchMove={(event) => {
        if (!pulling.current) return;
        const delta = event.touches[0].clientY - startY.current;
        if (delta > 0) setDistance(Math.min(96, delta * 0.55));
      }}
      onTouchEnd={async () => {
        if (!pulling.current) return;
        pulling.current = false;
        if (distance > 54 && !refreshing) {
          setRefreshing(true);
          try {
            await onRefresh();
          } finally {
            setRefreshing(false);
          }
        }
        setDistance(0);
      }}
    >
      <div
        className="flex items-center justify-center overflow-hidden text-xs text-muted transition-[height] duration-200"
        style={{ height: distance }}
      >
        {distance > 12 ? (
          <span className="flex items-center gap-2">
            <RefreshCw size={14} className={refreshing ? "animate-spin" : ""} />
            {distance > 54 ? "松手刷新" : "下拉刷新"}
          </span>
        ) : null}
      </div>
      {children}
    </div>
  );
}
