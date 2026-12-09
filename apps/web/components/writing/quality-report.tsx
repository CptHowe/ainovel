"use client";

import { Badge, Card } from "@/components/ui";

interface ReviewIssue {
  severity: string;
  category: string;
  quote: string;
  suggestion: string;
}

export interface Review {
  score: number;
  dimensions: Record<string, number>;
  issues: ReviewIssue[];
  revision_brief: string;
}

interface LintIssue {
  level: string;
  code: string;
  message: string;
  samples: string[];
}

export function QualityReport({
  review,
  metrics,
}: {
  review: Review | null;
  metrics: Record<string, unknown>;
}) {
  const lint = (metrics.lint as { issues?: LintIssue[] } | undefined)?.issues ?? [];
  if (!review && lint.length === 0) {
    return (
      <Card>
        <p className="text-sm text-muted">尚无质量报告。</p>
      </Card>
    );
  }
  return (
    <Card>
      <h2 className="mb-3 font-serif text-base">质量报告</h2>
      {review ? (
        <>
          <p className="mb-2 text-2xl tabular-nums">{review.score.toFixed(1)}</p>
          <div className="mb-3 flex flex-wrap gap-1">
            {Object.entries(review.dimensions).map(([key, value]) => (
              <Badge key={key}>
                {key} {value}
              </Badge>
            ))}
          </div>
          <ul className="space-y-2 text-xs">
            {review.issues.map((issue, index) => (
              <li key={index} className="rounded border border-line p-2">
                <Badge tone={issue.severity === "blocker" ? "danger" : "neutral"}>
                  {issue.severity}
                </Badge>
                <p className="mt-1 text-muted">{issue.suggestion}</p>
                {issue.quote ? <p className="mt-1 font-serif">“{issue.quote}”</p> : null}
              </li>
            ))}
          </ul>
        </>
      ) : null}
      {lint.length > 0 ? (
        <ul className="mt-3 space-y-1 text-xs">
          {lint.map((issue, index) => (
            <li
              key={index}
              className={issue.level === "fail" ? "text-red-700" : "text-muted"}
            >
              [{issue.level}] <span>{issue.message}</span>
            </li>
          ))}
        </ul>
      ) : null}
    </Card>
  );
}
