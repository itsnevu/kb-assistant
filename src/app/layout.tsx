import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { Sidebar } from "@/components/Sidebar";
import { Toaster } from "@/components/ui";
import "./globals.css";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const geistMono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "KB Assistant",
  description: "Asisten pencarian pengetahuan internal dengan jawaban bersitasi",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="id" className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}>
      <body className="min-h-full">
        <Sidebar />
        <main className="min-h-screen px-4 pb-8 pt-16 md:ml-64 md:px-8 md:pt-7">
          {children}
        </main>
        <Toaster />
      </body>
    </html>
  );
}
