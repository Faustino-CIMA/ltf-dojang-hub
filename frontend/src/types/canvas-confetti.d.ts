declare module "canvas-confetti" {
  interface ConfettiOptions {
    particleCount?: number;
    angle?: number;
    spread?: number;
    startVelocity?: number;
    decay?: number;
    gravity?: number;
    drift?: number;
    flat?: boolean;
    ticks?: number;
    origin?: { x?: number; y?: number };
    colors?: string[];
    shapes?: string[];
    scalar?: number;
    zIndex?: number;
    disableForReducedMotion?: boolean;
  }

  interface ConfettiFn {
    (options?: ConfettiOptions): Promise<null> | null | undefined;
    reset(): void;
  }

  interface ConfettiModule extends ConfettiFn {
    create(
      canvas?: HTMLCanvasElement,
      options?: { resize?: boolean; useWorker?: boolean; disableForReducedMotion?: boolean },
    ): ConfettiFn;
  }

  const confetti: ConfettiModule;
  export default confetti;
}
