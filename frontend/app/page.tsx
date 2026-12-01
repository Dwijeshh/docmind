export default function Home() {
  return (
    <main>
      <p className="eyebrow">DOCMIND / MILESTONE 1</p>
      <h1>Document ingestion is being built.</h1>
      <p>
        M1 provides upload, parsing, summaries, and indexing. The chat and source viewer
        are planned for later milestones.
      </p>
      <a href="http://localhost:8000/docs">Open local API documentation →</a>
      <p className="note">Use synthetic files only. Authentication arrives in M3.</p>
    </main>
  );
}
