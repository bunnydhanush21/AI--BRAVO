import type { Metadata } from "next";
import "./globals.css";
import { Header } from "@/components/layout/Header";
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
    <html lang="en">
      <body className="antialiased flex flex-col min-h-screen">
        <BackendProvider>
          <Header />
          {children}
        </BackendProvider>
      </body>
    </html>
  );
}
