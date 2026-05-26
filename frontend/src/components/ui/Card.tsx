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
        "bg-card border border-card-border rounded-xl p-4 shadow-sm",
        className
      )}
      {...props}
    >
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
        style={{ backgroundColor: indicatorColor }}
      />
      <div className="text-xs text-muted font-medium pl-2">{title}</div>
      <div
        className="text-2xl font-bold tracking-tight pl-2"
        style={{ color: indicatorColor }}
      >
        {value}
      </div>
      <div className="text-[11px] text-muted pl-2 mt-1">{subtitle}</div>
    </Card>
  );
}
