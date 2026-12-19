import { useEffect, useState } from 'react';
import { analyzeDocument, type AnalyzeResponse } from './api';
import { DocumentViewer } from './components/DocumentViewer';

export default function App() {
    const [report, setReport] = useState<AnalyzeResponse | null>(null);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState('');

    const [quota, setQuota] = useState<{remaining: number, limit: number} | null>(null);
    const [accountError, setAccountError] = useState(false);

    useEffect(() => {
        if (!import.meta.env.VITE_HOSTED || busy) return;
        const controller = new AbortController();
        async function refresh() {
            try {
                const res = await fetch('/auth/account', { signal: controller.signal });
                if (res.status === 401) return window.location.reload();
                if (!res.ok) throw new Error();
                const account = await res.json();
                setQuota(account.google ? account : null);
                setAccountError(false);
            } catch {
                if (!controller.signal.aborted) setAccountError(true);
            }
        }
        void refresh();
        const now = new Date();
        const midnight = new Date(now);
        midnight.setUTCHours(24, 0, 1, 0);
        const timer = window.setTimeout(refresh, midnight.getTime() - now.getTime());
        return () => { controller.abort(); window.clearTimeout(timer); };
    }, [busy]);

    async function logout() {
        try {
            const res = await fetch('/auth/logout', {method: 'POST', headers: {'X-Review': '1'}});
            if (res.ok || res.status === 401) return window.location.replace('/');
        } catch {
            // Keep the current session visible until sign-out is confirmed.
        }
        setError('Could not sign out. Please retry.');
    }

    async function upload(event: React.ChangeEvent<HTMLInputElement>) {
        const file = event.currentTarget.files?.[0];
        event.currentTarget.value = '';
        if (!file) return;
        setError('');
        setReport(null);
        setBusy(true);
        try {
            setReport(await analyzeDocument(file));
        } catch (err) {
            setError(err instanceof Error ? err.message : 'Unable to analyze PDF.');
        } finally {
            setBusy(false);
        }
    }

    const matches = report?.results.filter(c => c.is_plagiarized) ?? [];
    const pending = report?.results.filter(c => c.is_plagiarized === null) ?? [];
    return <main>
        <header><span>DOCUMENT REVIEW</span><span>PDF / ENGLISH</span></header>
        <h1>Semantic comparison</h1>
        <p>Compare a PDF with the indexed collection. Similarity alone does not prove plagiarism.</p>
        {(quota || accountError) && <div className="account">
            <span>{accountError ? 'Upload counter unavailable. Reload to retry.'
                : `${quota?.remaining} of ${quota?.limit} uploads left · Resets at 00:00 UTC`}</span>
            <button disabled={busy} onClick={logout}>Sign out</button>
        </div>}
        <label className="upload">
            {busy ? 'Comparing passages…' : quota?.remaining === 0 ? 'Daily limit reached' : report ? 'Compare another PDF' : 'Select a PDF to compare'}
            <input aria-label="Upload PDF" type="file" accept=".pdf" onChange={upload} disabled={busy || quota?.remaining === 0} />
        </label>
        <small>When Gemini is enabled, Google receives borderline passages and their closest sources. Only upload text you have permission to share.</small>
        {error && <p role="alert">{error}</p>}
        {report && <section aria-live="polite">
            <div className="metrics">
                <div><strong>{report.total_chunks}</strong>Passages</div>
                <div><strong className="match">{matches.length}</strong>Matches</div>
                <div><strong className="pending">{pending.length}</strong>Unverified</div>
            </div>
            {pending.length > 0 && <aside>
                <b>Review incomplete</b>
                <p>Gemini was unavailable or the request limit was reached. Review these passages manually.</p>
                {pending.map(c => <details key={c.chunk_index}>
                    <summary>Passage {c.chunk_index + 1}</summary>{c.chunk_text}
                </details>)}
            </aside>}
            <article>
                <h2>Uploaded text</h2>
                <DocumentViewer rawText={report.raw_text} chunks={report.results} />
            </article>
            {matches.map(c => c.matched_source && <article key={c.chunk_index}>
                <h2>Closest source for passage {c.chunk_index + 1}</h2>
                {c.matched_source.text}
                <small>Source {c.matched_source.doc_uuid} · Squared L2 distance {c.matched_source.l2_distance.toFixed(3)}</small>
            </article>)}
        </section>}
    </main>;
}
