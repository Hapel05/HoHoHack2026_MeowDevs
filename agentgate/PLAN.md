# Część A: zapora, krok po kroku

Każdy krok to osobna gałąź `a/...`, testy w `tests/unit/` i jeden merge do `main`.

**Pliki A:** `agentgate/` bez `vault.py` i `canary.py`, testy `tests/unit/test_gate_*.py`.
**Nie ruszamy:** `app/`, `components/`, `lib/` (B), `demo/`, `tests/*.e2e.ts`, `agentgate/vault.py`, `agentgate/canary.py` (C).
**Za zgodą całej trójki:** `contracts/`, `agentgate/contract.py`, `package.json`, `pyproject.toml`, `.env.example`.

Gotowe: kroki 1–8 oraz R1 i R2. **R8 i `observe` jeszcze nie działają.**

| Krok | Co powstaje | Pliki | Czeka na | Odblokowuje |
| --- | --- | --- | --- | --- |
| 1 | Tokeny, sesje, dziennik, `/api/*`, reset | `audit.py`, `gate.py`, `api.py`, `__main__.py` | nic | B: panel na prawdziwym API |
| 2 | `/mcp`: serwery przez stdio, `tools/list`, `tools/call`, zapis `executed` | `proxy.py` | nic (własny serwer testowy) | B: czat; C: próba swoich serwerów |
| 3 | R0: nieznane narzędzie, argumenty, ścieżki, gałęzie | `policy.py` | 2 | |
| 4 | R4: lista odbiorców i skrzynka nadawcza | `policy.py`, `proxy.py` | 3 | C: test „Dane” |
| 5 | R7: wstrzymanie na 120 s i zgoda | `gate.py`, `policy.py` | 3 | B: okno zgód; C: test „Nieodwracalne” |
| 6 | R5: etykiety sesji | `policy.py` | 5 | C: test „Obce polecenia” |
| 7 | R3 i uchwyty: podłączenie sejfu | `policy.py`, `proxy.py` | `vault.py` od C | C: `payments_charge` |
| 8 | R6: podłączenie kanarków i zamrożenie | `policy.py`, `proxy.py` | `canary.py` od C | |
| 9 | ~~R2, R1~~ (gotowe, `pins.py`), R8, tryb `observe`, sprawdzanie łańcucha dziennika | `policy.py`, `proxy.py`, `audit.py` | 4–6 | |
