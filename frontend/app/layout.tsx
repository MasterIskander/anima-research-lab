import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";

import { AppShell } from "@/components/layout/AppShell";
import { getLaboratoryStatus } from "@/lib/api";

import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: {
    default: "ANIMA Observatory",
    template: "%s · ANIMA Observatory",
  },
  description:
    "Observatory for the ANIMA open research laboratory. Status and records are shown only when the laboratory can verify them.",
};

export default async function RootLayout({ children }: LayoutProps<"/">) {
  const status = await getLaboratoryStatus();

  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full bg-background font-sans text-foreground">
        <AppShell status={status}>{children}</AppShell>
      </body>
    </html>
  );
}
