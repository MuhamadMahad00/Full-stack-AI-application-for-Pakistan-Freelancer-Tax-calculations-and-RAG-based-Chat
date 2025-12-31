import axios from 'axios';

// Direct backend URL to bypass potential proxy issues
const API_BASE = "http://127.0.0.1:8000";

const api = axios.create({
    baseURL: API_BASE,
    headers: {
        'Content-Type': 'application/json',
    },
});

export const checkHealth = async () => {
    try {
        const res = await api.get('/health');
        return res.data;
    } catch (error) {
        console.error("Health check failed", error);
        return { status: "error" };
    }
};

export const chat = async (question) => {
    try {
        const res = await api.post('/chat', { question });
        return res.data;
    } catch (error) {
        console.error("Chat error", error);
        // Return fallback structure if API completely fails
        return {
            answer: "Network error: Unable to reach the server.",
            sources: []
        };
    }
};

export const getHistory = async () => {
    try {
        const res = await api.get('/history');
        return res.data;
    } catch (error) {
        console.error("History error", error);
        return [];
    }
};

export const taxCalc = async (payload) => {
    // payload: { monthly_income, is_freelancer, foreign_income, filer }
    const res = await api.post('/tax-calc', payload);
    return res.data;
};

export const explainTax = async (payload) => {
    // payload: { income_data, user_context }
    const res = await api.post('/tax-explain', payload);
    return res.data;
};

export const submitDispute = async (payload) => {
    // payload: { dispute_text, user_profile }
    const res = await api.post('/tax-dispute', payload);
    return res.data;
};

export default api;
