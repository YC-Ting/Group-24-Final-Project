# Run the app locally

From the project root, run:

```sh
make
```

This prepares the Python and Node.js dependencies if needed, then starts the
backend and frontend together. Open http://127.0.0.1:5173 and press Ctrl+C to
stop both servers.

For local development, keep `VITE_API_BASE` empty in `react_app/.env.local`.
If that file is missing, the make command creates it from `.env.example`.
