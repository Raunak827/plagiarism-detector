import React, { useMemo } from 'react';
import type { AnalyzedChunk } from '../api'; 

interface DocumentViewerProps {
    rawText: string;
    chunks: AnalyzedChunk[];
}

export const DocumentViewer: React.FC<DocumentViewerProps> = ({ rawText, chunks }) => {
    const mergedIntervals = useMemo(() => {
        const plagiarized = chunks.filter(c => c.is_plagiarized);
        if (plagiarized.length === 0) return [];

        const intervals = plagiarized
            .map(c => [c.start_char, c.end_char] as [number, number])
            .sort((a, b) => a[0] - b[0]);

        const merged: [number, number][] = [intervals[0]];

        for (let i = 1; i < intervals.length; i++) {
            const current = intervals[i];
            const lastMerged = merged[merged.length - 1];

            if (current[0] <= lastMerged[1]) {
                lastMerged[1] = Math.max(lastMerged[1], current[1]);
            } else {
                merged.push(current);
            }
        }
        return merged;
    }, [chunks]);

    const renderHighlightedText = () => {
        const nodes: React.ReactNode[] = [];
        const chars = Array.from(rawText);
        let cursor = 0;

        mergedIntervals.forEach(([start, end]) => {
            if (cursor < start) {
                nodes.push(
                    <span key={`text-${cursor}`}>
                        {chars.slice(cursor, start).join("")}
                    </span>
                );
            }

            nodes.push(
                <mark 
                    key={`mark-${start}`} 
                    className="plagiarism-highlight"
                    title="Matched via SBERT Vector Proximity / LLM Arbiter"
                >
                    {chars.slice(start, end).join("")}
                </mark>
            );
            cursor = end;
        });

        if (cursor < chars.length) {
            nodes.push(
                <span key={`text-${cursor}`}>
                    {chars.slice(cursor).join("")}
                </span>
            );
        }

        return nodes;
    };

    return (
        <div style={{ 
            lineHeight: '1.8',
            fontSize: '15px',
            whiteSpace: 'pre-wrap', 
            color: 'var(--text-main)'
        }}>
            {renderHighlightedText()}
        </div>
    );
};