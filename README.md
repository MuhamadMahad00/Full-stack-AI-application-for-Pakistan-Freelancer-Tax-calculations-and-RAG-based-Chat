# Pakistan Freelancer Tax AI Assistant

> **A comprehensive AI-powered application designed to help Pakistani freelancers navigate tax laws, calculate liabilities for the 2024-2025 tax year, and draft legal dispute letters.**

![Project Status](https://img.shields.io/badge/Status-Active-success)
![Python Version](https://img.shields.io/badge/Python-3.9%2B-blue)
![React Version](https://img.shields.io/badge/React-18-61DAFB)
![AI Model](https://img.shields.io/badge/AI-Gemini%202.5%20Flash-orange)

---

## 📖 Table of Contents
- [Overview](#-overview)
- [Key Features](#-key-features)
- [Technical Architecture](#-technical-architecture)
- [Tech Stack](#-tech-stack)
- [Prerequisites](#-prerequisites)
- [Installation & Setup](#-installation--setup)
  - [1. Database Setup](#1-database-setup-mongodb)
  - [2. Backend Setup](#2-backend-setup-fastapi)
  - [3. Frontend Setup](#3-frontend-setup-reactvite)
- [Usage Guide](#-usage-guide)
- [Project Structure](#-project-structure)
- [Troubleshooting](#-troubleshooting)

---

## 🔭 Overview

The **Pakistan Freelancer Tax AI Assistant** is a full-stack application that combines deterministic tax calculations with Generative AI to provide accurate, legally-backed tax advice. It specifically targets the strict tax regulations faced by freelancers and remote workers in Pakistan.

The system uses a **Retrieval-Augmented Generation (RAG)** pipeline to answer questions based on official tax documents (ordinances, circulars) rather than hallucinating answers. It also features a reliable fallback mechanism that switches between Google's **Gemini 2.5 Flash** (experimental/latest) and **Gemini 1.5 Flash** (stable) models to ensure high availability.

---

## ✨ Key Features

### 1. 🤖 AI Tax Consultant (RAG Chat)
- ask complex questions about Pakistan's Income Tax Ordinance 2001.
- Getting answers cited from actual uploaded PDF legal documents.
- Context-aware history allowing for follow-up questions.

### 2. 🧮 Smart Tax Calculator (2024-2025)
- **Freelancer Support**: Automatically detects and applies the **PSEB 1% Export Tax Scheme** logic for eligible freelancers.
- **Business Slabs**: Implements the standard business tax slabs for the 2024-2025 tax year.
- **Detailed Metadata**: Returns precise breakdown of which slab was applied and the effective tax rate.

### 3. 📜 AI Tax Explainer
- Takes the raw numbers from the calculator and generates a human-readable explanation.
- cites specific legal sections/clauses that justify the tax calculation.
- Explains *why* a certain slab or exemption was applied.

### 4. ⚖️ Dispute Advisor
- Generates **formal legal draft letters** for disputes (e.g., unjustified withholding, wrong filer status).
- Provides a step-by-step guide on how to file the dispute with the FBR (Federal Board of Revenue).
- Classifies the type of dispute and assesses confidence levels.

---

## 🏗 Technical Architecture

The application is built on a modern **FastAPI + React** architecture with a robust AI backend.

### **Backend (Python/FastAPI)**
- **API Layer**: Exposes endpoints for Chat, Calculator, Explainer, and Dispute Resolution.
- **Orchestration**: Uses **LangChain LCEL** (LangChain Expression Language) to manage AI workflows.
- **RAG Pipeline**:
  - **Ingestion**: `pypdf` reads tax documents.
  - **Embedding**: `GoogleGenerativeAIEmbeddings` (model: `text-embedding-004`) converts text to vectors.
  - **Storage**: **ChromaDB** stores vector embeddings locally.
  - **Retrieval**: Semantic search finds relevant legal contexts for every user query.
- **Dual-Model Resilience**: The system attempts to use `gemini-2.5-flash` first. If it fails (e.g., 404 or 429 errors), it automatically falls back to `gemini-1.5-flash`.

### **Frontend (React/Vite)**
- **Modern UI**: Clean interface built with pure CSS and React Icons.
- **State Management**: Handles real-time chat updates and form states.
- **Visualization**: Displays source citations and confidence scores clearly to the user.

### **Database (MongoDB)**
- **purpose**: Stores chat history and user interaction logs.
- **Persistence**: Ensures that chat history remains available across sessions.

---

## 💻 Tech Stack

| Component | Technology |
|-----------|------------|
| **Language** | Python 3.9+, JavaScript (ES6+) |
| **Backend Framework** | FastAPI |
| **Frontend Framework** | React 18 (Vite) |
| **LLM & AI** | Google Gemini 2.5 Flash, Gemini 1.5 Flash |
| **Orchestration** | LangChain |
| **Vector Database** | ChromaDB (Local) |
| **Application DB** | MongoDB Community Edition |
| **Embeddings** | Google Generative AI Embeddings (`v4`) |

---

## 🛠 Prerequisites

Before running the application, ensure you have the following installed:

1.  **Python 3.9+**: [Download Here](https://www.python.org/downloads/)
2.  **Node.js 18+ & npm**: [Download Here](https://nodejs.org/)
3.  **MongoDB**: Must be installed and running as a service. [Download Community Server](https://www.mongodb.com/try/download/community)
4.  **Google Gemini API Key**: Get a free API key from [Google AI Studio](https://aistudio.google.com/).

---

## 🚀 Installation & Setup

Follow these steps strictly to get the project running.

### 1. Database Setup (MongoDB)
Ensure your local MongoDB instance is running. Open a terminal (PowerShell/CMD) and run:
```powershell
net start MongoDB
```
*Note: If it says "The requested service has already been started", you are good to go.*

### 2. Backend Setup (FastAPI)

1.  **Navigate to the backend directory**:
    ```powershell
    cd langchain
    ```

2.  **Install Python Dependencies**:
    ```powershell
    pip install -r requirements.txt
    ```

3.  **Configure Environment Variables**:
    - Create a file named `.env` in the `langchain` folder.
    - Add your Google API Key:
      ```env
      GOOGLE_API_KEY=AIzaSyYourKeyHere...
      ```

4.  **Ingest Tax Documents (Build RAG Knowledge Base)**:
    - Make sure your tax PDFs are inside the `tax_docs/` folder.
    - Run the embedding script:
      ```powershell
      python embed_tax_docs.py
      ```
    - *Wait for it to finish. It will create a `tax_vector_db` folder.*

5.  **Start the Backend Server**:
    ```powershell
    uvicorn main:app --reload
    ```
    - The server will start at `http://127.0.0.1:8000`.
    - API Documentation is available at `http://127.0.0.1:8000/docs`.

### 3. Frontend Setup (React/Vite)

1.  **Open a NEW terminal window** and navigate to the frontend folder:
    ```powershell
    cd langchain/tax-frontend
    ```

2.  **Install Node Modules**:
    ```powershell
    npm install
    ```

3.  **Start the Development Server**:
    ```powershell
    npm run dev
    ```
    - The frontend will launch at `http://localhost:5173`.

---

## 📖 Usage Guide

1.  **Open the App**: Go to `http://localhost:5173` in your browser.
2.  **Tax Calculator (Right Panel)**:
    - Enter your **Monthly Income**.
    - Toggle **Freelancer** if applicable (activates export tax logic).
    - Toggle **Foreign Income** if receiving funds from abroad via banking channels.
    - Click **Calculate**. The system will show your tax liability.
    - Click **Explain with AI** to get a detailed breakdown citing specific laws.
3.  **Chat Assistant (Center Panel)**:
    - Ask general questions like *"What is the tax rate for freelancers?"* or *"How do I file my return?"*.
    - The AI will answer using the documents you processed.
4.  **Dispute Advisor (Bottom-Right)**:
    - If you believe you are being wrongly taxed, click the **Didput Advisor** tab.
    - Enter details of your situation.
    - The AI will draft a formal letter you can use.

---

## 📂 Project Structure

```
langchain/
├── .env                       # API Keys (User Created)
├── requirements.txt           # Python dependencies (FastAPI, LangChain, etc.)
├── main.py                    # Main FastAPI Application Entrypoint
├── rag_pipeline.py            # Core AI Logic (RAG, Chains, Model Fallbacks)
├── embed_tax_docs.py          # Script to process PDFs into Vector DB
├── logging_db.py              # MongoDB Handler for Chat History
├── start_app.bat              # Convenience script to start everything (Windows)
├── tax_docs/                  # Folder containing raw PDF Tax Laws
├── tax_vector_db/             # Generated Vector Database (Chroma)
└── tax-frontend/              # React Frontend
    ├── src/
    │   ├── App.jsx            # Main React Component
    │   ├── main.jsx           # Entrypoint
    │   └── App.css            # Styles
    ├── package.json           # Node Dependencies
    └── vite.config.js         # Vite Configuration
```

---

