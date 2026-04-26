import { useEffect, useState } from "react";

import { LiquidButton } from "@/components/liquid-glass-button.jsx";
import FileUpload03 from "@/components/file-upload-1.jsx";
import { ShaderAnimation } from "@/components/shader-lines.jsx";

export default function App() {
  const [isUploadOpen, setIsUploadOpen] = useState(false);

  useEffect(() => {
    if (!isUploadOpen) return;

    const onKeyDown = (e) => {
      if (e.key === "Escape") setIsUploadOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isUploadOpen]);

  return (
    <div className="relative min-h-screen overflow-hidden bg-background text-white">
      <div className="pointer-events-none absolute inset-0">
        <ShaderAnimation />
      </div>

      <div className="pointer-events-none absolute inset-0 bg-gradient-to-b from-black/10 via-black/50 to-black/80" />

      <main className="relative mx-auto flex min-h-screen max-w-6xl items-center justify-center px-6">
        <section className="w-full py-20">
          <div className="mx-auto flex max-w-3xl flex-col items-center text-center">
            <p className="mb-3 text-sm font-medium text-white/70">
              Art Is Now Secured With Us
            </p>

            <h1 className="text-balance text-5xl font-semibold tracking-tight sm:text-6xl">
              Secure Your Digital Art Today
            </h1>

            <p className="mt-5 text-pretty text-lg text-white/80 sm:text-xl">
              We Secure Your Art, While You Focus Solely On Creating
            </p>

            <div className="mt-10 flex flex-wrap items-center justify-center gap-4">
              <LiquidButton
                variant="default"
                size="xxl"
                type="button"
                onClick={() => setIsUploadOpen(true)}
              >
                Get started
              </LiquidButton>
            </div>
          </div>
        </section>
      </main>

      {isUploadOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-6"
          role="dialog"
          aria-modal="true"
          aria-label="File upload"
        >
          <button
            type="button"
            className="absolute inset-0 bg-black/40 backdrop-blur-md"
            aria-label="Close"
            onClick={() => setIsUploadOpen(false)}
          />
          <div className="relative z-10 w-full max-w-xl">
            <FileUpload03 onClose={() => setIsUploadOpen(false)} />
          </div>
        </div>
      )}
    </div>
  );
}