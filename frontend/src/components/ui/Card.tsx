import React from 'react';
import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  children: React.ReactNode;
}

export function Card({ className, children, ...props }: CardProps) {
  return (
    <div
      className={cn(
        "bg-slate-900/60 backdrop-blur-xl border border-white/10 rounded-2xl p-5 shadow-2xl relative overflow-hidden",
        className
      )}
      {...props}
    >
      <div className="absolute inset-0 bg-gradient-to-br from-white/5 to-transparent pointer-events-none" />
      {children}
    </div>
  );
}

export function MetricCard({
  title,
  value,
  subtitle,
  indicatorColor,
}: {
  title: string;
  value: string;
  subtitle: string;
  indicatorColor: string;
}) {
  return (
    <Card className="flex flex-col gap-1 relative overflow-hidden group">
      <div
        className="absolute left-0 top-0 bottom-0 w-1 opacity-80"
        style={{ backgroundColor: indicatorColor, boxShadow: `0 0 10px ${indicatorColor}` }}
      />
      <div className="text-xs text-slate-400 font-semibold pl-2 uppercase tracking-wider">{title}</div>
      <div
        className="text-3xl font-extrabold tracking-tight pl-2 mt-1 drop-shadow-md"
        style={{ color: indicatorColor }}
      >
        {value}
      </div>
      <div className="text-xs text-slate-500 pl-2 mt-1">{subtitle}</div>
    </Card>
  );
}

export function CardHeader({ className, children, ...props }: CardProps) {
  return (
    <div className={cn("flex flex-col space-y-1.5 p-6", className)} {...props}>
      {children}
    </div>
  );
}

export function CardTitle({ className, children, ...props }: CardProps) {
  return (
    <h3 className={cn("font-semibold leading-none tracking-tight", className)} {...props}>
      {children}
    </h3>
  );
}

export function CardContent({ className, children, ...props }: CardProps) {
  return (
    <div className={cn("p-6 pt-0", className)} {...props}>
      {children}
    </div>
  );
}
