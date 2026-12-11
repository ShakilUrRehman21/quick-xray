"use client";

import { useRef, useState } from "react";
import { motion, useMotionValue, useSpring } from "motion/react";

interface PerspectiveCardProps {
  children: React.ReactNode;
  className?: string;
  spotlightColor?: string;
  onClick?: () => void;
  active?: boolean;
}

export function PerspectiveCard({
  children,
  className = "",
  spotlightColor = "rgba(255, 255, 255, 0.08)",
  onClick,
  active = false,
}: PerspectiveCardProps) {
  const cardRef = useRef<HTMLDivElement | null>(null);
  const [coords, setCoords] = useState({ x: 0, y: 0, visible: false });

  const rawRotateX = useMotionValue(0);
  const rawRotateY = useMotionValue(0);
  const rotateX = useSpring(rawRotateX, { stiffness: 280, damping: 26 });
  const rotateY = useSpring(rawRotateY, { stiffness: 280, damping: 26 });

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const el = cardRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    const px = x / rect.width - 0.5;
    const py = y / rect.height - 0.5;

    rawRotateX.set(-py * 7);
    rawRotateY.set(px * 7);
    setCoords({ x, y, visible: true });
  };

  const handleMouseLeave = () => {
    rawRotateX.set(0);
    rawRotateY.set(0);
    setCoords((prev) => ({ ...prev, visible: false }));
  };

  return (
    <div style={{ perspective: 1000 }} className="h-full">
      <motion.div
        ref={cardRef}
        onMouseMove={handleMouseMove}
        onMouseLeave={handleMouseLeave}
        onClick={onClick}
        style={{
          rotateX,
          rotateY,
          transformStyle: "preserve-3d",
        }}
        whileTap={onClick ? { scale: 0.99 } : undefined}
        className={`relative h-full overflow-hidden border transition-colors ${
          active
            ? "border-zinc-100 bg-[#12151f]"
            : "border-[#1e2230] bg-[#0c0e14] hover:border-[#343b52]"
        } ${onClick ? "cursor-pointer" : ""} ${className}`}
      >
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 transition-opacity duration-200"
          style={{
            opacity: coords.visible ? 1 : 0,
            background: `radial-gradient(280px circle at ${coords.x}px ${coords.y}px, ${spotlightColor}, transparent 75%)`,
          }}
        />
        <div className="relative z-10 h-full">{children}</div>
      </motion.div>
    </div>
  );
}
