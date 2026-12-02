import React, { useEffect, useRef } from "react";

// A conceptual drawing of two fields meeting. It carries no experiment data.
export function Field() {
  const ref = useRef(null);

  useEffect(() => {
    const canvas = ref.current;
    const draw = () => {
      const { width, height } = canvas.getBoundingClientRect();
      if (!width || !height) return;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, width, height);

      const scale = Math.min(width / 410, height / 174);
      ctx.translate(width * 0.54, height * 0.5);
      ctx.scale(scale, scale);
      ctx.rotate(-0.12);
      // Latitudes on two displaced shells pinch together at the centre.
      for (let lat = -21; lat <= 21; lat++) {
        const ang = lat * Math.PI / 46;
        ctx.beginPath();
        for (let i = 0; i <= 240; i++) {
          const t = (i / 240) * Math.PI * 2;
          const x = Math.cos(t) * 158 * Math.cos(ang);
          const envelope = 0.22 + 0.81 * Math.sin(Math.abs(x) / 158 * Math.PI);
          const y = (Math.sin(ang) * 68 + Math.sin(t) * Math.cos(ang) * 34) * envelope;
          if (!i) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.strokeStyle = lat < 0 ? "rgba(189,235,159,0.70)" : "rgba(154,208,153,0.62)";
        ctx.lineWidth = 0.95;
        ctx.stroke();
      }
      for (const x of [-158, 0, 158]) {
        ctx.beginPath();
        ctx.arc(x, 0, 2.8, 0, Math.PI * 2);
        ctx.fillStyle = "#e1f1c1";
        ctx.fill();
      }
    };
    const observer = new ResizeObserver(draw);
    observer.observe(canvas);
    draw();
    return () => observer.disconnect();
  }, []);

  return <canvas className="field" ref={ref} aria-hidden="true" />;
}
