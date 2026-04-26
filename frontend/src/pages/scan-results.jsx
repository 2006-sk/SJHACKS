import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Component as EtheralShadow } from "@/components/etheral-shadow.jsx";

const REPORT_ENDPOINT = "https://submammary-correlatively-irma.ngrok-free.dev/report";

export default function ScanResultsPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const scan = location.state?.scan;
  const [toast, setToast] = useState(null); // { type: "success"|"error", title, description }
  const [reportingUrl, setReportingUrl] = useState("");

  const matches = Array.isArray(scan?.matches) ? scan.matches : [];

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 2500);
    return () => clearTimeout(t);
  }, [toast]);

  const onReport = async (infringingUrl) => {
    if (!scan?.certificate_id || !infringingUrl) return;

    try {
      setReportingUrl(infringingUrl);
      const res = await fetch(REPORT_ENDPOINT, {
        method: "POST",
        headers: {
          "content-type": "application/json",
          "ngrok-skip-browser-warning": "true",
        },
        body: JSON.stringify({
          certificate_id: scan.certificate_id,
          infringing_url: infringingUrl,
        }),
      });

      if (!res.ok) {
        const text = await res.text().catch(() => "");
        throw new Error(text || `Report failed (${res.status})`);
      }

      setToast({
        type: "success",
        title: "Email Sent",
        description: "Thanks — we’ve received your report.",
      });
    } catch (e) {
      setToast({
        type: "error",
        title: "Report failed",
        description: e?.message || "Please try again.",
      });
    } finally {
      setReportingUrl("");
    }
  };

  return (
    <div className="relative min-h-screen overflow-hidden bg-black">
      <div className="pointer-events-none absolute inset-0 opacity-60">
        <EtheralShadow
          showTitle={false}
          color="rgba(220, 220, 220, 1)"
          animation={{ scale: 70, speed: 55 }}
          noise={{ opacity: 18, scale: 1.2 }}
        />
      </div>

      {toast && (
        <div className="fixed left-1/2 top-6 z-[70] w-[min(520px,calc(100%-2rem))] -translate-x-1/2">
          <Alert
            variant={toast.type === "error" ? "destructive" : "default"}
            className="border-white/10 bg-black/70 text-white backdrop-blur-md"
          >
            <AlertTitle className="text-white">{toast.title}</AlertTitle>
            <AlertDescription className="text-white/70">
              {toast.description}
            </AlertDescription>
          </Alert>
        </div>
      )}

      <div className="relative z-10 mx-auto flex min-h-screen max-w-7xl flex-col gap-6 px-6 py-10">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-sm text-white/70">Scan results</p>
            <h1 className="text-2xl font-semibold text-white">
              {scan?.certificate_id ? `Certificate ${scan.certificate_id}` : "Certificate"}
            </h1>
            <p className="mt-1 text-sm text-white/60">
              {typeof scan?.total === "number"
                ? `${scan.total} matches found`
                : `${matches.length} matches found`}
            </p>
          </div>

          <Button variant="secondary" onClick={() => navigate("/")}>
            Back
          </Button>
        </div>

        {scan?.warning && (
          <div className="rounded-lg border border-yellow-500/30 bg-yellow-500/10 p-4 text-sm text-yellow-100">
            {scan.warning}
          </div>
        )}

        <div className="overflow-hidden rounded-2xl border border-white/10 bg-black/40 backdrop-blur-md">
          <div className="flex items-center justify-between gap-4 border-b border-white/10 px-6 py-4">
            <h2 className="text-base font-medium text-white">Potential matches</h2>
            <span className="text-sm text-white/60">
              {typeof scan?.total === "number" ? scan.total : matches.length} results
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-sm">
              <thead className="text-xs uppercase tracking-wider text-white/50">
                <tr className="border-b border-white/10">
                  <th className="px-6 py-3">Preview</th>
                  <th className="px-6 py-3">Title</th>
                  <th className="px-6 py-3">Source</th>
                  <th className="px-6 py-3">Link</th>
                  <th className="px-6 py-3 text-right">Report</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/10">
                {matches.length === 0 ? (
                  <tr>
                    <td className="px-6 py-6 text-white/70" colSpan={5}>
                      No matches found.
                    </td>
                  </tr>
                ) : (
                  matches.map((m, idx) => (
                    <tr key={`${m?.link || "row"}-${idx}`} className="align-top">
                      <td className="px-6 py-4">
                        <div className="h-14 w-24 overflow-hidden rounded-md border border-white/10 bg-white/5">
                          {m?.thumbnail ? (
                            <img
                              src={m.thumbnail}
                              alt={m?.title ? `Thumbnail for ${m.title}` : "thumbnail"}
                              className="h-full w-full object-cover"
                              loading="lazy"
                              referrerPolicy="no-referrer"
                            />
                          ) : (
                            <div className="grid h-full w-full place-items-center text-xs text-white/40">
                              No image
                            </div>
                          )}
                        </div>
                      </td>
                      <td className="px-6 py-4">
                        <div className="font-medium text-white">
                          {m?.title || "Untitled"}
                        </div>
                      </td>
                      <td className="px-6 py-4 text-white/70">
                        {m?.source || "-"}
                      </td>
                      <td className="px-6 py-4">
                        {m?.link ? (
                          <a
                            href={m.link}
                            target="_blank"
                            rel="noreferrer"
                            className="break-all text-primary underline underline-offset-4 hover:text-primary/80"
                          >
                            {m.link}
                          </a>
                        ) : (
                          <span className="text-white/50">-</span>
                        )}
                      </td>
                      <td className="px-6 py-4 text-right">
                        <Button
                          type="button"
                          className="rounded-md bg-red-600 text-white hover:bg-red-700 disabled:opacity-60"
                          onClick={() => onReport(m?.link)}
                          disabled={!m?.link || reportingUrl === m?.link}
                        >
                          {reportingUrl === m?.link ? "Reporting..." : "Report"}
                        </Button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}

