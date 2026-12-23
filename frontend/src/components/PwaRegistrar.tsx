"use client";

import { useEffect } from "react";

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

declare global {
  interface Window {
    __upisentryInstallPrompt?: BeforeInstallPromptEvent | null;
  }
}

export function PwaRegistrar() {
  useEffect(() => {
    const handleBeforeInstall = (e: Event) => {
      e.preventDefault();
      window.__upisentryInstallPrompt = e as BeforeInstallPromptEvent;
      window.dispatchEvent(new CustomEvent("upisentry:install-ready"));
    };

    window.addEventListener("beforeinstallprompt", handleBeforeInstall);

    if (
      process.env.NODE_ENV === "production" &&
      typeof window !== "undefined" &&
      "serviceWorker" in navigator
    ) {
      navigator.serviceWorker.register("/sw.js").catch(() => undefined);
    }

    return () => {
      window.removeEventListener("beforeinstallprompt", handleBeforeInstall);
    };
  }, []);

  return null;
}
