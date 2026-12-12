import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { MobileNav } from "@/components/mobile-nav";

vi.mock("next/navigation", () => ({
  usePathname: () => "/projects/p/write",
}));

describe("MobileNav", () => {
  it("高亮当前页面并保留项目入口", () => {
    render(<MobileNav projectId="p" />);
    const nav = screen.getByRole("navigation", { name: "移动端导航" });
    expect(within(nav).getByRole("link", { name: "写作" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(within(nav).getByRole("link", { name: "圣经" })).not.toHaveAttribute(
      "aria-current",
    );
    expect(within(nav).getByRole("link", { name: "项目" })).toHaveAttribute(
      "href",
      "/",
    );
  });
});
