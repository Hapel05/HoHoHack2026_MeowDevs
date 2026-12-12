import "@fontsource/manrope/700.css";
import "@fontsource/manrope/800.css";
import "@/styles/meowwall.css";

import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";
import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Meowwall — MCP Security Console",
  description: "Single-screen MCP security gateway console for coding agents: live policy enforcement, human approvals, outbox inspection, and canary lockdown.",
  icons: {
    icon: [
      { url: "/meowwall/logo-mark.svg", type: "image/svg+xml" },
      { url: "/favicon-32x32.png", sizes: "32x32", type: "image/png" },
    ],
    apple: "/apple-touch-icon.png",
  },
};

export const viewport: Viewport = {
  themeColor: "#090C12",
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en" className={`${GeistSans.variable} ${GeistMono.variable}`}>
      <body>{children}</body>
    </html>
  );
}
