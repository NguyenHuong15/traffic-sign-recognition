import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { BoundingBoxes, DetectionList, Upload } from "../components/detection/Media";
import { AuthProvider } from "../contexts/AuthContext";
import ImageDetection from "../pages/ImageDetection";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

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

  it("retries the same image at the displayed lower threshold", async () => {
    const fetchImage = vi.fn()
      .mockResolvedValueOnce({ ok: true, json: async () => ({ detections: [] }) })
      .mockResolvedValueOnce({ ok: true, json: async () => ({
        image: { width: 80, height: 60 },
        detections: [{ code: "P.102", name: "Cấm đi ngược chiều", score: .846, box: [10, 10, 30, 30] }],
      }) });
    vi.stubGlobal("fetch", fetchImage);
    vi.stubGlobal("URL", Object.assign(class extends URL {}, {
      createObjectURL: () => "blob:preview",
      revokeObjectURL: () => {},
    }));
    render(<AuthProvider><ImageDetection/></AuthProvider>);
    const file = new File(["bytes"], "road.jfif", { type: "image/jpeg" });
    fireEvent.drop(screen.getByText("Kéo và thả ảnh vào đây").parentElement, { dataTransfer: { files: [file] } });
    fireEvent.change(screen.getByRole("slider"), { target: { value: ".95" } });
    fireEvent.click(screen.getByRole("button", { name: "Nhận diện" }));

    expect(await screen.findByText("Không tìm thấy biển báo đạt ngưỡng 95%.")).toBeTruthy();
    expect(fetchImage.mock.calls[0][0]).toBe("/api/detect/image?threshold=0.95");
    fireEvent.click(screen.getByRole("button", { name: "Thử lại ở ngưỡng 25%" }));

    expect(await screen.findByText("Cấm đi ngược chiều")).toBeTruthy();
    expect(screen.getByRole("slider").value).toBe("0.25");
    expect(fetchImage.mock.calls[1][0]).toBe("/api/detect/image?threshold=0.25");
    expect(fetchImage.mock.calls[1][1].body.get("file")).toBe(file);
  });
});
