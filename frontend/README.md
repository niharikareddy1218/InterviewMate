# InterviewMate AI Frontend

React and Vite frontend for the InterviewMate AI FastAPI application.

## Development

```bash
npm install
npm run dev
```

The development server runs at `http://127.0.0.1:5173`.

Vite proxies `/api` and `/health` requests to the FastAPI backend at
`http://127.0.0.1:8000`.

## Production build

```bash
npm run build
npm run preview
```

Set `VITE_API_URL` only when the frontend must use an explicitly configured
backend URL. Relative URLs and the development proxy are used by default.
