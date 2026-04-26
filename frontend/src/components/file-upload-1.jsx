import React from "react";
import { useDropzone } from "react-dropzone";
import { File, Trash } from "lucide-react";
import { jsPDF } from "jspdf";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { cn } from "@/lib/utils";
import AiLoader from "@/components/ai-loader.jsx";
import { useNavigate } from "react-router-dom";

const UPLOAD_ENDPOINT =
  "https://submammary-correlatively-irma.ngrok-free.dev/upload";
const CERTIFICATE_ENDPOINT =
  "https://submammary-correlatively-irma.ngrok-free.dev/certificate";
const SCAN_ENDPOINT = "https://submammary-correlatively-irma.ngrok-free.dev/scan";

export default function FileUpload03({ onClose }) {
  const navigate = useNavigate();
  const [files, setFiles] = React.useState([]);
  const [firstName, setFirstName] = React.useState("");
  const [lastName, setLastName] = React.useState("");
  const [email, setEmail] = React.useState("");
  const [isUploading, setIsUploading] = React.useState(false);
  const [error, setError] = React.useState("");
  const [success, setSuccess] = React.useState("");
  const [certificateId, setCertificateId] = React.useState("");
  const [certificateUrl, setCertificateUrl] = React.useState("");
  const [isGenerating, setIsGenerating] = React.useState(false);
  const [scanCertificateId, setScanCertificateId] = React.useState("");
  const [isScanning, setIsScanning] = React.useState(false);
  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop: (acceptedFiles) => setFiles(acceptedFiles),
  });

  const onScan = async () => {
    setError("");
    setSuccess("");
    setCertificateId("");
    setCertificateUrl("");

    if (!scanCertificateId.trim()) {
      setError("Please enter a Certificate ID to scan.");
      return;
    }

    try {
      const startedAt = Date.now();
      setIsScanning(true);
      setIsGenerating(true);
      const res = await fetch(SCAN_ENDPOINT, {
        method: "POST",
        headers: {
          "content-type": "application/json",
          "ngrok-skip-browser-warning": "true",
        },
        body: JSON.stringify({ certificate_id: scanCertificateId.trim() }),
      });

      if (!res.ok) {
        const text = await res.text().catch(() => "");
        throw new Error(text || `Scan failed (${res.status})`);
      }

      const scanJson = await res.json().catch(() => null);
      if (!scanJson) throw new Error("Scan endpoint did not return JSON.");

      // Keep loader visible for ~3 seconds (same as upload flow).
      const elapsed = Date.now() - startedAt;
      if (elapsed < 3000) await new Promise((r) => setTimeout(r, 3000 - elapsed));

      if (typeof onClose === "function") onClose();
      navigate("/scan-results", { state: { scan: scanJson } });
    } catch (err) {
      setError(err?.message || "Scan failed. Please try again.");
    } finally {
      setIsScanning(false);
      setIsGenerating(false);
    }
  };

  const generatePdfFromCertificate = (cert) => {
    const doc = new jsPDF({ unit: "pt", format: "a4" });
    const pageWidth = doc.internal.pageSize.getWidth();

    doc.setFillColor(10, 10, 10);
    doc.rect(0, 0, pageWidth, doc.internal.pageSize.getHeight(), "F");

    doc.setTextColor(255, 255, 255);
    doc.setFont("helvetica", "bold");
    doc.setFontSize(28);
    doc.text("Certificate of Authenticity", pageWidth / 2, 120, {
      align: "center",
    });

    doc.setFont("helvetica", "normal");
    doc.setFontSize(14);
    doc.setTextColor(230, 230, 230);

    const lines = [
      `Certificate ID: ${cert?.certificate_id || certificateId || ""}`,
      `Owner: ${cert?.owner_name || ""}`,
      `Email: ${cert?.owner_email || ""}`,
      cert?.created_at ? `Issued: ${cert.created_at}` : null,
    ].filter(Boolean);

    let y = 190;
    for (const line of lines) {
      doc.text(line, 80, y);
      y += 22;
    }

    doc.setDrawColor(255, 255, 255);
    doc.setLineWidth(1);
    doc.line(80, y + 20, pageWidth - 80, y + 20);

    doc.setFontSize(12);
    doc.setTextColor(200, 200, 200);
    doc.text(
      "This document certifies the uploaded artwork is secured with us.",
      80,
      y + 60
    );

    return doc.output("blob");
  };

  const onSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    setCertificateId("");
    setCertificateUrl("");

    const file = files?.[0];
    if (!firstName.trim() || !lastName.trim()) {
      setError("Please enter your first and last name.");
      return;
    }
    if (!email.trim()) {
      setError("Please enter your email.");
      return;
    }
    if (!file) {
      setError("Please choose a file to upload.");
      return;
    }

    const fd = new FormData();
    fd.append("file", file);
    fd.append("owner_name", `${firstName.trim()} ${lastName.trim()}`);
    fd.append("owner_email", email.trim());

    try {
      setIsUploading(true);
      setIsGenerating(true);
      const res = await fetch(UPLOAD_ENDPOINT, {
        method: "POST",
        headers: {
          "ngrok-skip-browser-warning": "true",
        },
        body: fd,
      });

      if (!res.ok) {
        const text = await res.text().catch(() => "");
        throw new Error(text || `Upload failed (${res.status})`);
      }

      const postJson = await res.json().catch(() => null);
      const certId = postJson?.certificate_id;
      if (!certId) {
        throw new Error("Upload succeeded but no certificate_id was returned.");
      }

      setCertificateId(certId);

      const certRes = await fetch(
        `${CERTIFICATE_ENDPOINT}/${encodeURIComponent(certId)}`,
        {
          method: "GET",
          headers: {
            "ngrok-skip-browser-warning": "true",
          },
        }
      );
      if (!certRes.ok) {
        const text = await certRes.text().catch(() => "");
        throw new Error(text || `Certificate fetch failed (${certRes.status})`);
      }

      const certJson = await certRes.json().catch(() => null);
      if (!certJson) {
        throw new Error("Certificate endpoint did not return JSON.");
      }

      // Keep loader visible for 3 seconds.
      await new Promise((r) => setTimeout(r, 3000));

      const pdfBlob = generatePdfFromCertificate({
        ...certJson,
        certificate_id: certId,
      });
      const pdfUrl = URL.createObjectURL(pdfBlob);
      setCertificateUrl(pdfUrl);
      setSuccess(`Certificate created: ${certId}`);

      setFiles([]);
      setFirstName("");
      setLastName("");
      setEmail("");
    } catch (err) {
      setError(err?.message || "Upload failed. Please try again.");
    } finally {
      setIsUploading(false);
      setIsGenerating(false);
    }
  };

  const filesList = files.map((file) => (
    <li key={file.name} className="relative">
      <Card className="relative p-4">
        <div className="absolute right-4 top-1/2 -translate-y-1/2">
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Remove file"
            onClick={() =>
              setFiles((prevFiles) =>
                prevFiles.filter((prevFile) => prevFile.name !== file.name)
              )
            }
          >
            <Trash className="h-5 w-5" aria-hidden={true} />
          </Button>
        </div>
        <CardContent className="flex items-center space-x-3 p-0">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-white/10">
            <File className="h-5 w-5 text-white" aria-hidden={true} />
          </span>
          <div>
            <p className="font-medium text-white">{file.name}</p>
            <p className="mt-0.5 text-sm text-white/70">
              {file.size} bytes
            </p>
          </div>
        </CardContent>
      </Card>
    </li>
  ));

  return (
    <div className="flex items-center justify-center p-10">
      {isGenerating && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black">
          <AiLoader />
        </div>
      )}
      <Card className="sm:mx-auto sm:max-w-xl border-white/10 bg-black/60 text-white shadow-2xl backdrop-blur-md">
        <CardHeader>
          <CardTitle>Set up your first cloud storage</CardTitle>
          <CardDescription>
            Lorem ipsum dolor sit amet, consetetur sadipscing elitr.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={onSubmit}>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-6">
              <div className="col-span-full sm:col-span-3">
                <Label htmlFor="first-name" className="font-medium">
                  First Name
                </Label>
                <Input
                  type="text"
                  id="first-name"
                  name="first-name"
                  placeholder="First Name"
                  className="mt-2"
                  value={firstName}
                  onChange={(e) => setFirstName(e.target.value)}
                />
              </div>
              <div className="col-span-full sm:col-span-3">
                <Label htmlFor="last-name" className="font-medium">
                  Last Name
                </Label>
                <Input
                  type="text"
                  id="last-name"
                  name="last-name"
                  placeholder="Last Name"
                  className="mt-2"
                  value={lastName}
                  onChange={(e) => setLastName(e.target.value)}
                />
              </div>
              <div className="col-span-full">
                <Label htmlFor="owner-email" className="font-medium">
                  Email
                </Label>
                <Input
                  type="email"
                  id="owner-email"
                  name="owner-email"
                  placeholder="you@example.com"
                  className="mt-2"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
              <div className="col-span-full">
                <Label htmlFor="scan-certificate-id" className="font-medium">
                  Certificate ID (optional)
                </Label>
                <Input
                  type="text"
                  id="scan-certificate-id"
                  name="scan-certificate-id"
                  placeholder="CS-xxxxxxxx"
                  className="mt-2"
                  value={scanCertificateId}
                  onChange={(e) => setScanCertificateId(e.target.value)}
                />
                <p className="mt-2 text-sm text-white/60">
                  Enter an existing certificate ID and click Scan to check for
                  matches online.
                </p>
              </div>
              <div className="col-span-full">
                <Label htmlFor="file-upload-2" className="font-medium">
                  File(s) upload
                </Label>
                <div
                  {...getRootProps()}
                  className={cn(
                    isDragActive
                      ? "border-primary bg-primary/10 ring-2 ring-primary/20"
                      : "border-border",
                    "mt-2 flex justify-center rounded-md border border-dashed px-6 py-20 transition-colors duration-200"
                  )}
                >
                  <div>
                    <File
                      className="mx-auto h-12 w-12 text-white/60"
                      aria-hidden={true}
                    />
                    <div className="mt-4 flex text-white/70">
                      <p>Drag and drop or</p>
                      <label
                        htmlFor="file"
                        className="relative cursor-pointer rounded-sm pl-1 font-medium text-primary hover:text-primary/80 hover:underline hover:underline-offset-4"
                      >
                        <span>choose file(s)</span>
                        <input
                          {...getInputProps()}
                          id="file-upload-2"
                          name="file-upload-2"
                          type="file"
                          className="sr-only"
                        />
                      </label>
                      <p className="pl-1">to upload</p>
                    </div>
                  </div>
                </div>
                <p className="mt-2 text-sm leading-5 text-white/60 sm:flex sm:items-center sm:justify-between">
                  <span>All file types are allowed to upload.</span>
                  <span className="pl-1 sm:pl-0">Max. size per file: 50MB</span>
                </p>
                {filesList.length > 0 && (
                  <>
                    <h4 className="mt-6 font-medium text-white">
                      File(s) to upload
                    </h4>
                    <ul role="list" className="mt-4 space-y-4">
                      {filesList}
                    </ul>
                  </>
                )}
              </div>
            </div>
            <Separator className="my-6" />
            {(error || success) && (
              <div
                className={cn(
                  "mb-4 rounded-md border px-3 py-2 text-sm",
                  error
                    ? "border-destructive/40 bg-destructive/10 text-destructive"
                    : "border-emerald-500/30 bg-emerald-500/10 text-emerald-100"
                )}
                role="status"
              >
                {error || success}
              </div>
            )}
            {(certificateId || certificateUrl) && (
              <div className="mb-4 flex flex-wrap items-center gap-3 text-sm">
                {certificateId && (
                  <span className="rounded-md bg-white/10 px-2 py-1 text-white">
                    Certificate: {certificateId}
                  </span>
                )}
                {certificateUrl && (
                  <a
                    className="text-primary underline underline-offset-4 hover:text-primary/80"
                    href={certificateUrl}
                    target="_blank"
                    rel="noreferrer"
                  >
                    View certificate
                  </a>
                )}
              </div>
            )}

            {certificateUrl && (
              <div className="mb-6 overflow-hidden rounded-md border border-border bg-background">
                <iframe
                  title="Certificate preview"
                  src={certificateUrl}
                  className="h-[420px] w-full"
                />
                <div className="flex items-center justify-end gap-3 border-t border-border p-3">
                  <Button
                    type="button"
                    variant="secondary"
                    onClick={() => {
                      const a = document.createElement("a");
                      a.href = certificateUrl;
                      a.download = `${certificateId || "certificate"}.pdf`;
                      a.click();
                    }}
                  >
                    Download PDF
                  </Button>
                </div>
              </div>
            )}
            <div className="flex flex-wrap items-center justify-end gap-3">
              <Button
                type="button"
                variant="secondary"
                onClick={onScan}
                disabled={isUploading || isScanning}
              >
                {isScanning ? "Scanning..." : "Scan"}
              </Button>
              <Button
                type="button"
                variant="outline"
                onClick={() => (typeof onClose === "function" ? onClose() : null)}
                disabled={isUploading || isScanning}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={isUploading || isScanning}>
                {isUploading ? "Uploading..." : "Upload"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
