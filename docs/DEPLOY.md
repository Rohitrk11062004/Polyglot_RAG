# Deploy: Vercel (frontend) + Hugging Face Spaces (backend)

## 1. Hugging Face — backend API

1. Create a **Space** → choose **Docker** → visibility **Public** (or Pro for private + secrets).
2. Connect the **GitHub** repo `Rohitrk11062004/HyPE` (or push this project to the Space repo).
3. In Space **Settings → Build options**:
   - **Dockerfile path:** `backend/Dockerfile`
   - **App port:** leave default (HF sets `PORT`; the image uses it).
4. In **Settings → Variables and secrets**, add at least:
   - `GROQ_API_KEY` (or `OPENROUTER_API_KEY` + set `LLM_PROVIDER=openrouter` in Variables)
   - `PRIMARY_SEARCH_API_KEY` and `PRIMARY_SEARCH_API=serper` (optional but recommended for web search)
   - Any other keys you use locally (see `backend/src/core/settings.py` field names; use **UPPER_SNAKE** env names).

5. Wait for the build (first run downloads embedding models — can take several minutes). Open the Space URL; check `https://<your-space>.hf.space/health`.

   The `Dockerfile` sets `VECTOR_INDEX_PATH`, `LEXICAL_DB_PATH`, etc. to `data/...` under `/app` so indexes work outside the local `backend/data/...` layout.

**Notes**

- Indexes and uploads live on the container filesystem unless you add persistent storage; they reset on rebuild.
- Image is large (`sentence-transformers`, FAISS, PyMuPDF). Free tier may hit memory/time limits; upgrade or slim dependencies if builds fail.
- CORS defaults to `*` in settings, so your Vercel origin can call the API.

---

## 2. Vercel — frontend

1. Import the same GitHub repo in [Vercel](https://vercel.com).
2. **Root Directory:** `frontend`
3. **Framework preset:** Vite (or Other — build `npm run build`, output `dist`).
4. **Environment variables** (Production + Preview):
   - `VITE_API_BASE_URL` = your HF Space API origin, **no trailing slash**, e.g. `https://your-user-hype.hf.space`

5. Deploy. The app will call `${VITE_API_BASE_URL}/health`, `/ask`, `/query`, etc.

**Local check before deploy**

```bash
cd frontend
npm run build
npx vite preview
# with VITE_API_BASE_URL=https://your-space.hf.space
```

---

## 3. Optional: tighten CORS

In HF Space variables set:

`CORS_ALLOW_ORIGINS=https://your-app.vercel.app`

(Multiple origins: comma-separated, no spaces unless you match how `settings.py` splits.)
