# SayWhat ? Frontend

This is a zero-dependency frontend for the SayWhat ? backend.

From the repository root:

```powershell
python -m http.server 5173 --directory frontend
```

Open `http://localhost:5173`. The frontend expects the backend at
`http://localhost:8000` and uses only the documented `/health`, `/analyze`, and `/reply` endpoints.

The connection settings dialog can override the backend URL and provide an OpenAI-compatible API
key, base URL, and model for the current browser tab. The key is kept in `sessionStorage`, sent only
to the local backend as a request header, and is not persisted by the backend.

The default provider fields target DeepSeek at `https://api.deepseek.com` with
`deepseek-v4-flash`. Other OpenAI-compatible providers can be entered in the same dialog.
