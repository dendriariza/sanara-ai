import type { Metadata } from "next";
import "./globals.css";
import Motion from "@/components/Motion";
import { ViewTransitions } from "next-view-transitions";

export const viewport = { width: "device-width", initialScale: 1, viewportFit: "cover" as const, themeColor: "#0f2a2c" };

export const metadata: Metadata = {
  title: "Sanara Intelligence — sustainability disclosure data on Indonesian public companies",
  description:
    "What Indonesian listed companies publish about their workforce and the green transition, with every figure sourced to a report page.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <ViewTransitions>
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link
          href="https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600&family=Instrument+Serif:ital@0;1&family=Geist+Mono:wght@400;500&display=swap"
          rel="stylesheet"
        />
        <script dangerouslySetInnerHTML={{ __html: "document.documentElement.classList.add('js')" }} />
      </head>
      <body>{children}<Motion /></body>
    </html>
    </ViewTransitions>
  );
}
