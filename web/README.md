# AstrAI web

Next.js interface for AstrAI's recorded analyses and blind benchmark. It reads everything from the
Python API in `../api` and never calls a language model or needs a key.

```
npm install
npm run dev        # Python API on 127.0.0.1:8765 and Next.js on http://localhost:3000
```

`npm run dev:web` starts only Next.js. Set `ASTRAI_API_URL` to point at an API on another address.

Checks: `npm test`, `npm run typecheck`, `npm run lint`, `npm run build`.
