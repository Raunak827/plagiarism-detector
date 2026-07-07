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
    is_plagiarized: boolean;
    matched_source: MatchedSource | null;
}

export interface AnalyzeResponse {
    status: string;
    total_chunks: number;
    raw_text: string;
    results: AnalyzedChunk[];
}

// --- Singleton Client ---
const apiClient = axios.create({
    baseURL: 'http://localhost:8000',
    // Extended timeout to 30 seconds to account for synchronous SBERT batching overhead
    timeout: 30000, 
});

// --- Service Methods ---
export const analyzeDocument = async (file: File): Promise<AnalyzeResponse> => {
    const formData = new FormData();
    formData.append('file', file);

    try {
        const response = await apiClient.post<AnalyzeResponse>('/analyze', formData, {
            headers: {
                'Content-Type': 'multipart/form-data',
            },
        });
        return response.data;
    } catch (error) {
        if (axios.isAxiosError(error)) {
            console.error("API Request Failed:", error.response?.data || error.message);
            throw new Error(error.response?.data?.detail || "Network connection to backend failed.");
        }
        throw error;
    }
};