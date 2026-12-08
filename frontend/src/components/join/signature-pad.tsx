"use client";

import { useEffect, useRef } from "react";

const PAD_CLASS =
  "h-64 w-full cursor-crosshair touch-none rounded-[var(--radius-form)] border border-border bg-surface text-foreground md:h-80";

/** On-screen ink follows the theme foreground, so Light, Dark, and System stay readable. */
export function screenInk(canvas: HTMLCanvasElement): string {
  const style = getComputedStyle(canvas);
  const token = style.getPropertyValue("--foreground").trim();
  if (token) return token;
  const color = style.color.trim();
  return color || "canvastext";
}

/**
 * The stored file is black ink on white paper.
 * A dark-theme stroke is light on the pad and would vanish on the enrolment PDF.
 */
export function signatureFilePixels(pixels: ImageData): ImageData {
  const next = new ImageData(pixels.width, pixels.height);
  const src = pixels.data;
  const dst = next.data;
  for (let index = 0; index < src.length; index += 4) {
    const ink = src[index + 3] / 255;
    const paper = Math.round(255 * (1 - ink));
    dst[index] = paper;
    dst[index + 1] = paper;
    dst[index + 2] = paper;
    dst[index + 3] = 255;
  }
  return next;
}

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
  ctx.lineWidth = 3;
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  ctx.globalAlpha = 1;
  ctx.globalCompositeOperation = "source-over";
  ctx.strokeStyle = screenInk(canvas);
  return ctx;
}

function fileCanvas(source: HTMLCanvasElement): HTMLCanvasElement {
  const ctx = source.getContext("2d");
  if (!ctx || typeof ctx.getImageData !== "function" || source.width < 1 || source.height < 1) return source;
  let pixels: ImageData;
  try {
    pixels = ctx.getImageData(0, 0, source.width, source.height);
  } catch {
    return source;
  }
  const copy = document.createElement("canvas");
  copy.width = source.width;
  copy.height = source.height;
  const ink = copy.getContext("2d");
  if (!ink) return source;
  ink.putImageData(signatureFilePixels(pixels), 0, 0);
  return copy;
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
    fileCanvas(canvas).toBlob((blob) => onChange(blob), "image/png");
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
      style={{ touchAction: "none", color: "var(--foreground)" }}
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
        ctx.strokeStyle = screenInk(canvas);
        ctx.lineWidth = 3;
        ctx.lineCap = "round";
        ctx.lineJoin = "round";
        const next = point(event);
        ctx.lineTo(next.x, next.y);
        ctx.stroke();
      }}
      onPointerUp={() => finish(canvasRef.current)}
      onPointerCancel={() => finish(canvasRef.current)}
    />
  );
}
