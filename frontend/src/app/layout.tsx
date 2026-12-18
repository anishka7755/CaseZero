import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./global.css";

const inter = Inter({ subsets: ["latin"] });

const siteTitle = "CaseZero | Forensic Investigation Terminal";
const siteDescription =
  "AI-powered cyber-noir murder mystery game. Decrypt physical evidence, interrogate live suspects, and crack the case.";

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000"),
  title: siteTitle,
  description: siteDescription,
  authors: [{ name: "Anishka Verma", url: "https://github.com/anishka7755" }],
  openGraph: {
    title: siteTitle,
    description: siteDescription,
    type: "website",
    images: [
      {
        url: "/og-image.png",
        width: 1200,
        height: 630,
        alt: "CaseZero — Forensic Investigation Terminal",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: siteTitle,
    description: siteDescription,
    images: ["/og-image.png"],
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      {/* We removed the flex-row layout here so page.tsx can take over 100% of the screen */}
      <body className={`${inter.className} bg-[#0a0f16] text-slate-300 min-h-screen m-0 p-0`}>
        {children}
      </body>
    </html>
  );
}
