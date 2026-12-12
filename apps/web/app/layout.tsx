import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

import { Providers } from "@/components/providers";
import { ServiceWorkerRegister } from "@/components/service-worker";

import "./globals.css";

export const metadata: Metadata = {
  title: "AI Novel 创作中枢",
  description: "对话式小说设定与三张图谱",
  applicationName: "AI Novel",
  manifest: "/manifest.webmanifest",
  icons: {
    icon: [{ url: "/icons/icon-192.png", sizes: "192x192", type: "image/png" }],
    apple: [{ url: "/icons/icon-192.png", sizes: "192x192", type: "image/png" }],
  },
  appleWebApp: {
    capable: true,
    title: "AI Novel",
    statusBarStyle: "default",
  },
};

export const viewport: Viewport = {
  themeColor: "#1f1c18",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="zh-CN">
      <body>
        <Providers>{children}</Providers>
        <ServiceWorkerRegister />
      </body>
    </html>
  );
}
