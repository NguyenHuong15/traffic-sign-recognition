import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";
import SignArtwork from "../components/signs/SignArtwork";
import classes from "../../../ai/classes.json";

afterEach(cleanup);

it("shows a dedicated image for every seeded sign and speed variant", () => {
  const signs = classes.map(item => ({ ...item, name: item.name_vi }));
  render(signs.map(sign => <SignArtwork key={sign.class_id} sign={sign} detail/>));
  const pictures = screen.getAllByRole("img");
  expect(pictures).toHaveLength(signs.length);
  expect(new Set(pictures.map(img => img.getAttribute("src"))).size).toBe(signs.length);
  for (const speed of [40, 50, 60, 80]) {
    const picture = screen.getByRole("img", { name: new RegExp(`P\.127.*${speed} km/h`) });
    expect(picture.getAttribute("src")).toContain(`P.127-${speed}.webp`);
  }
});

it("indicates when a newly added sign does not have artwork", () => {
  render(<SignArtwork sign={{ code: "X.001", yolo_name: "X.001", name: "Biển mới" }}/>);
  expect(screen.getByText("Chưa có hình minh họa")).toBeTruthy();
});
