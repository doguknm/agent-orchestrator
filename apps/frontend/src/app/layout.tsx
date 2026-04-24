import type { Metadata } from "next";
import { Inter } from "next/font/google";
import Link from "next/link";
import { Settings, BookOpen } from "lucide-react";
import RunSidebar from "@/components/RunSidebar";
import "./globals.css";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "myProjectTeam",
  description: "Multi-agent software development orchestrator",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className={inter.className} suppressHydrationWarning>
        <div className="min-h-screen flex flex-col">
          <header className="sticky top-0 z-50 border-b border-border bg-background/95 backdrop-blur">
            <div className="max-w-6xl mx-auto px-6 h-12 flex items-center justify-between">
              <Link href="/" className="text-sm font-semibold text-foreground hover:text-muted-foreground transition-colors">
                myProjectTeam
              </Link>
              <div className="flex items-center gap-2">
                <Link
                  href="/docs"
                  className="text-muted-foreground hover:text-foreground transition-colors p-1 rounded"
                  aria-label="Documentation"
                >
                  <BookOpen size={18} />
                </Link>
                <Link
                  href="/settings"
                  className="text-muted-foreground hover:text-foreground transition-colors p-1 rounded"
                  aria-label="Settings"
                >
                  <Settings size={18} />
                </Link>
              </div>
            </div>
          </header>
          <div className="flex flex-1">
            <RunSidebar />
            <main className="flex-1">{children}</main>
          </div>
        </div>
      </body>
    </html>
  );
}
