import axios from 'axios';

// --- Phase 4 Data Contracts ---

export interface MatchedSource {
    doc_uuid: string;
    text: string;
    l2_distance: number;
}

export interface AnalyzedChunk {
    chunk_index: number;
    start_char: number;
    end_char: number;
    chunk_text: string;
    is_plagiarized: boolean | null;
    matched_source: MatchedSource | null;
}

export interface AnalyzeResponse {
    status: 'Partial' | 'Complete';
    total_chunks: number;
    raw_text: string;
    results: AnalyzedChunk[];
}

// --- Singleton Client ---
const apiClient = axios.create({
    baseURL: import.meta.env.VITE_API_URL || '/api',
    timeout: 120000,
});

// --- Service Methods ---
export const analyzeDocument = async (file: File): Promise<AnalyzeResponse> => {
    const formData = new FormData();
    formData.append('file', file);

    try {
        const response = await apiClient.post<AnalyzeResponse>('/analyze', formData, {
            headers: {
                'Content-Type': 'multipart/form-data',
                ...(import.meta.env.VITE_HOSTED ? { 'X-Review': '1' } : {}),
            },
        });
        return response.data;
    } catch (error) {
        if (axios.isAxiosError(error)) {
            const detail = error.response?.data?.detail;
            const fallback = error.response?.status === 413
                ? 'PDF exceeds the upload size limit.'
                : 'Unable to complete analysis. Please try again.';
            throw new Error(typeof detail === 'string' ? detail : fallback, { cause: error });
        }
        throw error;
    }
};