---
description: Prüft einen Pull Request von Copilot gegen das zugehörige Issue
argument-hint: "<pr-nummer>"
disable-model-invocation: true
---

Prüfe Pull Request #$ARGUMENTS.

1. Lies den PR mit `gh pr view $ARGUMENTS` und `gh pr diff $ARGUMENTS`,
   außerdem das verknüpfte Issue.
2. Gehe jedes Akzeptanzkriterium einzeln durch: erfüllt, nicht erfüllt oder
   unklar, jeweils mit Fundstelle.
3. Suche nach Fehlern, fehlenden Tests und Änderungen außerhalb des Auftrags.
   Weise besonders auf Änderungen unter `.github/workflows/` hin.
4. Ändere selbst keinen Code und merge nicht.
5. Wenn Nacharbeit nötig ist, entwirf einen Kommentar, der mit `@copilot`
   beginnt. Poste ihn erst nach meinem OK mit
   `gh pr comment $ARGUMENTS --body-file <datei>`.
