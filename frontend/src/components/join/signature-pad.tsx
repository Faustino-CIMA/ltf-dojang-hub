"use client";

import { useEffect, useRef } from "react";

const PAD_CLASS =
  "h-64 w-full cursor-crosshair touch-none rounded-[var(--radius-form)] border border-border bg-surface text-foreground md:h-80";

function paintContext(canvas: HTMLCanvasElement) {
  const rect = canvas.getBoundingClientRect();
  const width = Math.round(rect.width);
  const height = Math.round(rect.height);
  if (width < 2 || height < 2) return null;
  const scale = window.devicePixelRatio || 1;
  const bitmapWidth = Math.floor(width * scale);
  const bitmapHeight = Math.floor(height * scale);
  if (canvas.width !== bitmapWidth || canvas.height !== bitmapHeight) {
    canvas.width = bitmapWidth;
    canvas.height = bitmapHeight;
  }
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  ctx.setTransform(scale, 0, 0, scale, 0, 0);
  ctx.lineWidth = 2.5;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.strokeStyle = getComputedStyle(canvas).color || "#111";
  return ctx;
}

export function SignaturePad({
  onChange,
  active = true,
  className = PAD_CLASS,
  preview = "",
  ariaLabel = "",
}: {
  onChange: (blob: Blob | null) => void;
  active?: boolean;
  className?: string;
  preview?: string;
  ariaLabel?: string;
}) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const drawing = useRef(false);
  const moved = useRef(false);
  const previewRef = useRef(preview);
  const showingPreview = useRef(false);
  const strokeStarted = useRef(false);
  previewRef.current = preview;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !active) return;
    let cancelled = false;
    const paintPreview = () => {
      const current = previewRef.current;
      const ctx = paintContext(canvas);
      if (!ctx || !current) return;
      strokeStarted.current = false;
      const image = new Image();
      image.onload = () => {
        if (cancelled || previewRef.current !== current || strokeStarted.current) return;
        const fresh = paintContext(canvas);
        if (!fresh) return;
        const rect = canvas.getBoundingClientRect();
        fresh.clearRect(0, 0, rect.width, rect.height);
        const width = image.naturalWidth || image.width || rect.width;
        const height = image.naturalHeight || image.height || rect.height;
        const scale = Math.min(rect.width / width, rect.height / height);
        const drawnWidth = width * scale;
        const drawnHeight = height * scale;
        fresh.drawImage(image, (rect.width - drawnWidth) / 2, (rect.height - drawnHeight) / 2, drawnWidth, drawnHeight);
        showingPreview.current = true;
      };
      image.src = current;
    };
    paintPreview();
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(() => paintPreview());
    observer?.observe(canvas);
    return () => {
      cancelled = true;
      observer?.disconnect();
    };
  }, [active, preview]);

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

  function finish(canvas: HTMLCanvasElement | null) {
    if (!drawing.current) return;
    drawing.current = false;
    if (!canvas || !moved.current) {
      onChange(null);
      return;
    }
    publish(canvas);
  }

  return (
    <canvas
      ref={canvasRef}
      className={className}
      style={{ touchAction: "none" }}
      role={preview ? "img" : undefined}
      aria-label={preview ? ariaLabel || undefined : undefined}
      onPointerDown={(event) => {
        const canvas = canvasRef.current;
        if (!canvas) return;
        const ctx = paintContext(canvas);
        if (!ctx) return;
        if (showingPreview.current) {
          const rect = canvas.getBoundingClientRect();
          ctx.clearRect(0, 0, rect.width, rect.height);
          showingPreview.current = false;
          strokeStarted.current = true;
        }
        event.preventDefault();
        try {
          canvas.setPointerCapture(event.pointerId);
        } catch {
          // Drawing still follows the pointer when capture is unavailable.
        }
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
        if (!canvas || !ctx) return;
        event.preventDefault();
        moved.current = true;
        const next = point(event);
        ctx.lineTo(next.x, next.y);
        ctx.stroke();
      }}
      onPointerUp={() => finish(canvasRef.current)}
      onPointerCancel={() => finish(canvasRef.current)}
    />
  );
}
