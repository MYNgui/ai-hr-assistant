import { cva, type VariantProps } from "class-variance-authority";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

const variants = cva(
  "inline-flex items-center justify-center gap-2 rounded-lg text-sm font-semibold transition-colors disabled:opacity-50 disabled:pointer-events-none h-10 px-4",
  {
    variants: {
      variant: {
        default: "bg-teal-800 hover:bg-teal-900 text-white shadow-xs",
        outline: "bg-white border border-slate-200 hover:bg-slate-50",
        destructive: "bg-red-700 hover:bg-red-800 text-white",
        ghost:
          "text-slate-500 hover:bg-slate-100 hover:text-teal-800 size-9 p-0",
      },
    },
    defaultVariants: { variant: "default" },
  },
);
export function Button({
  variant,
  className,
  ...props
}: ComponentProps<"button"> & VariantProps<typeof variants>) {
  return (
    <button
      data-slot="button"
      className={cn(variants({ variant }), className)}
      {...props}
    />
  );
}
