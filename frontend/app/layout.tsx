import type { Metadata, Viewport } from "next";

import { AppShell } from "@/components/layout/app-shell";
import { AppProvider } from "@/components/providers/app-provider";
import { I18nProvider } from "@/lib/i18n";

import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "刷学 Scroll2Learn · 像刷社交媒体一样学习",
    template: "%s · 刷学",
  },
  description: "每个用户拥有一个 AI 学习社区：双列知识瀑布流、AI 人格讨论、测验与间隔复习。",
  applicationName: "刷学",
  manifest: "/manifest.webmanifest",
  icons: { icon: "/icon.svg", apple: "/icon.svg" },
  appleWebApp: { capable: true, statusBarStyle: "default", title: "刷学" },
  openGraph: {
    title: "刷学 Scroll2Learn",
    description: "像刷社交媒体一样，学会任何知识。",
    type: "website",
    locale: "zh_CN",
  },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f7f6f2" },
    { media: "(prefers-color-scheme: dark)", color: "#0c0d12" },
  ],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN" suppressHydrationWarning>
      <body className="font-sans antialiased">
        <AppProvider>
          <I18nProvider>
            <AppShell>{children}</AppShell>
          </I18nProvider>
        </AppProvider>
      </body>
    </html>
  );
}
