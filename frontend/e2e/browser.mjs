import { chromium, expect } from "@playwright/test";
import { resolve } from "node:path";
import { mkdir } from "node:fs/promises";

const baseURL = process.env.TRAFFIC_WEB_URL || "http://127.0.0.1:8080";
const evidence = process.env.TRAFFIC_EVIDENCE_DIR;
const browser = await chromium.launch({
  executablePath: process.env.TRAFFIC_BROWSER || undefined,
  args: ["--use-fake-device-for-media-stream",
    ...(process.env.TRAFFIC_CAMERA_FIXTURE ? [`--use-file-for-fake-video-capture=${process.env.TRAFFIC_CAMERA_FIXTURE}`] : [])],
});
const context = await browser.newContext({
  baseURL, permissions: ["camera"], viewport: { width: 1366, height: 850 },
  ...(evidence && process.env.TRAFFIC_RECORD ? { recordVideo: { dir: evidence } } : {}),
});
const email = `demo-${Date.now()}@example.com`;
const password = "fixture-browser-only-973";
const page = await context.newPage();
const unexpected = [];
page.on("pageerror", error => unexpected.push(error.message));

const snapshot = async name => {
  if (evidence) await page.screenshot({path: resolve(evidence, `${name}.png`), fullPage: true});
};

try {
  if (evidence) await mkdir(evidence, { recursive: true });
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /Nhận diện.*biển báo giao thông/s })).toBeVisible();
  await snapshot("trang-chu");

  await page.goto("/dashboard");
  await expect(page.getByRole("heading", {name: "Đăng nhập"})).toBeVisible();
  await page.getByRole("link", {name: "Tạo tài khoản mới"}).click();
  await page.getByLabel("Họ và tên").fill("Demo Browser");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Mật khẩu").fill(password);
  await page.getByRole("button", {name: "Đăng ký"}).click();
  await page.getByRole("button", {name: "Tài khoản Demo Browser"}).click();
  await expect(page.getByRole("button", {name: "Đăng xuất"})).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("heading", {name: "Thống kê cá nhân"})).toBeVisible();
  await expect(page.getByText("Chưa có lượt nhận diện đã lưu để thống kê.")).toBeVisible();

  await page.goto("/signs");
  await expect(page.getByRole("button", {name: "Thêm biển báo"})).toHaveCount(0);
  await page.getByRole("button", {name: "Chỉ dẫn", exact: true}).click();
  await page.getByRole("searchbox").fill("I.434a");
  await expect(page.locator(".catalog-card")).toHaveCount(1);
  await page.getByRole("link", {name: /I\.434a.*Bến xe buýt/}).click();
  await expect(page.getByRole("heading", {name: "Bến xe buýt", exact: true})).toBeVisible();

  await page.goto("/image");
  await page.locator('input[type=file]').setInputFiles(resolve("../docs/demo/anh-mau.jpg"));
  await page.getByRole("button", { name: "Nhận diện", exact: true }).click();
  await expect(page.getByRole("link", { name: "Tải ảnh kết quả" })).toBeVisible({timeout: 30000});
  await snapshot("nhan-dien-anh");
  await page.getByRole("link", {name: "Xem thống kê cá nhân"}).click();
  await expect(page.getByRole("img", {name: "Lượt nhận diện theo ngày"})).toBeVisible();

  await page.goto("/video");
  await page.locator('input[type=file]').setInputFiles(resolve("../docs/demo/video-mau.mp4"));
  await page.getByRole("button", { name: "Nhận diện video" }).click();
  await expect(page.getByRole("link", { name: "Tải video kết quả" })).toBeVisible({timeout: 60000});
  await snapshot("nhan-dien-video");

  await page.goto("/camera");
  await page.getByRole("button", { name: "Bật camera" }).click();
  await expect(page.getByText("Camera đang nhận diện.")).toBeVisible({timeout: 20000});
  await expect(page.locator(".results-list, .feedback.muted")).toBeVisible({timeout: 20000});
  await snapshot("nhan-dien-camera");
  await page.getByRole("button", { name: "Tắt camera" }).click();
  await expect(page.getByText("Đã lưu phiên camera vào lịch sử.")).toBeVisible();

  await page.goto("/history");
  await expect(page.getByRole("link", { name: "video-mau.mp4" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Camera", exact:true })).toBeVisible();
  await page.goto("/dashboard");
  await expect(page.getByRole("img", { name: "Lượt nhận diện theo ngày" })).toBeVisible();
  await snapshot("lich-su-thong-ke");
  await page.goto("/admin");
  await expect(page.getByText("Bạn không có quyền quản trị.")).toBeVisible();

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /Nhận diện.*biển báo giao thông/s })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.getByRole("button", { name: "Mở menu" }).click();
  await expect(page.getByRole("link", { name: "Hồ sơ" })).toBeVisible();
  await snapshot("dien-thoai");
  expect(unexpected).toEqual([]);
  console.log("Browser E2E passed for image, video, camera, history, charts, authorization, and mobile navigation.");
} finally {
  await context.close();
  await browser.close();
}
