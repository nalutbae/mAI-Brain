import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import NavBar from "../components/NavBar";
import { Providers } from "./providers";
import { RouteGuard } from "../components/RouteGuard";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "mAI-Brain",
  description: "도메인 특화 문서 기반 AI 어시스턴트",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="ko"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
      suppressHydrationWarning
    >
      <body className="h-full flex flex-col">
        <Providers>
          <NavBar />
          <main className="flex-1 flex flex-col min-h-0 overflow-y-auto">
            <RouteGuard>{children}</RouteGuard>
          </main>
        </Providers>
      </body>
    </html>
  );
}