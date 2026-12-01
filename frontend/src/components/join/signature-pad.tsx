"use client";

import { useEffect, useRef } from "react";

const PAD_CLASS =
  "h-36 w-full touch-none rounded-[var(--radius-form)] border border-border bg-surface text-foreground";

export function SignaturePad({
  onChange,
  className = PAD_CLASS,
}: {
  onChange: (blob: Blob | null) => void;
  className?: string;
}) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const drawing = useRef(false);
  const moved = useRef(false);
  const size = useRef({ width: 1, height: 1, scale: 1 });

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const scale = window.devicePixelRatio || 1;
    const width = Math.max(1, rect.width);
    const height = Math.max(1, rect.height);
    size.current = { width, height, scale };
    canvas.width = Math.floor(width * scale);
    canvas.height = Math.floor(height * scale);
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    ctx.lineWidth = 2;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.strokeStyle = getComputedStyle(canvas).color;
  }, []);

  function point(event: React.PointerEvent<HTMLCanvasElement>) {
    const rect = event.currentTarget.getBoundingClientRect();
    return { x: event.clientX - rect.left, y: event.clientY - rect.top };
  }

  function publish(canvas: HTMLCanvasElement) {
    if (typeof canvas.toBlob !== "function") {
      onChange(null);
      return;
    }
    canvas.toBlob((blob) => onChange(blob), "image/png");
  }

  return (
    <canvas
      ref={canvasRef}
      className={className}
      onPointerDown={(event) => {
        const canvas = canvasRef.current;
        const ctx = canvas?.getContext("2d");
        if (!canvas || !ctx) return;
        event.currentTarget.setPointerCapture(event.pointerId);
        drawing.current = true;
        moved.current = false;
        const next = point(event);
        ctx.beginPath();
        ctx.moveTo(next.x, next.y);
      }}
      onPointerMove={(event) => {
        if (!drawing.current) return;
        const canvas = canvasRef.current;
        const ctx = canvas?.getContext("2d");
        if (!ctx) return;
        moved.current = true;
        const next = point(event);
        ctx.lineTo(next.x, next.y);
        ctx.stroke();
      }}
      onPointerUp={() => {
        const canvas = canvasRef.current;
        drawing.current = false;
        if (!canvas || !moved.current) {
          onChange(null);
          return;
        }
        publish(canvas);
      }}
      onPointerLeave={() => {
        if (!drawing.current) return;
        const canvas = canvasRef.current;
        drawing.current = false;
        if (!canvas || !moved.current) return;
        publish(canvas);
      }}
    />
  );
}
