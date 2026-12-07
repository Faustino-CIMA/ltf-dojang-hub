import { render } from "@testing-library/react";

import { SignaturePad } from "./signature-pad";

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
});
