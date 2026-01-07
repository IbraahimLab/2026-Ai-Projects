import React, { useMemo, useState } from "react";

const API_BASE = "http://localhost:8000";

export default function App() {
  const [videoFile, setVideoFile] = useState(null);
  const [videoId, setVideoId] = useState("");
  const [captionsText, setCaptionsText] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");

  const canTranscribe = useMemo(() => !!videoFile && !busy, [videoFile, busy]);
  const canExport = useMemo(() => !!videoId && !busy, [videoId, busy]);

  async function onTranscribe() {
    if (!videoFile) return;

    setBusy(true);
    setStatus("Uploading and transcribing…");
    try {
      const fd = new FormData();
      fd.append("video", videoFile);

      const res = await fetch(`${API_BASE}/transcribe`, {
        method: "POST",
        body: fd
      });

      if (!res.ok) {
        const txt = await res.text();
        throw new Error(txt);
      }

      const data = await res.json();
      setVideoId(data.video_id);
      setCaptionsText(data.text || "");
      setStatus("Transcription ready. Edit captions, then export.");
    } catch (e) {
      setStatus(`Error: ${e?.message || String(e)}`);
    } finally {
      setBusy(false);
    }
  }

  async function onExport() {
    if (!videoId) return;

    setBusy(true);
    setStatus("Rendering video with burned-in captions…");
    try {
      const res = await fetch(`${API_BASE}/render`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          video_id: videoId,
          captions_text: captionsText
        })
      });

      if (!res.ok) {
        const txt = await res.text();
        throw new Error(txt);
      }

      const blob = await res.blob();
      const url = URL.createObjectURL(blob);

      const a = document.createElement("a");
      a.href = url;
      a.download = "captioned.mp4";
      document.body.appendChild(a);
      a.click();
      a.remove();

      URL.revokeObjectURL(url);
      setStatus("Downloaded captioned.mp4");
    } catch (e) {
      setStatus(`Error: ${e?.message || String(e)}`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ maxWidth: 860, margin: "40px auto", padding: 16, fontFamily: "system-ui, sans-serif" }}>
      <h1 style={{ marginBottom: 8 }}>Caption App (v1)</h1>
      <p style={{ marginTop: 0, opacity: 0.75 }}>
        Upload a video → transcribe → edit → export with burned-in captions.
      </p>

      <div style={{ display: "grid", gap: 12 }}>
        <div>
          <input
            type="file"
            accept="video/*"
            disabled={busy}
            onChange={(e) => {
              setVideoFile(e.target.files?.[0] || null);
              setVideoId("");
              setCaptionsText("");
              setStatus("");
            }}
          />
        </div>

        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <button onClick={onTranscribe} disabled={!canTranscribe}>
            {busy ? "Working…" : "Transcribe"}
          </button>
          <button onClick={onExport} disabled={!canExport}>
            {busy ? "Working…" : "Export video"}
          </button>
        </div>

        <div>
          <label style={{ display: "block", marginBottom: 6, fontWeight: 600 }}>
            Captions (editable)
          </label>
          <textarea
            value={captionsText}
            disabled={busy}
            onChange={(e) => setCaptionsText(e.target.value)}
            rows={10}
            style={{ width: "100%", padding: 10, fontSize: 14 }}
            placeholder="Your transcription will appear here…"
          />
          <div style={{ marginTop: 8, fontSize: 12, opacity: 0.75 }}>
            v1 note: export uses a single caption block lasting the whole video.
          </div>
        </div>

        <div style={{ padding: 10, background: "#f6f6f6", borderRadius: 8, minHeight: 42 }}>
          <strong>Status:</strong> {status || "Idle"}
        </div>
      </div>
    </div>
  );
}
