import { render } from "@testing-library/react";

import { SignaturePad, screenInk, signatureFilePixels } from "./signature-pad";

class TestImageData {
  data: Uint8ClampedArray;
  width: number;
  height: number;

  constructor(dataOrWidth: Uint8ClampedArray | number, widthOrHeight: number, height?: number) {
    if (typeof dataOrWidth === "number") {
      this.width = dataOrWidth;
      this.height = widthOrHeight;
      this.data = new Uint8ClampedArray(dataOrWidth * widthOrHeight * 4);
      return;
    }
    this.data = dataOrWidth;
    this.width = widthOrHeight;
    this.height = height ?? 1;
  }
}

globalThis.ImageData = TestImageData as unknown as typeof ImageData;

describe("signature pad", () => {
  it("draws a mouse stroke inside a canvas that matches its size", () => {
    const onChange = jest.fn();
    const lineTo = jest.fn();
    HTMLCanvasElement.prototype.getContext = jest.fn(() => ({
      setTransform: jest.fn(),
      beginPath: jest.fn(),
      moveTo: jest.fn(),
      lineTo,
      stroke: jest.fn(),
    })) as unknown as typeof HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.toBlob = ((callback: BlobCallback) => {
      callback(new Blob(["ink"], { type: "image/png" }));
    }) as HTMLCanvasElement["toBlob"];
    HTMLCanvasElement.prototype.setPointerCapture = jest.fn();
    HTMLCanvasElement.prototype.getBoundingClientRect = () =>
      ({
        width: 480,
        height: 240,
        left: 10,
        top: 20,
        right: 490,
        bottom: 260,
        x: 10,
        y: 20,
        toJSON: () => ({}),
      }) as DOMRect;

    render(<SignaturePad onChange={onChange} />);
    const found = document.querySelector("canvas");
    if (!found) throw new Error("pad missing");
    const canvas: HTMLCanvasElement = found;
    canvas.getBoundingClientRect = () =>
      ({
        width: 480,
        height: 240,
        left: 10,
        top: 20,
        right: 490,
        bottom: 260,
        x: 10,
        y: 20,
        toJSON: () => ({}),
      }) as DOMRect;
    expect(canvas.width).toBeGreaterThan(100);
    expect(canvas.style.touchAction).toBe("none");

    function pointAt(type: string, x: number, y: number) {
      const event = new Event(type, { bubbles: true });
      Object.defineProperty(event, "clientX", { value: x });
      Object.defineProperty(event, "clientY", { value: y });
      Object.defineProperty(event, "pointerId", { value: 1 });
      canvas.dispatchEvent(event);
    }
    pointAt("pointerdown", 40, 50);
    pointAt("pointermove", 120, 80);
    pointAt("pointerup", 120, 80);

    expect(lineTo).toHaveBeenCalledWith(110, 60);
    expect(onChange).toHaveBeenCalledWith(expect.any(Blob));
  });

  it("draws with the theme foreground and stores black ink on white", () => {
    const styles = new Map<string, string>([
      ["--foreground", "#f7f7f8"],
    ]);
    const original = window.getComputedStyle;
    window.getComputedStyle = (() => ({
      color: "rgb(247, 247, 248)",
      getPropertyValue: (name: string) => styles.get(name) ?? "",
    })) as unknown as typeof window.getComputedStyle;
    const onChange = jest.fn();
    let filed = new Uint8ClampedArray();
    try {
    HTMLCanvasElement.prototype.getContext = jest.fn(() => ({
      setTransform: jest.fn(),
      beginPath: jest.fn(),
      moveTo: jest.fn(),
      lineTo: jest.fn(),
      stroke: jest.fn(),
      strokeStyle: "",
      getImageData: () => new ImageData(new Uint8ClampedArray([247, 247, 248, 255, 0, 0, 0, 0]), 2, 1),
      putImageData: (image: ImageData) => {
        filed = image.data;
      },
    })) as unknown as typeof HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.toBlob = ((callback: BlobCallback) => {
      callback(new Blob(["ink"], { type: "image/png" }));
    }) as HTMLCanvasElement["toBlob"];
    HTMLCanvasElement.prototype.setPointerCapture = jest.fn();
    HTMLCanvasElement.prototype.getBoundingClientRect = () =>
      ({ width: 480, height: 240, left: 0, top: 0, right: 480, bottom: 240, x: 0, y: 0, toJSON: () => ({}) }) as DOMRect;

    render(<SignaturePad onChange={onChange} />);
    const canvas = document.querySelector("canvas");
    if (!canvas) throw new Error("pad missing");
    expect(canvas.style.color).toBe("var(--foreground)");
    expect(screenInk(canvas)).toBe("#f7f7f8");
    canvas.dispatchEvent(pointer("pointerdown", 20, 20));
    canvas.dispatchEvent(pointer("pointermove", 40, 30));
    canvas.dispatchEvent(pointer("pointerup", 40, 30));

    expect(Array.from(filed)).toEqual([0, 0, 0, 255, 255, 255, 255, 255]);
    styles.set("--foreground", "#181a1b");
    expect(screenInk(canvas)).toBe("#181a1b");
    } finally {
      window.getComputedStyle = original;
    }
  });
});

function pointer(type: string, x: number, y: number) {
  const event = new Event(type, { bubbles: true });
  Object.defineProperty(event, "clientX", { value: x });
  Object.defineProperty(event, "clientY", { value: y });
  Object.defineProperty(event, "pointerId", { value: 1 });
  return event;
}

describe("signature file pixels", () => {
  it("turns light theme ink and dark theme ink into black on white", () => {
    const pixels = new ImageData(new Uint8ClampedArray([
      24, 26, 27, 255,
      247, 247, 248, 255,
      24, 26, 27, 128,
      0, 0, 0, 0,
    ]), 4, 1);
    const filed = signatureFilePixels(pixels);
    expect(Array.from(filed.data)).toEqual([
      0, 0, 0, 255,
      0, 0, 0, 255,
      127, 127, 127, 255,
      255, 255, 255, 255,
    ]);
  });
});
