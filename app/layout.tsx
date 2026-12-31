import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import { Stats } from "@/components/Stats";
import "./globals.css";

const title = "Faiz Şoku";
const description = "Faiz değişirse Türkiye'deki bankaların net faiz geliri ne olur? BDDK verisiyle hesaplanır.";

export const metadata: Metadata = {
  metadataBase: new URL("https://faiz-soku.vercel.app"),
  title,
  description,
  openGraph: { title, description, url: "/", type: "website", locale: "tr_TR" },
  twitter: { card: "summary_large_image" },
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f6f6f4" },
    { media: "(prefers-color-scheme: dark)", color: "#111111" },
  ],
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="tr">
      <body>
        {children}
        <Stats />
      </body>
    </html>
  );
}
