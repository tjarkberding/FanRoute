---
description: Macht aus dem Plan GitHub Issues und übergibt sie an den Copilot Cloud Agent
argument-hint: "[optional: Teilbereich oder Fokus]"
disable-model-invocation: true
---

Erstelle aus unserem Plan GitHub Issues, die der Copilot Cloud Agent ohne
Zugriff auf diese Unterhaltung umsetzen kann. $ARGUMENTS

Regeln:
- Schreibe selbst keinen Produktionscode.
- Ein Issue entspricht einem abgeschlossenen Pull Request. Größeres aufteilen
  und die Reihenfolge nennen.
- Prüfe im Repo, dass genannte Dateien und Befehle wirklich existieren.
- Alles Wichtige gehört in die Beschreibung. Kommentare, die nach der Zuweisung
  am Issue ergänzt werden, sieht Copilot nicht.

Aufbau jedes Issues:

## Ziel
## Kontext und Entscheidungen (inklusive verworfener Alternativen)
## Betroffene Dateien
## Umsetzungsschritte
## Akzeptanzkriterien (überprüfbare Checkliste)
## Testbefehl
## Nicht Teil dieses Issues

Ablauf:
1. Zeige mir zuerst die Entwürfe.
2. Nach meinem OK: Lege die Issues mit
   `gh issue create --title "..." --body-file <datei>` an.
3. Frage mich, welche Issues jetzt an Copilot gehen. Erst nach meinem OK:
   `gh issue edit <nummer> --add-assignee "@copilot"`
4. Issues, die aufeinander aufbauen, erst zuweisen, wenn der Vorgänger gemergt ist.
