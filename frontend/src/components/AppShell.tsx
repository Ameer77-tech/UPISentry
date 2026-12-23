"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { Download, Home, QrCode, ShieldCheck, Store } from "lucide-react";

function UpiSentryLogo({ size = 28 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 28 28"
      fill="none"
      aria-hidden="true"
      className="shrink-0"
    >
      <rect x="1" y="1" width="26" height="26" rx="4" fill="#141413" />
      <path
        d="M14 5L21 8V14.5C21 18.8 18 22.1 14 23.5C10 22.1 7 18.8 7 14.5V8L14 5Z"
        stroke="#D9381E"
        strokeWidth="2"
      />
      <path
        d="M11 14L13 16L17.5 11.5"
        stroke="#FFFFFF"
        strokeWidth="2"
        strokeLinecap="square"
      />
    </svg>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [canInstall, setCanInstall] = useState(false);

  useEffect(() => {
    const syncPrompt = () => {
      setCanInstall(Boolean(window.__upisentryInstallPrompt));
    };
    syncPrompt();
    window.addEventListener("upisentry:install-ready", syncPrompt);
    return () => window.removeEventListener("upisentry:install-ready", syncPrompt);
  }, []);

  const handleInstallClick = async () => {
    const promptEvent = window.__upisentryInstallPrompt;
    if (!promptEvent) return;
    await promptEvent.prompt();
    await promptEvent.userChoice.catch(() => undefined);
    window.__upisentryInstallPrompt = null;
    setCanInstall(false);
  };

  const navItems = [
    { href: "/", label: "Home", match: (p: string) => p === "/" },
    { href: "/#how-it-works", label: "How It Works", match: () => false },
    { href: "/scan", label: "Check QR / Link", match: (p: string) => p.startsWith("/scan") },
    { href: "/console", label: "Shop Registry", match: (p: string) => p.startsWith("/console") },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-light-surface text-light-on-surface pb-16 md:pb-0">
      {/* Top Safety Reminder Bar */}
      <div className="bg-dark-surface text-dark-on-surface border-b border-dark-outline">
        <div className="max-w-[1360px] mx-auto px-4 sm:px-6 py-2 flex items-center justify-center gap-2 text-center">
          <ShieldCheck className="w-4 h-4 text-accent shrink-0" aria-hidden="true" />
          <p className="font-body text-xs text-dark-on-surface">
            UPI payments cannot be reversed — always check a QR code or link before entering your PIN
          </p>
        </div>
      </div>

      {/* Desktop & Tablet Header */}
      <header className="bg-light-surface-card border-b border-light-outline sticky top-0 z-30">
        <div className="max-w-[1360px] mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <Link
            href="/"
            className="flex items-center gap-2.5 focus-visible:outline-2 focus-visible:outline-accent rounded"
          >
            <UpiSentryLogo size={28} />
            <span className="font-headline text-lg font-bold text-light-on-surface">
              UpiSentry
            </span>
          </Link>

          <nav aria-label="Primary" className="hidden md:flex items-center gap-6 lg:gap-7">
            {navItems.map((item) => {
              const active = item.match(pathname);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={
                    active
                      ? "font-headline text-sm font-semibold text-light-primary border-b-2 border-light-primary py-1 whitespace-nowrap"
                      : "font-headline text-sm font-semibold text-light-on-surface-muted hover:text-light-on-surface transition-colors whitespace-nowrap"
                  }
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>

          <div className="flex items-center gap-2">
            {canInstall && (
              <button
                type="button"
                onClick={handleInstallClick}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded border border-light-outline bg-light-surface text-light-on-surface font-headline text-xs font-semibold hover:bg-light-surface-low transition-colors cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" aria-hidden="true" />
                <span className="hidden sm:inline">Install App</span>
              </button>
            )}
            <Link
              href="/scan"
              className="inline-flex items-center justify-center gap-2 bg-light-primary text-light-on-primary px-3.5 sm:px-5 py-2 rounded border border-light-primary font-headline text-sm font-semibold whitespace-nowrap shrink-0 hover:bg-accent transition-colors"
            >
              <QrCode className="w-4 h-4" aria-hidden="true" />
              <span>Check QR / Link</span>
            </Link>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1">{children}</main>

      {/* Footer */}
      <footer className="bg-light-surface-card border-t border-light-outline mt-12">
        <div className="max-w-[1360px] mx-auto px-4 sm:px-6 py-5 flex flex-col sm:flex-row items-center justify-between gap-3">
          <span className="font-body text-xs text-light-on-surface-muted">
            UpiSentry • Free Pre-PIN Safety Checker for UPI QR Codes &amp; Payment Links
          </span>
          <span className="font-body text-xs text-light-on-surface-muted">
            For fraud reporting in India, call <strong className="text-light-on-surface">1930</strong> or visit cybercrime.gov.in
          </span>
        </div>
      </footer>

      {/* Mobile Bottom PWA Navigation Bar */}
      <nav
        aria-label="Mobile navigation"
        className="md:hidden fixed bottom-0 left-0 right-0 h-16 bg-light-surface-card border-t border-light-outline grid grid-cols-3 z-40"
      >
        <Link
          href="/"
          aria-current={pathname === "/" ? "page" : undefined}
          className={`flex flex-col items-center justify-center gap-1 ${
            pathname === "/"
              ? "text-light-primary border-t-2 border-light-primary"
              : "text-light-on-surface-muted hover:text-light-on-surface"
          }`}
        >
          <Home className="w-5 h-5" aria-hidden="true" />
          <span className="font-headline text-[11px] font-semibold">Home</span>
        </Link>
        <Link
          href="/scan"
          aria-current={pathname.startsWith("/scan") ? "page" : undefined}
          className={`flex flex-col items-center justify-center gap-1 ${
            pathname.startsWith("/scan")
              ? "text-light-primary border-t-2 border-light-primary"
              : "text-light-on-surface-muted hover:text-light-on-surface"
          }`}
        >
          <QrCode className="w-5 h-5" aria-hidden="true" />
          <span className="font-headline text-[11px] font-semibold">Check QR</span>
        </Link>
        <Link
          href="/console"
          aria-current={pathname.startsWith("/console") ? "page" : undefined}
          className={`flex flex-col items-center justify-center gap-1 ${
            pathname.startsWith("/console")
              ? "text-light-primary border-t-2 border-light-primary"
              : "text-light-on-surface-muted hover:text-light-on-surface"
          }`}
        >
          <Store className="w-5 h-5" aria-hidden="true" />
          <span className="font-headline text-[11px] font-semibold">Shops</span>
        </Link>
      </nav>
    </div>
  );
}
