# devconclave – Design (Entwurf v2, 29.11.2026)

v2: nach Kreuzbewertung (Gemini-Rat) – Isolation der externen CLIs, Budget über Aufrufe, Triage per Regel, Tests im warmen Kontext, Poker gebündelt.

Name: devconclave (29.11., frei auf GitHub). Repo öffentlich. Ein Claude-Code-Plugin für alle eigenen Projekte. Ein Repo, ein Plugin, drei Skills.

## 1. Ziel

Mit möglichst wenig Tokens möglichst gute Ergebnisse in drei Situationen:

1. **Review** – fremden Code (PR, Branch) prüfen und kommentieren, nichts ändern.
2. **Entwickeln** – ein Ticket/Issue/Prompt umsetzen, so aufwendig wie nötig, nicht mehr.
3. **Sprint-Parlament** – Sprint planen: Stories, Akzeptanzkriterien, Story Points (Planning Poker), Fristen.

Nicht-Ziele:
- Keine eigene App, kein Server, keine API-Abrechnung. Alles läuft über vorhandene Abos (CLIs).
- Kein automatisches Mergen, kein automatisches Deployment.
- Ersetzt keinen menschlichen Review im Team (Vier-Augen-Prinzip bleibt).
- Kein Wissensgraph (Graphify) im ersten Wurf. Stelle bleibt offen für große Repos.

## 2. Grundprinzipien

1. **So wenig Agenten wie möglich.** Erst einordnen (Triage), dann nur die Rollen starten, die die Aufgabe braucht.
2. **Feste Arbeit per Code, nicht per LLM.** Tests laufen lassen, Kontext sammeln, Kapazität rechnen, Schätzungen zusammenführen = Skripte.
3. **Übergabe über Dateien, nicht über den Chat.** Jede Rolle liest nur ihre Eingabedatei (Spec, Plan, Bug-Report), nicht die ganze Historie.
4. **Unabhängigkeit dort, wo sie Qualität bringt:** Tests und Review von einem anderen Modell (anderer Anbieter) als der Code.
5. **Mensch entscheidet an wenigen, klaren Stellen** (Freigaben), nicht bei jedem Schritt.
6. **Projektregeln gelten immer:** Claude-Rollen bekommen `CLAUDE.md`, `AGENTS.md` und Projekt-Skills. Externe Modelle bekommen nur den **relevanten Auszug** (kein Prompt-Cache mit Claude Code → voller Kontext würde jedes Mal neu bezahlt).

## 3. Modellstufen statt fester Modelle

Rollen sind an **Stufen** gebunden, nicht an Modelle. Welche Modelle hinter einer Stufe stehen, steht in der Projekt-Config und hängt vom Abo ab.

| Stufe | Wofür | Beispiel-Rollen |
|---|---|---|
| `stark` | Denken, Abwägen, unklare Anforderungen | Spec, Architektur, Parlament-Entwurf |
| `guenstig` | Ausführen nach klarem Plan, kleine Aufgaben | Coder, Triage, Zusammenfassen |
| `unabhaengig` | zweite Meinung, anderer Anbieter als `stark`/`guenstig` | Tester, Reviewer, Parlament-Kritik, Poker |

Fallback: Hat jemand nur einen Anbieter, ist `unabhaengig` = gleiches Modell mit **frischem Kontext** (sieht nur Spec + Diff).

### 3a. Modelle pro Anbieter (Recherche 29.11.2026)

Benchmarks sind meist Herstellerangaben und veralten schnell (im September 2026 kamen 6 Modelle in 3 Wochen). Darum stehen die Modelle in der Config, nicht im Code. Die Werte hier sind Startpunkte, die wir an eigenen Aufgaben prüfen.

**Claude (Claude Code, Abo)**
- `stark`: Opus 5.5 – Spec, Architektur, Parlament-Entwurf. Fable nur als Eskalation (deutlich teurer).
- `guenstig`: Sonnet 5.5 für Code (bei Coding-Benchmarks auf Opus-Niveau, halber Preis). Haiku 5.5 für Triage, Zusammenfassen, Poker.
- `unabhaengig`: nicht möglich (gleicher Anbieter) → frischer Kontext als Fallback.

**Gemini (agy, Google-AI-Abo)** – in agy verfügbar: Gemini 4 Neon, Carbon, Argon, Hydrogen, 3.8 Flash, je mit Stufen low–xhigh; dazu Claude Opus/Sonnet 5.5 und GPT-OSS 120B
- `stark`: Gemini 4 Argon oder Carbon (high) – für tiefes Nachdenken gebaut.
- `guenstig`: 3.8 Flash (medium) – günstig, für Masse.
- `unabhaengig`: Argon (high) fürs Review, Hydrogen (medium) für schnelle Kritik und Poker (laut Google für schnelle Agenten-Arbeit gebaut).
- Neon ist das neueste Modell, die Rolle ist noch unklar → im Echttest gegen Argon vergleichen.
- Claude über agy zählt **nicht** als unabhängig, ist aber eine Reserve, wenn das Claude-Limit erreicht ist.

**OpenAI (Codex CLI, ChatGPT-Abo)**
- `stark`: GPT-6.2 Astra.
- `guenstig`: GPT-6.2 Sol (Standard) bzw. GPT-6 Luna (Mini) für Triage und Zusammenfassungen.
- `unabhaengig`: GPT-6.2 Sol.
- `codex exec` hat eine Sandbox mit `read-only`.

**GitHub Copilot Student** – lohnt sich für dieses Plugin kaum:
- Seit 01.06.2026 gibt es 200 AI-Credits im Monat (1 Credit = 0,01 $), Code-Vervollständigung bleibt unbegrenzt.
- Seit 24.06.2026 nur noch automatische Modellwahl, man kann das Modell nicht mehr selbst wählen. Opus/Sonnet und die neuen GPT-Modelle lassen sich nicht direkt auswählen.
- Folge: keine feste Stufe möglich, höchstens eine zusätzliche Stimme im Poker/in der Kritik („auto“). Nicht fest einplanen.

**Beispielprofil (Claude + Gemini):**
```yaml
stufen:
  stark:       [claude:opus-5-5]
  guenstig:    [claude:sonnet-5-5, claude:haiku-5-5, gemini:3.8-flash-medium]
  unabhaengig: [gemini:4-argon-high, gemini:4-hydrogen-medium]
rollen:                        # optional: Rolle → bestimmtes Modell der Stufe
  review:  gemini:4-argon-high
  kritik:  gemini:4-hydrogen-medium
  poker:   [claude:haiku-5-5, gemini:4-hydrogen-medium, gemini:3.8-flash-medium]
  triage:  claude:haiku-5-5
```

Hinweise zu den CLIs: Claude (`claude -p --output-format json`) und agy (`--output-format json`) können strukturiert ausgeben, ob mit Tokenzahlen, prüfen wir beim Bauen. Bei Copilot blockiert `--deny-tool` für Lesen alle Lesezugriffe, das spricht auch dort für die Temp-Ordner-Isolation.

## 4. Anbieter-Schicht

`scripts/anbieter.py` – einziger Ort, der Modelle außerhalb von Claude Code aufruft. Verallgemeinert ein bestehendes Gemini-Hilfsskript des Autors.

- Aufruf: `anbieter.py --stufe unabhaengig --auftrag <datei> [--json]`
- Liest die Projekt-Config, wählt Anbieter + Modell, ruft die passende CLI im Nur-Lese-Modus auf:
  - Claude: Subagent in Claude Code (kein Skript nötig) bzw. `claude -p`
  - Gemini: `agy -p` (Google-AI-Abo), Fallback Vertex
  - OpenAI: `codex exec` (ChatGPT-Abo)
  - Copilot: `copilot -p` (falls Abo vorhanden)
- **Harte Isolation:** `anbieter.py` baut selbst ein Paket (Auftrag + nötige Auszüge), filtert `gesperrt` in Python, legt es in einen leeren Temp-Ordner und startet die CLI **dort**, ohne Zugriff auf das Projekt. Die YAML-Sperrliste allein schützt nicht, weil CLIs sonst mit eigenen Datei-Werkzeugen lesen könnten.
- Fällt ein Anbieter aus (Limit, Fehler, Timeout): nächster in der Liste der Stufe. Harter Timeout pro Aufruf.
- Protokolliert Anbieter, Modell, Zweck, Dauer, Tokens (soweit die CLI sie meldet) in `protokoll.csv` → Kostenvergleich.
- Nie Zugangsdaten in Aufträge.

## 5. Projekt-Config `.devconclave.toml`

TOML statt YAML: Python liest TOML ab 3.11 ohne Zusatzpaket (`tomllib`), das Plugin braucht so keine Abhängigkeiten. Das Beispiel unten ist noch in alter Schreibweise, maßgeblich ist `config.example.toml`.

```yaml
sprache: de                 # Ausgaben für Menschen; Prompts intern Englisch
plattform: jira             # jira | github | markdown
tickets_schreiben: kopieren # kopieren (Text + Klickschritte) | anlegen (per MCP/gh)
stufen:
  stark:       [claude:opus]
  guenstig:    [claude:sonnet, gemini:flash]
  unabhaengig: [gemini:pro, codex:gpt]
tests: "docker compose run --rm app pytest"
gesperrt:                   # geht nie an ein Modell
  - "**/.env"
  - "data/confidential/**"
budget:
  max_runden: 3             # Coder ↔ Tests
  max_externe_aufrufe: 4    # pro Ticket, dann Mensch fragen
  timeout_sekunden: 180     # pro externem Aufruf
```

Budget über Aufrufe und Runden, nicht über Tokens: Abo-CLIs melden Tokens oft nicht zuverlässig.

## 6. Skill `review` (zuerst gebaut)

Eingabe: PR-Nummer, Branch oder Diff.

1. **Kontext (Skript):** Diff, verlinktes Ticket/Issue (Akzeptanzkriterien), Projektregeln.
2. **Tests (Skript):** Testbefehl bzw. CI-Status (`gh pr checks`). Kein LLM.
3. **Review (Stufe `unabhaengig`):** Diff gegen Akzeptanzkriterien, Fehler, Sicherheit (nur wenn Eingaben, Uploads, Login, KI betroffen), Lesbarkeit.
4. **Zweitmeinung (optional, Stufe `stark`):** nur bei großen Diffs oder Sicherheitsthemen.
5. **Ausgabe:** Funde nach Schwere (wichtig / bestehender Fehler / Kleinigkeit), Herkunft je Fund. Nur dem Menschen zeigen; in den PR schreiben nur auf ausdrücklichen Wunsch.

## 7. Skill `entwickeln`

### 7.1 Triage (per Regel, LLM nur wenn nötig)

Erst Regel: Story Points aus dem Ticket + Schlagworte (Migration, Login, Upload, neue Route). Nur wenn das nichts ergibt, ein kurzer Aufruf `guenstig`.

| Größe | Erkennen | Ablauf |
|---|---|---|
| **klein** | 1–2 SP, ≤ 2 Dateien, keine neue Schnittstelle | ein Agent: Test → Code → Tests grün → Commit. Keine Freigabe. |
| **normal** | 3–5 SP, klare Anforderung | Kurz-Spec → **Freigabe** → Tests (frischer Kontext) → Code → Tests → Review (unabhängig) → PR |
| **groß** | ≥ 8 SP, neue Schnittstelle/Migration, Sicherheit, unklares Ticket | wie normal + Architektur/ADR vor der Freigabe; Vorschlag zum Aufteilen |

Story Points aus dem Ticket gehen vor. Die Einordnung wird angezeigt, der Mensch kann sie überstimmen.
Ist das Ticket schon fertig spezifiziert (DoR erfüllt), entfällt die Spec.

### 7.2 Ablauf normal/groß

1. **Spec** (`stark`) → `arbeit/<ticket>/spec.md`: Ziel, Akzeptanzkriterien (Gegeben–Wenn–Dann), Nicht-Ziele, Randfälle.
2. *(nur groß)* **Architektur** (`stark`) → `plan.md`, bei echter Entscheidung ADR.
3. **Freigabe 1** – Mensch liest Spec (+ Plan). Ohne „Freigabe“ geht nichts weiter.
4. **Tests zuerst** – Claude-Subagent mit **frischem Kontext**: sieht nur Spec, Schnittstelle und vorhandene Fixtures (`conftest.py`), nicht den Code. Externe Modelle schreiben keine Tests (scheitern an Fixtures/Imports), prüfen bei `groß` aber kurz, ob die Tests die Spec abdecken.
5. **Code** (`guenstig`, bei groß `stark`) bis Tests grün. Tests laufen per Skript.
6. **Schleife:** Tests rot → `bugreport.md` (Kriterium, erwartet, tatsächlich, Log) → Coder. Max. 3 Runden, dann **Mensch** (Verlauf + vermutete Ursache).
7. **Review** (`unabhaengig`) = Skill `review` auf den eigenen Diff. Schwere Funde zählen als Runde.
8. **Branch, Commits, PR** nach Projektregeln (Commit-Stil, Branch-Namen aus Config/`CLAUDE.md`). **Freigabe 2** = Mensch mergt.

Release-Artefakte (Rollback, Monitoring) nur, wenn Migration oder Deployment betroffen ist.

## 8. Skill `sprint-parlament`

Eingabe: Endziel/Vision, nächstes Sprintziel, Sprintzeitraum, Team (Personen, Stunden, Ausfälle), externe Abhängigkeiten.

1. **Kontext (Skript `kontext.py`):** offene/erledigte Tickets, letzte Sprints (Velocity = erledigte SP), Git-Log, Projektregeln → `briefing.md` (kurz, ≤ 2 Seiten).
2. **Entwurf (`stark`):** Stories nach Ticket-Vorlage, Abhängigkeiten, Vorschlag Zuständigkeit.
3. **Parlament (max. 2 × `unabhaengig`, anonym):** kritisieren den Entwurf (fehlt etwas, zu groß, unklar, externe Risiken). Kein eigener Plan.
4. **Überarbeitung (`stark`)** mit den Kritikpunkten; abgelehnte Kritik mit kurzer Begründung.
5. **Planning Poker (Vorab-Schätzung, blind, parallel):** **ein Aufruf pro Modell für alle Tickets zusammen** (nicht pro Ticket), nur Titel + Akzeptanzkriterien + Referenz-Story = 1, dazu frühere Tickets mit echten SP als Vergleich. Fibonacci. Gilt als Vorschlag, die Entscheidung trifft das Team bzw. der Mensch.
   - einig (≤ 1 Stufe Abstand) → Wert steht
   - uneinig → eine Begründungsrunde nur für dieses Ticket, neu schätzen
   - weiter uneinig → Mensch entscheidet; ≥ 8 → Aufteilen vorschlagen
   - **Team-Modus:** KI-Werte erst nach der Team-Schätzung zeigen (kein Anker). Großer Abstand Team ↔ KI = Ticket unklar → DoR schärfen.
6. **Kapazität und Fristen (Skript `kapazitaet.py`):** SP gegen Velocity, Fristen über den Sprint verteilt (nicht alles am letzten Tag), Puffer bei externen Zulieferungen, niemand wartet auf jemanden.
7. **Freigabe (Mensch):** Plan, strittige Punkte, Kritik. Danach Tickets je nach Config kopieren oder anlegen.

Ticket-Vorlage (`vorlagen/ticket.md`): Titel als Ergebnis · Warum · Akzeptanzkriterien · Nicht-Ziele · Abhängigkeiten · Zuständig · Fällig · Story Points · DoR-Check.

Die Tickets sind direkt Eingabe für `entwickeln` (Story Points → Triage-Größe).

## 9. Repo-Aufbau

```
devconclave/
  .claude-plugin/plugin.json, marketplace.json
  skills/review/SKILL.md
  skills/entwickeln/SKILL.md
  skills/sprint-parlament/SKILL.md
  agents/spec.md, architekt.md, tester.md, coder.md, reviewer.md
  scripts/anbieter.py, kontext.py, kapazitaet.py, poker.py
  vorlagen/ticket.md, spec.md, bugreport.md
  config-beispiel.yaml
  tests/            # pytest für die Skripte
  README.md
```

Installation pro Projekt: Plugin aus dem eigenen GitHub-Repo (Marketplace) installieren, `.devconclave.toml` anlegen.
Arbeitsdateien (`arbeit/`) liegen im Zielprojekt und stehen in `.gitignore`.

## 9a. Öffentliches Repo

Das Repo wird öffentlich. Deshalb:
- README, Skills und Code-Kommentare auf **Englisch**, Ausgaben an Nutzer in der Sprache aus der Config.
- Lizenz MIT.
- **Keine Projektdaten:** keine Daten aus anderen Projekten, keine Namen, keine lokalen Pfade.
- **Keine Kontodaten:** Cloud-Projekt-IDs, Proxy- und Kontodaten werden nicht übernommen. Alles Persönliche steht in `.devconclave.toml` bzw. Umgebungsvariablen beim Nutzer, die Beispiel-Config enthält nur Platzhalter.
- Vor dem ersten Push: Suche nach Geheimnissen (z. B. `gitleaks`) und Durchsicht durch den Maintainer.

## 10. Offen / vor dem Bauen

- [x] **Modell-Recherche** (29.11., Abschnitt 3a). Offen: Neon vs. Argon im Echttest, Token-Ausgabe der CLIs.
- [x] **Name:** devconclave.
- [ ] **Codex-Variante** (für Teams mit Codex) über `AGENTS.md` – später.
- [ ] **Sprache:** Vorschlag Prompts intern Englisch, Ausgaben an Menschen Deutsch.
- [ ] Datenschutz pro Projekt: `gesperrt` in der Config Pflicht, sobald echte Daten im Spiel sind.

## 11. Reihenfolge

1. Design + Modell-Recherche → Freigabe
2. Repo, `anbieter.py`, Config, Tests
3. `review` → Test an einem echten PR
4. `entwickeln` (klein → normal → groß)
5. `sprint-parlament` + `kontext.py`, `kapazitaet.py`, `poker.py`
6. Echttest mit einem Projekt, Tokens mit und ohne Plugin vergleichen
