import type { ComponentProps, ReactNode } from "react";
import { Link, type LinkProps } from "react-router";
import { Loader2 } from "lucide-react";
import { cn } from "@/shared/lib/cn";

export type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";
export type ButtonSize = "sm" | "md";

const base =
  "inline-flex shrink-0 items-center justify-center gap-1.5 rounded-md font-medium whitespace-nowrap transition-colors disabled:pointer-events-none disabled:opacity-50 aria-disabled:pointer-events-none aria-disabled:opacity-50";
const variants: Record<ButtonVariant, string> = {
  primary: "bg-accent text-accent-fg hover:bg-accent-strong",
  secondary: "border border-line bg-raised text-fg hover:bg-hover hover:border-line-strong",
  ghost: "text-muted hover:bg-hover hover:text-fg",
  danger: "border border-critical/40 bg-critical-soft text-critical-text hover:bg-critical/20",
};
const sizes: Record<ButtonSize, string> = { sm: "h-7 px-2.5 text-[13px]", md: "h-8 px-3 text-[13px]" };

export function buttonClasses(variant: ButtonVariant = "secondary", size: ButtonSize = "md", extra?: string): string {
  return cn(base, variants[variant], sizes[size], extra);
}

interface ButtonProps extends ComponentProps<"button"> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  icon?: ReactNode;
}

export function Button({ variant = "secondary", size = "md", loading, icon, children, className, disabled, type = "button", ...rest }: ButtonProps) {
  return (
    <button type={type} className={buttonClasses(variant, size, className)} disabled={disabled || loading} aria-busy={loading || undefined} {...rest}>
      {loading ? <Loader2 aria-hidden className="size-3.5 animate-spin" /> : icon}
      {children}
    </button>
  );
}

/** Square icon-only button. `label` is required for accessibility. */
export function IconButton({ label, children, className, variant = "ghost", ...rest }: Omit<ButtonProps, "size" | "icon" | "loading"> & { label: string }) {
  return (
    <Button variant={variant} aria-label={label} title={label} className={cn("size-8 !px-0", className)} {...rest}>
      {children}
    </Button>
  );
}

export function LinkButton({ variant = "secondary", size = "md", className, ...rest }: LinkProps & { variant?: ButtonVariant; size?: ButtonSize }) {
  return <Link className={buttonClasses(variant, size, className)} {...rest} />;
}
