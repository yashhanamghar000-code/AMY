import { useEffect, useRef } from "react";

import { spriteFor } from "../engine/sprites";

/** AMY's head-and-shoulders, cut from the same sprite as the scene. */
export function PixelAvatar({ size = 40 }: { size?: number }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    const sprite = spriteFor({ view: "front", arms: "down", eyes: "center", step: -1, bob: 0, seated: false });
    if (!canvas || !ctx || !sprite) return;
    ctx.imageSmoothingEnabled = false;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    // crop the top 16 rows (head + shoulders), centred
    ctx.drawImage(sprite, 2, 1, 16, 16, 0, 0, canvas.width, canvas.height);
  }, []);
  return <canvas ref={ref} className="pixel-avatar" width={size} height={size} aria-hidden="true" />;
}
