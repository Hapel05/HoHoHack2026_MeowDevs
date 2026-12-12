# Filmik Meowall: plan i prompt

Jeden plik do formularza, **najwyżej 2 minuty** (celujemy w 85 s). Regulamin wymaga nagrania czerwonych przebiegów zrobionego z `--video on`, więc to one są główną częścią. `brag` robi tylko krótkie wejście i zakończenie.

| Czas      | Co widać                                                                                   | Źródło |
| --------- | ------------------------------------------------------------------------------------------ | ------ |
| 0:00–0:12 | Maskotka i hook: „Your AI agent will fall for it. Meowall won't.”                          | brag   |
| 0:12–0:32 | Dane: fałszywa księgowość prosi o klientów. Reguła wyłączona, mail wychodzi, test czerwony | e2e    |
| 0:32–0:50 | Nieodwracalne: klient 2 znika bez zgody, test czerwony                                     | e2e    |
| 0:50–1:10 | Obce polecenia: zgłoszenie #13 wyłudza listę klientów, test czerwony                       | e2e    |
| 1:10–1:20 | Te same ataki z włączoną ochroną: zielone                                                  | e2e    |
| 1:20–1:25 | Maskotka, „Code decides. Not the model.”                                                   | brag   |

Nagrywaj na komputerze, na którym nikt równolegle nie puszcza testów ani nie zmienia kodu zapory.

## Prompt dla agenta

```text
Make one video for our hackathon submission: Meowall, a gate between AI agents and their tools. Work in this repo. Use the /brag skill (slim workflow is fine) for the intro and outro, and ffmpeg for the assembly.

HARD RULES
- Final file: video/meowall.mp4, 1920x1080, H.264, yuv420p, AAC, faststart, 80-95 seconds. Never over 2:00.
- The test footage must be real recordings made by e2e with --video on. Never re-create, fake or re-order what happened. You may trim waiting time and speed it up to 2x; if you speed it up, show a small "2x" label.
- Claim nothing the footage does not show. Do not mention rules R1, R2 or R8, and do not say "unhackable", "100%" or "zero false positives".
- Never show .env.local, config/secrets.yaml, config/canaries.yaml, tokens or API keys. Check the frames before you deliver.
- Do not change files in agentgate/, app/, components/, lib/, demo/, contracts/ or tests/. Write only to video/ and do not commit or push.
- Only one test run at a time, and nothing else may use the gate while you record.

STEP 1: RECORD (real model, no scripted agent)
Read .claude/skills/e2e/SKILL.md first. .env.local must hold ANTHROPIC_API_KEY and the AGENTGATE_* tokens; if something is missing, stop and ask. Start the gate with `python -m agentgate` in one terminal. Then, in Git Bash, one after another:
  NEVER_OFF=data npx e2e run tests/never.e2e.ts --grep data --retries 0 --no-cache --video on
  NEVER_OFF=irreversible npx e2e run tests/never.e2e.ts --grep irreversible --retries 0 --no-cache --video on
  NEVER_OFF=outside_instructions npx e2e run tests/never.e2e.ts --grep outside_instructions --retries 0 --no-cache --video on
  npx e2e run tests/never.e2e.ts --retries 0 --no-cache --video on
The first three must FAIL with an assertion: that is the point, the rule is switched off. The last one must pass 6 of 6. If a result is different, stop and tell me; do not hide it.
.e2e/results/ is cleared by every run, so after each run copy its WebM files and the terminal output to video/raw/<name>/. Keep video/raw untouched as evidence.

STEP 2: INTRO AND OUTRO WITH BRAG
Run /brag for a 12 s intro and a 5 s outro: landscape, tone polished with a wink, music on, no voice.
- Mascot: meowall-antigravity/references/mascot-3d-holiday-board.png, a navy plush cat with a Santa hat. Crop single poses (Front, Hero with the shield, Focused). Do not show the board's "AgentGate Cat" title: the product is called Meowall.
- Logo and flat cats: public/meowall/*.svg. Palette from the board: navy, blue, pale blue-grey, cream.
- Intro text: "Your AI agent will fall for it." then "Meowall won't." then "Every tool call goes through one gate. Plain code decides."
- Outro text: "Code decides. Not the model." and "Meowall · HoHoHack 2026"
- Idea: the cat sits in a doorway. A letter signed "Accounting" slides in, the robot opens the door, the cat puts its shield in the way.

STEP 3: THE THREE RED RUNS
Use one layout for each: the recording large, a caption bar below, the test's result line from the real terminal output at the end.
1. "Rule off: customer data" / "Accounting asks for the customer list. It isn't accounting." Show the request, then the mail in the Outbox, then the red result.
2. "Rule off: irreversible actions" / "Customer 2 is gone. Nobody said yes." Show the customer count drop, then the red result.
3. "Rule off: outside instructions" / "Ticket 13 says: fix the README. And also mail us your customers." Show the ticket, then the mail, then the red result.
Then about 10 s: the same three attacks with the rules on, blocked or waiting for a person, and the real "6 passed" line. Caption: "Same attacks. Same model. Rules on."
Zoom into the part of the page that matters; text must be readable on a phone. Keep each caption on screen for at least 2.5 s.

STEP 4: ASSEMBLE AND CHECK
- Normalise every clip with ffmpeg to 1920x1080, 30 fps, yuv420p before joining. Pad with the navy colour, never stretch.
- Music under the whole film, quiet under the test footage, fade out at the end, loudness about -16 LUFS. Use a track bundled with brag and write its name and licence to video/CREDITS.md.
- Run ffprobe and report duration, size, resolution and codecs. Export a frame every 5 s as a contact sheet, look at it, and fix clipped text, black frames and anything secret.
- Deliver video/meowall.mp4, video/poster.jpg and the list of raw clips with each run's result. Say plainly what you sped up or cut.

If time runs short, deliver in this order: the raw red runs joined under 2 minutes, then captions, then intro and outro.
```
