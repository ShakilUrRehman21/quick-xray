"use client";

import { useEffect, useState } from "react";
import { animate } from "motion/react";

interface AnimatedNumberProps {
  value: number;
  formatter: (val: number) => string;
}

export function AnimatedNumber({ value, formatter }: AnimatedNumberProps) {
  const [display, setDisplay] = useState<number>(value);

  useEffect(() => {
    const controls = animate(display, value, {
      duration: 0.45,
      ease: [0.2, 0, 0, 1],
      onUpdate: (latest) => setDisplay(latest),
    });
    return () => controls.stop();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value]);

  return <>{formatter(display)}</>;
}
