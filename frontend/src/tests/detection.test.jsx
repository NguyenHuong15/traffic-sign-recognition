import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { BoundingBoxes, DetectionList, Upload } from "../components/detection/Media";

afterEach(cleanup);

describe("detection interface", () => {
  it("scales boxes with the displayed media", () => {
    const { container } = render(<BoundingBoxes width={1000} height={500}
      detections={[{code:"P.102", box:[100, 100, 400, 300]}]}/>);
    const box = container.querySelector(".bbox");
    expect(box.style.left).toBe("10%");
    expect(box.style.top).toBe("20%");
    expect(box.style.width).toBe("30%");
    expect(box.style.height).toBe("40%");
  });

  it("accepts a dropped image and handles an empty result", () => {
    const onFile = vi.fn();
    render(<><Upload accept="image/jpeg" onFile={onFile} label="Tải ảnh" hint="JPEG"/>
      <DetectionList detections={[]}/></>);
    const file = new File(["bytes"], "road.jpg", { type:"image/jpeg" });
    fireEvent.drop(screen.getByText("Tải ảnh").parentElement, { dataTransfer: { files: [file] } });
    expect(onFile).toHaveBeenCalledWith(file);
    expect(screen.getByText("Không tìm thấy biển báo đạt ngưỡng.")).toBeTruthy();
  });
});
