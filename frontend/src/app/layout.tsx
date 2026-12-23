import type { Metadata, Viewport } from "next";
import { Radio_Canada_Big, Red_Hat_Mono, Red_Hat_Text } from "next/font/google";
import "./globals.css";
import { PwaRegistrar } from "@/components/PwaRegistrar";

const redHatText = Red_Hat_Text({
  subsets: ["latin"],
  weight: ["600", "700"],
  variable: "--font-red-hat-text",
  display: "swap",
});

const radioCanadaBig = Radio_Canada_Big({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-radio-canada-big",
  display: "swap",
});

const redHatMono = Red_Hat_Mono({
  subsets: ["latin"],
  weight: ["500", "600"],
  variable: "--font-red-hat-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "UpiSentry — Pre-PIN UPI QR & Quishing Firewall",
  description:
    "Detect scan-to-receive traps, physical QR sticker swaps, and bank KYC phishing links in under 20ms before entering your UPI PIN.",
  manifest: "/manifest.webmanifest",
  appleWebApp: {
    capable: true,
    statusBarStyle: "black-translucent",
    title: "UpiSentry",
  },
  icons: {
    icon: "/icons/icon-192.png",
    apple: "/icons/icon-192.png",
  },
};

export const viewport: Viewport = {
  themeColor: "#0F1115",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${redHatText.variable} ${radioCanadaBig.variable} ${redHatMono.variable}`}
    >
      <body className="min-h-screen bg-light-surface text-light-on-surface antialiased selection:bg-light-primary-container selection:text-light-on-primary-container">
        <PwaRegistrar />
        {children}
      </body>
    </html>
  );
}
