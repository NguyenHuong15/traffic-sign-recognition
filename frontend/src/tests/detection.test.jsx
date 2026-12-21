import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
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
        detections: [{
          code: "P.102", name: "Cấm đi ngược chiều", score: .846, box: [10, 10, 30, 30],
          meaning: "Báo hướng bị cấm đi vào tại đầu đường đặt biển.",
        }],
        unclassified: [[35, 12, 58, 36]],
      }) });
    vi.stubGlobal("fetch", fetchImage);
    vi.stubGlobal("URL", Object.assign(class extends URL {}, {
      createObjectURL: () => "blob:preview",
      revokeObjectURL: () => {},
    }));
    render(<MemoryRouter><AuthProvider><ImageDetection/></AuthProvider></MemoryRouter>);
    const file = new File(["bytes"], "road.jfif", { type: "image/jpeg" });
    fireEvent.drop(screen.getByText("Kéo, thả hoặc dán ảnh vào đây").parentElement, { dataTransfer: { files: [file] } });
    fireEvent.change(screen.getByRole("slider"), { target: { value: ".95" } });
    fireEvent.click(screen.getByRole("button", { name: "Nhận diện" }));

    expect(await screen.findByText("Không tìm thấy biển báo đạt ngưỡng 95%.")).toBeTruthy();
    expect(fetchImage.mock.calls[0][0]).toBe("/api/detect/image?threshold=0.95");
    fireEvent.click(screen.getByRole("button", { name: "Thử lại ở ngưỡng 25%" }));

    expect(await screen.findByText("Cấm đi ngược chiều")).toBeTruthy();
    expect(screen.getByRole("img", { name: "Ảnh tải lên" }).closest("figure").querySelector(".bbox")).toBeNull();
    const output = screen.getByRole("img", { name: "Ảnh kết quả với vị trí các biển báo" }).closest("figure");
    expect(output.querySelector(".bbox-label").textContent).toBe("1 · Cấm đi ngược chiều — 85%");
    expect(output.querySelectorAll(".bbox-unclassified")).toHaveLength(1);
    const summary = screen.getByText("Số biển báo nhận diện được").closest("dl");
    expect(summary.querySelector("dd").textContent).toBe("1");
    const sign = within(screen.getByRole("article"));
    expect(sign.getByText("10, 10, 30, 30 px")).toBeTruthy();
    expect(sign.getByText("P.102")).toBeTruthy();
    expect(sign.getByText("85%")).toBeTruthy();
    expect(sign.getByText("Báo hướng bị cấm đi vào tại đầu đường đặt biển.")).toBeTruthy();
    expect(screen.getByRole("slider").value).toBe("0.25");
    expect(fetchImage.mock.calls[1][0]).toBe("/api/detect/image?threshold=0.25");
    expect(fetchImage.mock.calls[1][1].body.get("file")).toBe(file);
  });

  it("detects the image copied to the clipboard using the selected threshold", async () => {
    const fetchImage = vi.fn().mockResolvedValue({
      ok: true, json: async () => ({
        image: { width: 80, height: 60 },
        detections: [{ code: "I.434a", name: "Bến xe buýt", score: .91, box: [10, 10, 30, 30] }],
      }),
    });
    vi.stubGlobal("fetch", fetchImage);
    vi.stubGlobal("URL", Object.assign(class extends URL {}, {
      createObjectURL: () => "blob:clipboard-preview",
      revokeObjectURL: () => {},
    }));
    render(<MemoryRouter><AuthProvider><ImageDetection/></AuthProvider></MemoryRouter>);
    fireEvent.change(screen.getByRole("slider"), { target: { value: ".5" } });
    fireEvent.paste(window, { clipboardData: { files: [new File(["image"], "clipboard.png", { type: "image/png" })] } });

    expect(await screen.findByText("Bến xe buýt")).toBeTruthy();
    expect(screen.getByRole("img", { name: "Ảnh tải lên" }).getAttribute("src")).toBe("blob:clipboard-preview");
    expect(fetchImage.mock.calls[0][0]).toBe("/api/detect/image?threshold=0.5");
    expect(fetchImage.mock.calls[0][1].body.get("file").name).toBe("clipboard.png");
  });
});
