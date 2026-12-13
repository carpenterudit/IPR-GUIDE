import { useEffect, useRef } from "react";

interface TrailPoint {
  x: number;
  y: number;
  time: number;
}

const MAX_TRAIL_AGE_MS = 380;
const MAX_POINTS = 32;

export function CursorGoldenTrail() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
      return;
    }

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const anyFinePointer = window.matchMedia("(any-pointer: fine)");
    const coarseOnly =
      window.matchMedia("(pointer: coarse)").matches && !anyFinePointer.matches;
    if (reducedMotion.matches || coarseOnly) {
      return;
    }

    const canvas = canvasRef.current;
    if (!canvas) return;

    let ctx: CanvasRenderingContext2D | null = null;
    try {
      ctx = canvas.getContext("2d");
    } catch {
      return;
    }
    if (!ctx) return;

    let dpr = Math.min(window.devicePixelRatio || 1, 2);
    let points: TrailPoint[] = [];
    let rafId: number | null = null;
    let isPointerInside = false;

    const resizeCanvas = () => {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      const w = window.innerWidth;
      const h = window.innerHeight;
      canvas.width = Math.floor(w * dpr);
      canvas.height = Math.floor(h * dpr);
      canvas.style.width = `${w}px`;
      canvas.style.height = `${h}px`;
      ctx?.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    resizeCanvas();

    const drawFrame = () => {
      rafId = null;
      if (!ctx) return;

      const now = performance.now();
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      ctx.clearRect(0, 0, vw, vh);

      points = points.filter((p) => now - p.time <= MAX_TRAIL_AGE_MS);
      if (points.length === 0) {
        return;
      }

      if (points.length >= 2) {
        ctx.save();
        ctx.lineCap = "round";
        ctx.lineJoin = "round";

        for (let i = 1; i < points.length; i += 1) {
          const prev = points[i - 1];
          const curr = points[i];
          const ageFactor = Math.max(0, 1 - (now - curr.time) / MAX_TRAIL_AGE_MS);
          const progress = i / (points.length - 1);
          const alpha = ageFactor * (0.3 + progress * 0.7);

          // Warm golden ambient glow along trail
          ctx.beginPath();
          ctx.moveTo(prev.x, prev.y);
          ctx.lineTo(curr.x, curr.y);
          ctx.strokeStyle = `rgba(218, 178, 96, ${alpha * 0.45})`;
          ctx.lineWidth = 6 * progress + 1.5;
          ctx.shadowBlur = 16;
          ctx.shadowColor = "rgba(248, 212, 128, 0.85)";
          ctx.stroke();

          // Bright pure-gold illuminated core line
          ctx.beginPath();
          ctx.moveTo(prev.x, prev.y);
          ctx.lineTo(curr.x, curr.y);
          ctx.strokeStyle = `rgba(255, 236, 174, ${Math.min(1, alpha * 1.05)})`;
          ctx.lineWidth = 2.4 * progress + 0.6;
          ctx.shadowBlur = 8;
          ctx.shadowColor = "rgba(255, 244, 200, 0.95)";
          ctx.stroke();
        }
        ctx.restore();
      }

      // Luminous golden spark anchored at the cursor tip
      if (isPointerInside && points.length > 0) {
        const head = points[points.length - 1];
        const headAge = Math.max(0, 1 - (now - head.time) / MAX_TRAIL_AGE_MS);
        if (headAge > 0.05) {
          ctx.save();
          const grad = ctx.createRadialGradient(head.x, head.y, 0, head.x, head.y, 16);
          grad.addColorStop(0, `rgba(255, 246, 214, ${headAge})`);
          grad.addColorStop(0.35, `rgba(232, 194, 112, ${headAge * 0.65})`);
          grad.addColorStop(1, "rgba(187, 164, 122, 0)");
          ctx.fillStyle = grad;
          ctx.beginPath();
          ctx.arc(head.x, head.y, 16, 0, Math.PI * 2);
          ctx.fill();
          ctx.restore();
        }
      }

      if (points.length > 0) {
        rafId = window.requestAnimationFrame(drawFrame);
      }
    };

    const scheduleFrame = () => {
      if (rafId === null) {
        rafId = window.requestAnimationFrame(drawFrame);
      }
    };

    const pushPoint = (x: number, y: number) => {
      isPointerInside = true;
      const now = performance.now();
      const last = points[points.length - 1];
      if (last) {
        const dx = x - last.x;
        const dy = y - last.y;
        if (dx * dx + dy * dy < 3 && now - last.time < 12) {
          return;
        }
      }
      points.push({ x, y, time: now });
      if (points.length > MAX_POINTS) {
        points.shift();
      }
      scheduleFrame();
    };

    const handlePointerMove = (event: PointerEvent) => {
      if (event.pointerType === "touch") return;
      pushPoint(event.clientX, event.clientY);
    };

    const handleMouseMove = (event: MouseEvent) => {
      pushPoint(event.clientX, event.clientY);
    };

    const handlePointerLeave = () => {
      isPointerInside = false;
    };

    const handlePreferenceChange = () => {
      if (reducedMotion.matches) {
        points = [];
        ctx?.clearRect(0, 0, window.innerWidth, window.innerHeight);
      }
    };

    window.addEventListener("pointermove", handlePointerMove, { passive: true });
    window.addEventListener("mousemove", handleMouseMove, { passive: true });
    document.addEventListener("mouseleave", handlePointerLeave);
    window.addEventListener("resize", resizeCanvas, { passive: true });
    reducedMotion.addEventListener("change", handlePreferenceChange);

    return () => {
      window.removeEventListener("pointermove", handlePointerMove);
      window.removeEventListener("mousemove", handleMouseMove);
      document.removeEventListener("mouseleave", handlePointerLeave);
      window.removeEventListener("resize", resizeCanvas);
      reducedMotion.removeEventListener("change", handlePreferenceChange);
      if (rafId !== null) {
        window.cancelAnimationFrame(rafId);
      }
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-[60]"
    />
  );
}
