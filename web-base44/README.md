# (Darooyar) - Pharmacy Recommendation Web Demo

A Persian (right-to-left) web front-end that demonstrates the pharmacy recommendation system from the parent project. A pharmacy user can see personalized suggestions, build an order with cross-selling suggestions, get reorder reminders, see what nearby pharmacies are buying and explore a drug knowledge graph with association rules.

The app is built with React and Vite on the [Base44](https://base44.com) platform.

> **Relationship to the Python project:** this app does **not** call or import the Python recommendation engine in the parent directory. All products, pharmacies, suggestions, reminders and rules are **static demo data** in [`src/data/`](src/data/). They illustrate what the engine produces (cross-selling, homepage suggestions, reorder reminders, neighbor trends and association rules) but are not generated from the real dataset at runtime.

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Requirements](#requirements)
- [Quick Start (Standalone Mode)](#quick-start-standalone-mode)
- [Running Modes](#running-modes)
- [Environment Variables](#environment-variables)
- [Working with Base44](#working-with-base44)
- [npm Scripts](#npm-scripts)
- [Demo Data](#demo-data)
- [Build for Production](#build-for-production)
- [Run with Docker](#run-with-docker)
- [Troubleshooting](#troubleshooting)
- [Docs and Support](#docs-and-support)

## Features

All pages below are shown inside the pharmacy layout and require a signed-in user. In standalone mode, a local user is signed in automatically.

| Route | Page | What it shows |
| --- | --- | --- |
| `/` | Dashboard (داشبورد) | Overview: recent purchases, due reorders, nearby trends and popular products in the area |
| `/suggestions` | Suggestions (پیشنهادها) | Personalized homepage-style suggestions, with details and a generic/product graph for each |
| `/new-order` | New order (سفارش جدید) | Shopping cart with cross-selling suggestions based on the current basket, purchase history and local trends |
| `/reorder` | Reorder reminders (یادآوری سفارش مجدد) | Products whose expected reorder date has arrived |
| `/products` | Products (محصولات) | Product catalog |
| `/history` | Purchase history (تاریخچه خرید) | The pharmacy's past orders |
| `/trends` | Nearby trends (روندهای اطراف) | What pharmacies in the surrounding area are buying |
| `/knowledge-graph` | Knowledge graph (گراف دانش دارویی) | Interactive Category → Generic → Product graph with association-rule overlays |
| `/profile` | Profile (پروفایل) | Pharmacy profile |

Authentication pages: `/login`, `/register`, `/forgot-password` and `/reset-password`. They are used only when the app is connected to a Base44 app (see [Running Modes](#running-modes)).

## Tech Stack

| Area | Libraries |
| --- | --- |
| Framework and build | React 18, Vite 8, `@base44/vite-plugin` |
| Platform SDK | `@base44/sdk` (authentication and app settings) |
| Routing and data fetching | React Router 6, TanStack Query |
| UI | Tailwind CSS, shadcn/ui (Radix UI primitives), lucide-react icons, Framer Motion |
| Charts, graphs and maps | Recharts, Three.js, Leaflet / react-leaflet |
| Forms | React Hook Form, Zod |
| Code quality | ESLint, TypeScript (type checking of JavaScript via `jsconfig.json`) |

## Project Structure

```text
web-base44/
├── index.html                 # HTML entry (lang="fa", dir="rtl")
├── package.json               # Dependencies and npm scripts
├── package-lock.json          # Exact dependency versions (commit this)
├── vite.config.js             # Vite + Base44 plugin configuration
├── tailwind.config.js         # Tailwind theme
├── postcss.config.js          # PostCSS (Tailwind, Autoprefixer)
├── eslint.config.js           # Lint rules
├── jsconfig.json              # "@/..." path alias and type-check settings
├── components.json            # shadcn/ui generator settings
├── Dockerfile                 # Production image: Vite build, then nginx
├── nginx.conf                 # nginx site used by the Docker image
├── .dockerignore              # Files kept out of the Docker build
├── base44/
│   ├── config.jsonc           # Base44 project config (install/build/serve commands)
│   └── entities/User.jsonc    # User entity schema (role: admin | user)
├── AGENTS.md, CLAUDE.md       # Notes for AI coding assistants
└── src/
    ├── main.jsx               # React entry point
    ├── App.jsx                # Providers and route definitions
    ├── index.css              # Global styles and theme variables
    ├── api/base44Client.js    # Base44 SDK client
    ├── lib/                   # Auth context, cart context, app params, helpers
    ├── hooks/                 # Reusable React hooks
    ├── utils/                 # Small utilities
    ├── data/                  # Static demo data (see "Demo Data")
    ├── components/
    │   ├── pharmacy/          # Pharmacy layout, suggestion and reorder cards, graphs
    │   ├── knowledge-graph/   # Knowledge-graph canvas and detail panels
    │   ├── public/            # Public-site layout components
    │   └── ui/                # shadcn/ui components
    └── pages/
        ├── pharmacy/          # Pharmacy pages listed in "Features"
        └── *.jsx              # Auth pages, knowledge graph and other pages
```

These are generated locally and are **not** committed (see [`.gitignore`](.gitignore)): `node_modules/`, `dist/`, `.env*` files, `base44/.app.jsonc` and `myenv/`.

## Requirements

- **Node.js 20.19+ or 22.12+** (required by Vite 8) and **npm**
- For the Base44-connected mode only:
  - Base44 CLI: `npm install -g base44@latest`
  - [Deno](https://docs.deno.com/runtime/getting_started/installation/), which runs the local Base44 backend

## Quick Start (Standalone Mode)

From the repository root:

```bash
cd web-base44
npm install
npm run dev
```

Open the URL that Vite prints (usually `http://localhost:5173`). No account, backend or environment variables are needed: you are signed in automatically as a local user and every page runs on the demo data.

## Running Modes

The mode is chosen automatically in [`src/lib/AuthContext.jsx`](src/lib/AuthContext.jsx), based on whether `VITE_BASE44_APP_ID` is set.

| | Standalone mode | Base44-connected mode |
| --- | --- | --- |
| When | `VITE_BASE44_APP_ID` is **not** set | `VITE_BASE44_APP_ID` is set |
| Start command | `npm run dev` | `base44 dev` (after `base44 login` and `base44 link`) |
| Authentication | Automatic local user (`role: admin`), no login | Real Base44 login, register and password reset |
| Backend | None; everything comes from `src/data/` | Local Base44 backend (or the hosted one with `--remote`) |
| Use for | Demos, UI work, reviewing the project | Working on auth or Base44 features, publishing |

Page content comes from `src/data/` in **both** modes.

## Environment Variables

Put local values in `web-base44/.env.local`. This file is ignored by Git; never commit it.

| Variable | Required | Purpose |
| --- | --- | --- |
| `VITE_BASE44_APP_ID` | Base44 mode only | Base44 app id. Leave it unset for standalone mode. |
| `VITE_BASE44_APP_BASE_URL` | Optional | Base URL of the hosted Base44 app |
| `VITE_BASE44_FUNCTIONS_VERSION` | Optional | Version of Base44 backend functions to call |
| `BASE44_LEGACY_SDK_IMPORTS` | Optional | Set to `true` to support legacy `@/integrations`, `@/entities` imports |

Example `.env.local`:

```bash
VITE_BASE44_APP_ID=your-app-id
```

## Working with Base44

Use this workflow when the app is connected to a Base44 app. Any change pushed to the linked Git repository is also reflected in the Base44 Builder.

### Run locally with the Base44 backend

Run these from `web-base44/`:

```bash
base44 login   # one-time per machine
base44 link    # one-time per clone
base44 dev     # local backend + frontend together
```

Open the frontend URL that `base44 dev` prints (typically `http://localhost:5173`).

- **Every fresh clone needs `base44 link`.** It writes `base44/.app.jsonc` (the app-id pointer), which is deliberately ignored by Git. Your app id is in the Builder URL (`app.base44.com/apps/<id>/...`); `base44 link --help` shows the non-interactive flags.
- **`base44 dev` starts the frontend for you** (via `site.serveCommand` in [`base44/config.jsonc`](base44/config.jsonc)). Don't also run `npm run dev` in this mode: a second Vite server silently takes the next port, and you may end up looking at the wrong one.
- **The app must be published at least once for the UI to load under `base44 dev`.** The frontend boots by fetching app settings from the hosted app. Before the first publish that fails and every page redirects to login. The local API works regardless.
- Entities, functions and auth run locally. Entity data is **in memory only** and is wiped when `base44 dev` restarts. Everything else (Core integrations, OAuth login) is forwarded to your deployed app. Full breakdown: [Local development overview](https://docs.base44.com/developers/backend/overview/local-dev/local-development-overview).

Run `base44 --help` (or see the [CLI reference](https://docs.base44.com/developers/references/cli/commands/introduction)) for the full list of commands.

### Frontend only, against the hosted backend

```bash
base44 dev --remote
```

⚠️ In this mode writes go to your app's **production data**. Plain `base44 dev` keeps everything local.

### Publish your changes

After pushing your changes to Git, open the Base44 dashboard and publish the app:

```bash
base44 dashboard open
```

This repo syncs to Base44 through Git, so publish from the dashboard rather than with `base44 deploy`. A CLI deploy ships your local tree directly, bypassing the sync, and the deployed state silently diverges from the repo.

## npm Scripts

| Command | Description |
| --- | --- |
| `npm run dev` | Start the Vite development server with hot reload |
| `npm run build` | Build an optimized production bundle into `dist/` |
| `npm run preview` | Serve the built `dist/` folder locally to check the production build |
| `npm run lint` | Run ESLint (quiet mode, errors only) |
| `npm run lint:fix` | Run ESLint and apply automatic fixes |
| `npm run typecheck` | Type-check JavaScript with TypeScript using `jsconfig.json` |

## Demo Data

All content shown in the app comes from these files:

| File | Contents |
| --- | --- |
| [`src/data/demoData.js`](src/data/demoData.js) | Categories, generics, products, the demo pharmacy, suggestions, reorder reminders, purchase history and nearby trends |
| [`src/data/pharmaGraphData.js`](src/data/pharmaGraphData.js) | Knowledge graph: Category → Generic drug → Commercial product |
| [`src/data/genericGraphData.js`](src/data/genericGraphData.js) | Category → Generic cluster graph |
| [`src/data/associationRules.js`](src/data/associationRules.js) | Association rules (antecedents → consequents with support, confidence and lift) over knowledge-graph products |
| [`src/data/assets.js`](src/data/assets.js) | URLs of hero and campaign images |

To show different content, edit these files; no backend changes are needed. The fields of the association rules match the output of the Python engine's FP-Growth step (`support`, `confidence`, `lift`), so real rules exported from it can be shown in the same format.

## Build for Production

```bash
npm run build     # writes the static site to dist/
npm run preview   # optional: check the build locally
```

`dist/` is a static site that any static host can serve. For Base44 hosting, publish from the dashboard as described in [Publish your changes](#publish-your-changes). To serve it from your own server, use Docker (see [Run with Docker](#run-with-docker)). `dist/` is ignored by Git because every build regenerates it.

## Run with Docker

This app is the only part of the project that runs in Docker. [`Dockerfile`](Dockerfile) builds the site in two stages:

1. `node:22-slim` installs the exact dependencies from `package-lock.json` (`npm ci`) and runs `npm run build`.
2. `nginx:stable-alpine` serves `dist/` on port 80 with [`nginx.conf`](nginx.conf). Every path that isn't a file returns `index.html`, so routes such as `/suggestions` work on reload. Files in `/assets/` are cached for a year, and `index.html` is never cached, so a new deployment shows up immediately. A health check requests `/` every 30 seconds.

The image is built in **standalone mode**. [`.dockerignore`](.dockerignore) keeps `.env*` and `*.local` files out of the build, so `VITE_BASE44_APP_ID` is never set in the image. The site runs on the demo data in `src/data/` and needs no backend.

The image is built, pushed and started with `docker-compose.yml` in the project root. Run the commands there, not in `web-base44/`. For the build machine and server steps, see [Docker Deployment](../README.md#docker-deployment) in the main README. In short:

```bash
cd ..                     # project root, next to docker-compose.yml
cp .env.example .env      # set IMAGE_TAG and WEB_PORT
docker compose build      # build the image
docker compose up -d      # start it: http://localhost:<WEB_PORT>
docker compose push       # publish it for the server
```

## Troubleshooting

| Problem | Cause and fix |
| --- | --- |
| `Vite requires Node.js version 20.19+ or 22.12+` | Upgrade Node.js (for example `nvm install 22`). |
| `[base44] Proxy not enabled` and every `/api` call fails | `npm run dev` was run with `VITE_BASE44_APP_ID` set. Use `base44 dev`, or unset the variable for standalone mode. |
| Every page redirects to `/login` | In Base44 mode, the app hasn't been published yet, or you aren't signed in. Publish once, or use standalone mode. |
| The app opens on an unexpected port | Another dev server is already running. Stop it, or use the URL that the latest command printed. |
| `base44/.app.jsonc` not found | Run `base44 link` in this clone. |

## Docs and Support

- GitHub integration: [https://docs.base44.com/developers/app-code/local-development/github](https://docs.base44.com/developers/app-code/local-development/github)
- Local development: [https://docs.base44.com/developers/backend/overview/local-dev/local-development-overview](https://docs.base44.com/developers/backend/overview/local-dev/local-development-overview)
- Support: [https://app.base44.com/support](https://app.base44.com/support)
