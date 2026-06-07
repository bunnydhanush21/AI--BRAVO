import type { Metadata } from "next";
import "./globals.css";
import { BackendProvider } from "@/lib/BackendContext";

export const metadata: Metadata = {
  title: "AI Bravo Dashboard V2",
  description: "Institutional-grade AI Trading Engine",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="antialiased flex flex-col min-h-screen" suppressHydrationWarning>
        <BackendProvider>
          {children}
        </BackendProvider>
      </body>
    </html>
  );
}
