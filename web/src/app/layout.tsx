import type { Metadata } from "next";
import { plusJakarta } from "@/app/fonts";
import "./globals.css";

export const metadata: Metadata = {
  title: "QuickCart Admin",
  description: "Quick-commerce operations console — portfolio MVP",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className={`${plusJakarta.variable} font-sans antialiased`}>{children}</body>
    </html>
  );
}