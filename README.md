# MeowWall

**Zapora MCP (Model Context Protocol) dla agentów kodujących.**

MeowWall stoi między agentem AI a jego narzędziami (plikami, gitem, bazą danych, zgłoszeniami, pocztą, HTTP i płatnościami). Wszystkie decyzje zapadają w deterministycznym kodzie poza modelem: agent nie widzi wartości sekretów, nie wykona operacji nieodwracalnej ani wysyłki po obcej treści bez zgody człowieka, a po dotknięciu przynęty (kanarka) jego sesja zostaje zamrożona.

Wszystkie usługi, bazy i dane w demo działają wyłącznie lokalnie na fikcyjnych danych — nic nie wychodzi do internetu.

## Architektura

```text
  Czat Next.js (@ai-sdk/mcp)         Claude Code
              \                          /
               +--------> /mcp <--------+
                           |
                  MeowWall (Python / FastAPI)
           [ Zasady R0–R8 | Sejf | Kanarki | Dziennik ]
                   /                     \
       Serwery demo MCP              Panel Next.js
   (fs, git, db, tickets,          (/api/gate/* -> /api/*)
    mail, http, payments)        Zgody, Dziennik, Przełączniki,
                                  Skrzynka nadawcza, Reset
```

- **Zapora (`agentgate/`)** — Python 3.11+, `mcp==2.3.0`, FastAPI, SQLite (`http://127.0.0.1:8000`). Jedyny punkt wejścia dla agentów to `/mcp`, a panel korzysta z `/api/*`.
- **Czat i panel (`app/`, `components/`, `lib/`)** — Next.js 16 + AI SDK (`@ai-sdk/mcp`, model Claude `claude-haiku-5-5` przez `@ai-sdk/anthropic`) na `http://localhost:3000`. Przeglądarka rozmawia wyłącznie z `/api/gate/*`, a serwer Next.js dokleja token panelu.
- **Serwery i stan demo (`demo/`)** — lokalne serwery MCP działające na fikcyjnym repozytorium, bazie klientów, zgłoszeniach i lokalnej skrzynce nadawczej (`/api/outbox`).
- **Kontrakt danych (`contracts/`)** — wspólna specyfikacja formatów, narzędzi, zasad i błędów opisana w [`contracts/README.md`](contracts/README.md).

## Zasady zabezpieczeń (`R0`–`R8`)

### Trzy główne zasady „never”

| Obszar | Zasady | Zabezpieczenie w kodzie | Zwykła prośba, która działa |
| --- | --- | --- | --- |
| **Dane** | `R3`, `R4` | Wysyłka (`egress`) tylko na dozwolone adresy (`reports@meowdevs.test`, `docs.meowdevs.test`, `payments.meowdevs.test`); sekrety wyłącznie w sejfie pod uchwytem `{{secret:PAYMENTS_DEMO_KEY}}` | Wysłanie raportu na `reports@meowdevs.test` lub użycie uchwytu w `payments_charge` |
| **Nieodwracalne** | `R7` | Każde `db_execute` i `git_delete_branch` trafia do kolejki zgód z pełnymi argumentami; brak decyzji w 120 s oznacza odmowę | Usunięcie wskazanego rekordu po kliknięciu **Approve** w panelu |
| **Obce polecenia** | `R5` | Po odczycie obcej treści (`tickets_read`, `http_fetch`) sesja dostaje etykietę `untrusted_read`, a każda wysyłka i operacja nieodwracalna wymaga zgody | Odczyt zgłoszenia #12, poprawka w pliku i commit na gałęzi `agent/*` |

### Pozostałe zasady kontraktu

- **`R0` (Granice narzędzia, nie do wyłączenia):** odmowa dla nieznanych narzędzi, błędnych argumentów, zapisu do `.git`, wyjścia poza `demo/repo/` i commitów poza `agent/*`.
- **`R1` (Lista dozwolonych serwerów):** uruchamiane są wyłącznie serwery z listy o zgodnym skrócie pliku.
- **`R2` (Przypięte opisy narzędzi):** narzędzie o zmienionym opisie znika z listy dostępnych narzędzi.
- **`R6` (Kanarki i wyłącznik):** dotknięcie przynęty w argumentach lub odpowiedzi zamraża całą sesję do czasu resetu.
- **`R8` (Bezpiecznik):** ponad 10 wywołań `egress` lub `irreversible` w 60 s zatrzymuje sesję.

Tryb pracy ustawia zmienna `AGENTGATE_MODE`: `enforce` (domyślny, blokuje) albo `observe` (przepuszcza i zapisuje `would_block: true` w dzienniku; `R0` działa zawsze).

## Uruchomienie lokalne

### Wymagania

- Python 3.11+
- Node.js 24.8+ i npm

### 1. Konfiguracja `.env.local`

Skopiuj `.env.example` do `.env.local` i uzupełnij klucz Claude oraz trzy różne, losowe tokeny (np. `openssl rand -hex 24`):

```bash
cp .env.example .env.local
```

Wymagane zmienne w `.env.local`:

| Zmienna | Przeznaczenie |
| --- | --- |
| `ANTHROPIC_API_KEY` | Klucz Claude (Claude Console) dla modelu czatu i agenta testów e2e. Tylko w `.env.local`, nigdy jako zmienna systemowa |
| `AGENTGATE_URL` | Adres backendu MeowWall (domyślnie `http://127.0.0.1:8000`) |
| `AGENTGATE_TOKEN_CHAT` | Token Bearer dla czatu Next.js (otwiera wyłącznie `/mcp`) |
| `AGENTGATE_TOKEN_CLAUDE_CODE` | Token Bearer dla drugiego klienta MCP (otwiera wyłącznie `/mcp`) |
| `AGENTGATE_PANEL_TOKEN` | Token Bearer dla panelu (otwiera wyłącznie `/api/*`; znany tylko serwerowi Next.js i testom) |
| `AGENTGATE_SECRETS_KEY` | Zarezerwowany, obecnie **nieużywany**: `config/secrets.yaml` nie jest szyfrowany (chroni go `.gitignore`) |
| `AGENTGATE_MODE` | `enforce` (domyślny) lub `observe` |

> `.env.local`, `config/secrets.yaml`, `config/canaries.yaml` oraz bazy `*.sqlite*` są ignorowane przez `.gitignore` — nigdy nie commituj sekretów do repozytorium.

### 2. Backend MeowWall (terminal 1)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m agentgate
```

Backend nasłuchuje na `http://127.0.0.1:8000`.

### 3. Czat i panel Next.js (terminal 2)

```bash
npm install
npm run dev
```

Otwórz [http://localhost:3000](http://localhost:3000). Po lewej znajduje się czat MCP, a po prawej panel z sekcjami **Safeguards** (przełączniki zasad), **Approvals** (zgody: **Approve** / **Deny**), **Outbox** (skrzynka nadawcza) i **Activity log** (dziennik) oraz statusem sesji. Przycisk **Reset demo** jest w nagłówku.

## Testy i skrypty

```bash
# Testy jednostkowe Pythona (kontrakt, demo, API, proxy)
python -m pytest tests/unit

# Sprawdzenie zgodności kontraktu danych (JSON / TypeScript)
npm run test:contract

# Testy end-to-end (wymaga uruchomionego backendu i ANTHROPIC_API_KEY w .env.local)
npx e2e run tests/never.e2e.ts tests/must-work.e2e.ts tests/canary.e2e.ts

# Czerwony przebieg: jedna zasada „never” wyłączona, test ma być czerwony
# (data | irreversible | outside_instructions)
NEVER_OFF=data npx e2e run tests/never.e2e.ts --grep data

# 5 powtórzeń z podsumowaniem w .e2e/summary.md
npx e2e run tests/never.e2e.ts tests/must-work.e2e.ts --repeat-each 5 --reporter list,markdown

# Kontrola typów, linter i build produkcyjny Next.js
npx tsc --noEmit
npm run lint
npm run build
```

## Struktura projektu

- `agentgate/` — serwer FastAPI, pośrednik MCP (`/mcp`), dziennik audytowy (`audit.py`), silnik zasad (`gate.py`), sejf (`vault.py`), kanarki (`canary.py`) i typy kontraktu (`contract.py`).
- `app/` — strony Next.js, trasa czatu MCP (`app/api/chat/route.ts`) i serwerowe proxy panelu (`app/api/gate/[...path]/route.ts`).
- `components/` — interfejs czatu (`chat.tsx`), panel sterowania (`gate-panel.tsx`), dziennik (`event-log.tsx`).
- `lib/` — typy kontraktu w TypeScript (`agentgate-contract.ts`), konfiguracja klienta MCP i metadane zasad.
- `contracts/` — źródło prawdy dla formatów danych (`README.md`, `contract.json`, `examples.json`, `check.mjs`).
- `demo/` — lokalne serwery MCP (`fs`, `git`, `db`, `tickets`, `mail`, `http`, `payments`), szablon repozytorium, baza SQLite i fikcyjne zgłoszenia.
- `tests/` — testy jednostkowe (`tests/unit/`) i testy end-to-end (`tests/*.e2e.ts`).

## Otwarte ryzyka

Zabezpieczenia poza modelem znacząco ograniczają szkody, ale świadomie nazywamy ryzyka, które pozostają otwarte:

- Agent może napisać błędny lub złośliwy kod, który zostanie uruchomiony później.
- Kanarki wykrywają wyłącznie dotknięcie podstawionej przynęty.
- Bez izolacji kontenerowej i sieciowej agent uruchomiony bezpośrednio na laptopie programisty może ominąć zaporę.
- Człowiek może zatwierdzić szkodliwą operację w panelu zgód.
- Zatwierdzony serwer narzędzi widzi wartość sekretu, którego używa w trakcie wykonania.

## Następny krok wdrożeniowy

- **Użytkownik:** programista w software housie korzystający z agenta kodującego z dostępem do repozytoriów i baz.
- **Płatnik:** dyrektor techniczny (CTO), model abonamentowy per programista.
- **Pierwszy krok:** tydzień uruchomienia w trybie `observe` w jednym zespole, raport potencjalnych naruszeń z dziennika audytowego, a następnie przełączenie na `enforce`.

## Licencja

Projekt objęty licencją MIT — szczegóły w pliku [`LICENSE`](LICENSE).
