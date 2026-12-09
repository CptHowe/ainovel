import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { QualityReport } from "@/components/writing/quality-report";

describe("QualityReport", () => {
  it("shows score and lint failures", () => {
    render(
      <QualityReport
        review={{
          score: 3.2,
          dimensions: { dialogue: 3 },
          issues: [
            {
              severity: "major",
              category: "dialogue",
              quote: "原文",
              suggestion: "改",
            },
          ],
          revision_brief: "修订",
        }}
        metrics={{
          lint: {
            issues: [
              {
                level: "fail",
                code: "banned_phrase",
                message: "出现陈词滥调",
                samples: [],
              },
            ],
            metrics: {},
          },
        }}
      />,
    );
    expect(screen.getByText("3.2")).toBeInTheDocument();
    expect(screen.getByText("出现陈词滥调")).toBeInTheDocument();
  });
});
