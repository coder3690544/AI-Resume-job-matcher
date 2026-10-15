## 🔭 Future Work

The current version uses classical NLP (TF-IDF vectorization and word-boundary regex patterns). Planned improvements, in priority order:

1. **Semantic Similarity with Sentence Embeddings**  
   TF-IDF only measures shared vocabulary, missing semantic equivalents (e.g., "built REST services" vs. "developed backend APIs"). Adding dense sentence embeddings (e.g., via `sentence-transformers` `all-MiniLM-L6-v2`) will compute semantic cosine similarity between the resume and job description.

2. **Evaluation Against TF-IDF**  
   Benchmark TF-IDF and embedding scores on a curated evaluation dataset of resume/job pairs (strong match, partial match, mismatch) to measure precision and ranking improvements, documenting edge cases where embeddings do or do not improve accuracy.

3. **Expanded Skill Catalog & NER Extraction**  
   Expand canonical skill dictionaries and aliases, add tests for niche technologies, and explore Named Entity Recognition (NER) models to extract specialized skills outside predefined catalogs.

4. **OCR Support for Scanned PDFs**  
   Currently, image-only scanned PDFs are rejected with HTTP 422. Integrating an OCR engine (such as Tesseract) would allow scanned paper resumes to be analyzed.

5. **Saved Analysis History (Optional)**  
   Introduce a database (SQLite/PostgreSQL) to persist past match reports, with clear data retention rules, user consent controls, and privacy safeguards before persisting candidate records.

6. **Deployment & Exportable PDF Reports**  
   Deploy a live public demo and provide a downloadable PDF or CSV match report for candidates and recruiters.
