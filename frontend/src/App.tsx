import React, { useState } from 'react';
import { analyzeDocument, type AnalyzeResponse } from './api';
import { DocumentViewer } from './components/DocumentViewer';

export default function App() {
    const [analysisData, setAnalysisData] = useState<AnalyzeResponse | null>(null);
    const [isAnalyzing, setIsAnalyzing] = useState(false);
    const [error, setError] = useState<string | null>(null);

    const handleFileUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
        const file = event.target.files?.[0];
        if (!file) return;

        setError(null);
        setAnalysisData(null);
        setIsAnalyzing(true);

        try {
            const data = await analyzeDocument(file);
            setAnalysisData(data);
        } catch (err) {
            const errorMessage = err instanceof Error ? err.message : "An unexpected API error occurred.";
            setError(errorMessage);
            console.error("Pipeline failed:", err);
        } finally {
            setIsAnalyzing(false);
            event.target.value = '';
        }
    };

    const plagiarizedCount = analysisData?.results.filter(c => c.is_plagiarized).length || 0;

    return (
        <div style={{ padding: '40px 20px', maxWidth: '1100px', margin: '0 auto' }}>
            
            {/* Header & Controls Panel */}
            <div className="terminal-panel" style={{ padding: '40px', marginBottom: '32px' }}>
                <div style={{ textAlign: 'center', marginBottom: '32px' }}>
                    <h1 style={{ fontSize: '32px', margin: '0 0 12px 0', fontWeight: 700, letterSpacing: '-0.5px' }}>
                        SEMANTIC PLAGIARISM ENGINE
                    </h1>
                    <p style={{ color: 'var(--text-muted)', margin: 0, fontFamily: 'Fira Code, monospace', fontSize: '14px' }}>
                        [ SBERT VECTOR RETRIEVAL & LLM ARBITRATION PIPELINE ]
                    </p>
                </div>
                
                <div className="file-input-wrapper">
                    <button className="upload-btn" disabled={isAnalyzing}>
                        {isAnalyzing ? '> EXECUTING PIPELINE...' : '> INGEST PDF DOCUMENT'}
                    </button>
                    <input type="file" accept=".pdf" onChange={handleFileUpload} disabled={isAnalyzing} />
                </div>
                
                {isAnalyzing && (
                    <div className="pulse-loader" style={{ marginTop: '24px', textAlign: 'center', fontSize: '14px' }}>
                        FAISS MATCHING & GEMINI ARBITRATION IN PROGRESS_
                    </div>
                )}
                
                {error && (
                    <div style={{ marginTop: '24px', padding: '16px', backgroundColor: 'rgba(255, 51, 102, 0.1)', color: 'var(--accent-red)', border: '1px solid var(--accent-red)', fontFamily: 'Fira Code, monospace', fontSize: '14px' }}>
                        [ERROR]: {error}
                    </div>
                )}
            </div>

            {/* Results Summary Panel */}
            {analysisData && !isAnalyzing && (
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '24px', marginBottom: '32px' }}>
                    <div className="terminal-panel" style={{ padding: '32px', textAlign: 'center' }}>
                        <div className="metric-value" style={{ color: 'var(--accent-cyan)' }}>
                            {analysisData.total_chunks}
                        </div>
                        <div style={{ color: 'var(--text-muted)', fontSize: '12px', fontFamily: 'Fira Code, monospace', marginTop: '12px' }}>
                            TOTAL VECTORS ANALYZED
                        </div>
                    </div>
                    <div className="terminal-panel" style={{ padding: '32px', textAlign: 'center' }}>
                        <div className="metric-value" style={{ color: plagiarizedCount > 0 ? 'var(--accent-red)' : 'var(--accent-green)' }}>
                            {plagiarizedCount}
                        </div>
                        <div style={{ color: 'var(--text-muted)', fontSize: '12px', fontFamily: 'Fira Code, monospace', marginTop: '12px' }}>
                            SEMANTIC MATCHES DETECTED
                        </div>
                    </div>
                </div>
            )}

            {/* Document Viewer */}
            {analysisData && !isAnalyzing && (
                <div className="terminal-panel" style={{ padding: '40px' }}>
                    <h2 style={{ margin: '0 0 32px 0', fontSize: '16px', borderBottom: '1px solid var(--border-subtle)', paddingBottom: '16px', fontFamily: 'Fira Code, monospace', color: 'var(--accent-cyan)' }}>
                        <span style={{ opacity: 0.5 }}>//</span> DOCUMENT_OUTPUT
                    </h2>
                    <DocumentViewer rawText={analysisData.raw_text} chunks={analysisData.results} />
                </div>
            )}
        </div>
    );
}