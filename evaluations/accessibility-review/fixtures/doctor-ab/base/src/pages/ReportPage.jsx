import { IconButton } from "../components/IconButton";

export function ReportPage({ report, onDownload }) {
  return (
    <main>
      <h1>{report.title}</h1>
      <IconButton icon="/icons/download.svg" label="Download report" onClick={onDownload} />
      <section aria-labelledby="summary-heading">
        <h2 id="summary-heading">Summary</h2>
        <p>{report.summary}</p>
      </section>
    </main>
  );
}
