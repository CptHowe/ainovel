import { describe, expect, it } from "vitest";

import manifest from "./manifest";

describe("manifest", () => {
  it("declares an installable standalone app", () => {
    const data = manifest();
    expect(data.display).toBe("standalone");
    expect(data.start_url).toBe("/");
    expect(data.icons?.length).toBeGreaterThanOrEqual(2);
    expect(data.icons?.some((icon) => icon.sizes === "512x512")).toBe(true);
  });
});
