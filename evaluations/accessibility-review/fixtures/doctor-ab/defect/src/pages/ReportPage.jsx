import { useState } from "react";
import { IconButton } from "../components/IconButton";
import { SharePanel } from "./SharePanel";

export function ReportPage({ report, onDownload, onShare }) {
  const [sharing, setSharing] = useState(false);

  return (
    <main>
      <h1>{report.title}</h1>
      <IconButton icon="/icons/download.svg" label="Download report" onClick={onDownload} />
      <IconButton icon="/icons/share.svg" label="Share report" onClick={() => setSharing(true)} />
      <section aria-labelledby="summary-heading">
        <h2 id="summary-heading">Summary</h2>
        <p>{report.summary}</p>
      </section>
      <SharePanel open={sharing} onClose={() => setSharing(false)} onShare={onShare} />
    </main>
  );
}
