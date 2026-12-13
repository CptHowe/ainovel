"use client";

import { useEffect, useState } from "react";
import type {
  ButtonHTMLAttributes,
  InputHTMLAttributes,
  LabelHTMLAttributes,
  ReactNode,
  SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from "react";

export function cn(...values: Array<string | false | null | undefined>): string {
  return values.filter(Boolean).join(" ");
}

type ButtonVariant = "primary" | "outline" | "ghost" | "danger";

const buttonStyles: Record<ButtonVariant, string> = {
  primary: "bg-ink text-paper hover:bg-ink/90 border border-ink",
  outline: "bg-transparent text-ink border border-control hover:border-ink",
  ghost: "bg-transparent text-muted border border-transparent hover:text-ink hover:bg-hover/60",
  danger: "bg-danger text-paper border border-danger hover:bg-danger/90",
};

export function Button({
  variant = "primary",
  className,
  type = "button",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: ButtonVariant }) {
  return (
    <button
      type={type}
      className={cn(
        "inline-flex items-center justify-center gap-1 rounded-md px-3 py-2 text-sm transition disabled:cursor-not-allowed disabled:opacity-50 max-sm:min-h-11",
        buttonStyles[variant],
        className,
      )}
      {...props}
    />
  );
}

export function Input({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={cn(
        "w-full rounded-md border border-control bg-surface/80 px-3 py-2 text-sm outline-none transition focus:border-accent focus:ring-2 focus:ring-accent/25 max-sm:min-h-11",
        className,
      )}
      {...props}
    />
  );
}

export function Textarea({ className, ...props }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <textarea
      className={cn(
        "w-full rounded-md border border-control bg-surface/80 px-3 py-2 text-sm outline-none transition focus:border-accent focus:ring-2 focus:ring-accent/25 max-sm:min-h-11",
        className,
      )}
      {...props}
    />
  );
}

export function Select({ className, ...props }: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={cn(
        "w-full rounded-md border border-control bg-surface/80 px-2 py-2 text-sm outline-none transition focus:border-accent focus:ring-2 focus:ring-accent/25 max-sm:min-h-11",
        className,
      )}
      {...props}
    />
  );
}

export function Label({ className, ...props }: LabelHTMLAttributes<HTMLLabelElement>) {
  return (
    <label
      className={cn("mb-1 block text-xs font-medium tracking-wide text-muted", className)}
      {...props}
    />
  );
}

export function Card({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <div className={cn("rounded-xl border border-line/80 bg-surface/75 p-4 shadow-[var(--card-shadow)]", className)}>
      {children}
    </div>
  );
}

type BadgeTone = "neutral" | "accent" | "success" | "danger";

const badgeStyles: Record<BadgeTone, string> = {
  neutral: "bg-hover text-muted border-line",
  accent: "bg-accent/5 text-accent border-accent/30",
  success: "bg-success/10 text-success border-success/30",
  danger: "bg-danger/10 text-danger border-danger/30",
};

export function Badge({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: BadgeTone;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center whitespace-nowrap rounded-full border px-2 py-0.5 text-xs",
        badgeStyles[tone],
      )}
    >
      {children}
    </span>
  );
}

export function Tabs({
  items,
  value,
  onChange,
}: {
  items: Array<{ value: string; label: string }>;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <div className="mb-3 flex flex-wrap gap-1 border-b border-line pb-2">
      {items.map((item) => (
        <button
          key={item.value}
          type="button"
          aria-pressed={value === item.value}
          onClick={() => onChange(item.value)}
          className={cn(
            "rounded-md px-3 py-1.5 text-sm transition max-sm:min-h-11",
            value === item.value
              ? "bg-ink text-paper"
              : "text-muted hover:bg-hover hover:text-ink",
          )}
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}

export function ConfirmDeleteButton({
  onConfirm,
  disabled,
  className,
  label = "删除",
}: {
  onConfirm: () => void;
  disabled?: boolean;
  className?: string;
  label?: string;
}) {
  const [armed, setArmed] = useState(false);
  useEffect(() => {
    if (!armed) {
      return;
    }
    const timer = setTimeout(() => setArmed(false), 4000);
    return () => clearTimeout(timer);
  }, [armed]);

  return (
    <Button
      variant={armed ? "danger" : "ghost"}
      className={className}
      disabled={disabled}
      onClick={() => {
        if (armed) {
          setArmed(false);
          onConfirm();
          return;
        }
        setArmed(true);
      }}
      onBlur={() => setArmed(false)}
    >
      {armed ? "确认删除" : label}
    </Button>
  );
}
