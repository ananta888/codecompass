# Warum bleibt nur die Mitte?

Zwölf Ausschnitte aus dem Lean-Projekt. Die Zahlen in eckigen Klammern öffnen die Originalstellen in einer festen Version. Die [Lean-Rechnungen](lean-lessons.lean) prüfen 19 kleine Beispielaussagen. Die deutschen Texte sind Erklärungsentwürfe. Der vollständige Originalbeweis wurde hier nicht nachgeprüft.

## 1. Ein Beweis mit zwei Namen

Du kannst an der Zeile für riemannZeta_eq_zero_re erkennen, welchen Beweis Lean benutzt. Dafür reicht es, das Gleichheitszeichen zu kennen.

Wir nennen die Aussage „8 = 2 · 4“ kurz A. Mia hat die Rechnung schon geprüft. Wenn jetzt jemand nach einem Beweis für A fragt, kann Mia genau diese Rechnung zeigen. Der kurze Name ändert den Inhalt nicht.

1. Eine Funktion ist eine Rechenvorschrift. Eine Eingabe, bei der 0 herauskommt, heißt Nullstelle. Hier geht es um bestimmte Nullstellen der Zetafunktion [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L3-L4).
2. Stell dir die Eingaben als Punkte auf kariertem Papier vor. Ihre waagerechte Koordinate heißt Realteil. Laut Ziel liegen die betrachteten Punkte alle auf der senkrechten Linie bei ½ [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L3-L4).
3. Schau auf die rechte Seite der Zeile mit riemannZeta_eq_zero_re. Hinter := steht nur riemannHypothesis [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Main.lean#L6-L6). Dort nennt Lean den Beweis, den es verwenden soll.
4. Schlägt man die Namen der Aussagen nach, passen die Voraussetzungen und das Ziel genau zusammen [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Main.lean#L4-L4) [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L3-L4). Deshalb kann Lean denselben Beweis übernehmen [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Main.lean#L6-L6).
5. Erst wenn du riemannHypothesis selbst nachschlägst, findest du New.zeta_zeros_on_line und New.grh [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Main.lean#L4-L4). Das ist ein Schritt weiter zurück.

Das Beispiel erklärt die Wiederverwendung. Ob der frühere Beweis mit all seinen Abhängigkeiten geprüft wurde, lässt sich an der Zeile für riemannZeta_eq_zero_re allein nicht ablesen.

**Welcher Name gehört direkt hinter := bei riemannZeta_eq_zero_re und warum?**

<details><summary>Lösung und Quellen</summary>

riemannHypothesis [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Main.lean#L6-L6). Wenn Lean die Namen der Aussagen auflöst, hat dieser Beweis genau die geforderte Aussage [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Main.lean#L4-L4) [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L3-L4).

- [riemannZeta_eq_zero_re · Main.lean · Z. 6–6](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Main.lean#L6-L6)
- [riemannHypothesis · Main.lean · Z. 4–4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Main.lean#L4-L4)
- [RiemannZetaZerosOnLine · Statements.lean · Z. 3–4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L3-L4)

</details>

## 2. Warum bleibt nur die Mitte?

Du kannst mit einer Zahlengeraden und der Rechnung 1 minus eine Zahl beide Seiten der Mitte untersuchen.

Zeichne eine Strecke von 0 bis 1 und teile sie in zehn gleiche Teile. Markiere 0,2. Der Punkt 1 − 0,2 = 0,8 liegt genauso weit rechts von 0,5 wie 0,2 links davon. Für die Mitte gilt 1 − 0,5 = 0,5.

1. Eine Nullstelle ist eine Eingabe mit Ergebnis 0. Bei der Zetafunktion haben die Eingaben zwei Koordinaten. Wir schauen auf die waagerechte Koordinate, den Realteil [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L3-L4).
2. Im Ziel sind die Stellen −2, −4, −6 und so weiter sowie 1 ausgenommen [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L3-L4). Bei 0 hat die Zetafunktion selbst keinen Nullwert [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L200-L204).
3. New.grh liefert eine Regel für eine ganze Familie von Funktionen [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L174-L190). Für die Zetafunktion benutzt der Beweis den einfachsten Fall, den trivialen Charakter modulo 1. Rechts von ½ ist damit eine Nullstelle wie die gesuchte ausgeschlossen [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Main.lean#L4-L4) [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L200-L204).
4. Was wäre links von ½? Nenne die Eingabe s. Dann liegt 1 − s rechts von ½, genau wie im Beispiel mit den Zehnteln [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L200-L204).
5. Eine besondere Gleichung für die ergänzte Zetafunktion überträgt unter diesen Voraussetzungen den Nullwert auf 1 − s [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L200-L204). Dieser Punkt kann auch nicht 1 sein, denn dann wäre s gleich 0.
6. Rechts darf es so eine Nullstelle aber nicht geben [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L174-L190). Damit scheiden links und rechts aus. Es bleibt nur der Realteil ½ [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Main.lean#L4-L4) [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L3-L4).

Die Zeichnung zeigt nur, wohin die waagerechte Koordinate wandert. Dass sich ein Nullwert überträgt, braucht die besondere Gleichung aus [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L200-L204).

**Angenommen, eine der betrachteten Nullstellen hat den Realteil 0,3. Wo entsteht ein Widerspruch?**

<details><summary>Lösung und Quellen</summary>

Der neue Punkt hat den Realteil 1 − 0,3 = 0,7. Die Gleichung würde auch dort eine Nullstelle liefern [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L200-L204). Genau das schließt die Regel für die rechte Seite aus [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L174-L190).

- [riemannHypothesis · Main.lean · Z. 4–4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Main.lean#L4-L4)
- [New.zeta_zeros_on_line · New/Main.lean · Z. 200–204](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L200-L204)
- [New.grh · New/Main.lean · Z. 174–190](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L174-L190)
- [RiemannZetaZerosOnLine · Statements.lean · Z. 3–4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L3-L4)

</details>

## 3. Eine Grenze zwischen zwei Zahlen

Du kannst mit Dezimalzahlen eine Hilfsgrenze setzen und verstehen, wie ein Widerspruch eine Vermutung widerlegt.

Teile eine Einheit auf einem Lineal in 1000 gleiche Abschnitte. Zwischen 0,500 und 0,755 liegen 255 kleine Schritte. Teile 255 durch 51 und du erhältst 5. Gehe von 0,500 aus achtmal 5 Schritte weiter. Du stehst bei 0,540, also noch deutlich vor 0,755.

1. Eine L-Funktion ist hier eine Rechenvorschrift aus einer Familie. Nehmen wir an, sie hat an einer Stelle ρ rechts von ½ den Wert 0. Den Sonderfall des sogenannten Hauptcharakters bei 1 lassen wir aus, wie es die Aussage verlangt [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L6-L8).
2. Die waagerechte Koordinate von ρ heißt Re(ρ). Der Beweis nimmt die kleinere Zahl von Re(ρ) und 1, zieht ½ ab und teilt durch 51 [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L174-L190). Diesen kleinen Schritt nennt er ε.
3. So ist ε größer als 0 und kleiner als 0,01. Acht Schritte reichen noch nicht bis ρ. Die Grenze β = ½ + 8ε liegt daher zwischen ½ und Re(ρ) [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L174-L190).
4. Die Funktion gehört zu einer Zahl q, die zum Sortieren nach Divisionsresten dient. Der Beweis wechselt zur größeren Zahl M = 18480 · q und zeigt, dass die zugehörige Funktion entireL an derselben Stelle ebenfalls 0 wäre [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L174-L190).
5. Nun sortiert er Primzahlen nach dem Rest beim Teilen durch M. Gesucht ist der Rest 9240 · q − 1. Sein Quadrat lässt beim Teilen durch M den Rest 1, wie es hier für die Anwendung der Regel genügt [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L174-L190) [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/OneSidedCriterion.lean#L28-L36).
6. Jede passende Primzahl d lässt beim Teilen durch 8 den Rest 7 und hat mit M nur den gemeinsamen positiven Teiler 1 [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L174-L190). Außerdem gilt für alle genügend großen x die obere Grenze primeError ≤ x^(β − 1) [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L149-L167).
7. Mit genau diesen Angaben sagt die Regel aus [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/OneSidedCriterion.lean#L28-L36), dass entireL an ρ keinen Nullwert hat. Das widerspricht dem übertragenen Nullwert [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L174-L190). Also war unsere Annahme falsch.

Das Lineal erklärt die Wahl von β. Für die obere Grenze des Primzahlfehlers braucht man den eigenen Beweis aus [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L149-L167).

**Warum darf β im Beispiel nicht einfach 0,755 sein?**

<details><summary>Lösung und Quellen</summary>

Die Regel verlangt Re(ρ) > β [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/OneSidedCriterion.lean#L28-L36). Bei 0,755 wären beide Zahlen gleich. Die gewählte Grenze 0,540 lässt einen Abstand.

- [New.grh · New/Main.lean · Z. 174–190](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L174-L190)
- [entireL_ne_zero_of_primeError_le · New/Endgame/OneSidedCriterion.lean · Z. 28–36](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/OneSidedCriterion.lean#L28-L36)
- [eventually_primeError_le_rpow · New/Main.lean · Z. 149–167](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L149-L167)
- [DirichletLNonvanishingRightOfHalf · Statements.lean · Z. 6–8](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L6-L8)

</details>

## 4. Zwei kleine Rechnungen statt einer großen

Du kannst zwei obere Grenzen addieren. Dazu musst du wissen, dass „höchstens 12“ auch kleinere und negative Zahlen erlaubt.

Bei einem Spiel bekommst du in der ersten Runde höchstens 12 Punkte und in der zweiten höchstens 2. Zusammen sind das höchstens 14. Verlierst du in der zweiten Runde 5 Punkte, kommst du mit 12 − 5 = 7 immer noch unter dieser Grenze heraus.

1. Wir wollen wissen, wie groß ein bestimmter Primzahlfehler höchstens wird. Nennen wir ihn R(x). Dabei ist x die Größe, bis zu der wir schauen [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L149-L167).
2. Wähle eine kleine Zahl ε zwischen 0 und 0,01. Für jedes genügend große x gibt es passende Hilfszahlen, darunter b mit log b = x^ε [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Data/DataExist.lean#L49-L108). Der Logarithmus gibt an, welchen Exponenten man bei einer festen Basis braucht, um die Zahl zu erhalten.
3. Der Trick ist, mit einer zweiten Stelle x₁ zu vergleichen [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L149-L167). Dabei darf man die Stelle auswählen. Wie bei einem Spiel suchen wir eine Stelle, an der der zweite Beitrag klein genug ist.
4. Setze t = 1 000 000 · log x. Das Fenster ist der Abschnitt von t bis t². Die Regel aus [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/OneSidedCriterion.lean#L73-L99) liefert darin mindestens eine passende Zahl u.
5. Daraus entsteht x₁ = exp(u), also die Zahl mit Logarithmus u [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L149-L167). An dieser Stelle zieht man von R(x₁) einen gewichteten Vergleichswert ab. Die Differenz ist höchstens exp(−t) [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/OneSidedCriterion.lean#L73-L99).
6. Das Gewicht ist die Anzahl der Elemente von tops geteilt durch die Anzahl der Elemente von thick [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/ShortAndEnough.lean#L86-L89). Der Vergleichswert vor der Gewichtung ist der Primzahlfehler für die Zahl 1 an der Stelle x₁ [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L149-L167) [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/ShortAndEnough.lean#L86-L89).
7. Stellt man die Gleichung aus [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/ShortAndEnough.lean#L86-L89) um, besteht R(x) aus genau zwei Teilen. Zum ersten Teil remainder geteilt durch das Produkt aus a und der Anzahl von thick kommt die eben begrenzte Differenz hinzu [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L149-L167).
8. Für den ersten Teil hilft m · remainder ≤ (log b)² · budget [5](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L121-L145). Der Beweis teilt durch die passenden positiven Größen und addiert die obere Grenze des zweiten Teils [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L149-L167).
9. Mit den gewählten Hilfszahlen ist die Summe höchstens x^(8ε − ½) [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L149-L167). Das ist derselbe Exponent wie 8ε + ½ − 1.

Die Grenze gilt ab einer genügend großen Größe x. Sie sagt nur, wie weit der Fehler nach oben gehen kann. Sie begrenzt seinen Betrag nicht automatisch.

**Genügt es, einen passenden Punkt im Fenster zu finden, oder müssen alle Punkte passen?**

<details><summary>Lösung und Quellen</summary>

Ein Punkt genügt [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/OneSidedCriterion.lean#L73-L99). Wir dürfen ihn für die zweite Stelle auswählen und genau dort die Rechnung ausführen [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L149-L167).

- [eventually_primeError_le_rpow · New/Main.lean · Z. 149–167](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L149-L167)
- [exists_data · New/Data/DataExist.lean · Z. 49–108](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Data/DataExist.lean#L49-L108)
- [IsPolar.exists_window_sub_mul_le · New/Endgame/OneSidedCriterion.lean · Z. 73–99](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/OneSidedCriterion.lean#L73-L99)
- [Data.remainder_eq · New/Endgame/ShortAndEnough.lean · Z. 86–89](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/ShortAndEnough.lean#L86-L89)
- [star_inequality · New/Main.lean · Z. 121–145](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L121-L145)

</details>

## 5. Was auf beiden Seiten gleich ist, darf weg

Du kannst auf beiden Seiten einer Ungleichung dieselbe Zahl abziehen. Das Zeichen ≤ bedeutet „kleiner oder gleich“.

Stell dir eine unbekannte Punktzahl H vor. Du weißt H − 3 ≤ H − r + 5. Ziehe links und rechts H ab. Dann bleibt −3 ≤ −r + 5. Addiere auf beiden Seiten r und dann 3. So erhältst du r ≤ 8, ohne H zu kennen.

1. Im Beweis heißt die gemeinsame Größe mainHeight. Wir schreiben H dafür und nennen m · remainder kurz r. Genau für r suchen wir eine obere Grenze [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L121-L145).
2. Stell dir zwei Pfeile auf kariertem Papier vor. Zeigen sie in verschiedene, nicht parallele Richtungen, spannen sie eine Fläche auf. In der Rechnung übernehmen unabhängige Zahlenzeilen eine ähnliche Aufgabe [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/LongForms.lean#L78-L92).
3. D steht für die Zahl der möglichen unabhängigen Richtungen. Der erste geometrische Schritt findet n unabhängige Zeilen, mindestens (1 − 4/b²) · D Stück [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/LongForms.lean#L78-L92). Es fehlen also höchstens 4D/b² Richtungen.
4. Die Rechnung begrenzt auch eine Größe, die mit dem Volumen dieser Anordnung zusammenhängt, das quadrierte Kovolumen [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/LongForms.lean#L78-L92). Die Obergrenze ist exp(V) mit V = n · (H − r + L). Dabei kürzt L das Produkt logB · budget ab [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L121-L145) [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/LongForms.lean#L78-L92).
5. Der zweite geometrische Schritt betrachtet dieselben Zeilen. Er verlangt D · (H − 3L) ≤ V + 2δ [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/LongForms.lean#L63-L73). Für den Zusatz δ, der vom Index der Zeilen kommt, liefert der erste Schritt eine Obergrenze [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/LongForms.lean#L78-L92).
6. Man darf n nicht einfach durch D ersetzen. Eine gröbere Abschätzung aus [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/ShortAndEnough.lean#L74-L82) begrenzt den Beitrag der fehlenden Richtungen [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L121-L145).
7. Nun steht auf beiden Seiten der Faktor D. Weil D positiv ist, darf der Beweis durch D teilen [5](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Filling/FillingTheorem.lean#L45-L47) [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L121-L145). Jetzt lässt sich H auf beiden Seiten abziehen wie im Beispiel.
8. Übrig bleibt eine obere Grenze für r mit mehreren Zusatztermen. Der letzte Größenvergleich in [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L121-L145) fasst sie zusammen. Das Ergebnis lautet m · remainder ≤ logB² · budget.

Das Punktebeispiel erklärt das Umstellen der Rechnung. Die beiden geometrischen Abschätzungen und die Kontrolle der fehlenden Richtungen sind eigene Beweisschritte.

**Warum dürfen wir H abziehen, obwohl wir den Wert von H gar nicht kennen?**

<details><summary>Lösung und Quellen</summary>

Für jeden möglichen Wert von H ziehen wir auf beiden Seiten genau gleich viel ab. Deshalb bleibt die Reihenfolge erhalten. Erst die Abschätzungen aus [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/ShortAndEnough.lean#L74-L82) [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/LongForms.lean#L78-L92) [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/LongForms.lean#L63-L73) bringen uns an diese Stelle [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L121-L145).

- [star_inequality · New/Main.lean · Z. 121–145](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L121-L145)
- [Data.abs_mainHeight_add_remainder_le · New/Endgame/ShortAndEnough.lean · Z. 74–82](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/ShortAndEnough.lean#L74-L82)
- [Data.exists_family_covolumeSq_le · New/Endgame/LongForms.lean · Z. 78–92](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/LongForms.lean#L78-L92)
- [Data.integral_forms_long · New/Endgame/LongForms.lean · Z. 63–73](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/LongForms.lean#L63-L73)
- [Data.finrank_rows_ne_zero · New/Filling/FillingTheorem.lean · Z. 45–47](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Filling/FillingTheorem.lean#L45-L47)

</details>

## 6. Was verrät eine Summe von null?

Du kannst erklären, warum eine Summe aus Anzahlen nur dann null ist, wenn jede Anzahl null ist. Dafür musst du zwischen Addieren und Abziehen unterscheiden.

In drei Schachteln liegen zusammen 0 Murmeln. Keine Schachtel kann eine negative Anzahl enthalten. Also sind alle leer. Anders ist es beim Abziehen. Aus 2 − 2 = 0 folgt keineswegs, dass die beiden Zahlen null sind.

1. Wir betrachten eine Stelle ρ rechts von einer Grenze β, die selbst rechts von ½ liegt [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/OneSidedCriterion.lean#L28-L36). Die waagerechte Koordinate heißt Realteil. Ab einem Realteil von 1 ist bereits bekannt, dass entireL dort keinen Nullwert hat [6](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Analytic/Landau/PolarLandau.lean#L55-L56).
2. Bleibt der Bereich zwischen β und 1. Wir zählen für jede Funktion, wie oft eine Nullstelle an ρ auftritt. Diese Anzahl heißt Ordnung. Ordnung 0 bedeutet hier, dass die Funktion dort nicht null ist [5](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Analytic/Landau/PolarLandau.lean#L64-L73).
3. Im Beweis stehen zunächst zwei Gruppen von Anzahlen. Von den Ordnungen der ursprünglichen Funktionen werden die Ordnungen veränderter Funktionen abgezogen [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L69-L111). Solche veränderten Funktionen heißen hier quadratische Twists.
4. Der Beweis wählt dafür eine passende Primzahl d aus der vorgegebenen Restklasse [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Analytic/QuadraticTwist/ZeroFreeTwist.lean#L193-L206). Die Twists haben dann im benötigten Bereich keine Nullstellen. Der Bereich beginnt bei Re(s) = β und reicht nach oben und unten bis zum Abstand |Im(ρ)| von der waagerechten Achse.
5. Damit sind an ρ alle Anzahlen, die abgezogen werden, gleich 0 [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Analytic/QuadraticTwist/ZeroFreeTwist.lean#L193-L206) [5](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Analytic/Landau/PolarLandau.lean#L64-L73). Jetzt kann sich keine positive Anzahl mehr durch eine andere wegheben.
6. Eine Hilfsgröße namens Residuum enthält diese Summe geteilt durch weitere Faktoren [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L69-L111). Auf der waagerechten Zahlenachse zwischen β und 1 sind die Teiler positiv. Ab 1 verschwinden die gezählten Ordnungen [6](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Analytic/Landau/PolarLandau.lean#L55-L56), sodass die geforderte Vorzeichenbedingung gilt [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/OneSidedCriterion.lean#L28-L36).
7. Nun kommt der Satz von Landau ins Spiel [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Analytic/Landau/PolarLandau.lean#L88-L136). Mit dieser Vorzeichenbedingung und der vorgegebenen oberen Grenze für den Primzahlfehler folgt, dass das Residuum an ρ gleich 0 ist [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/OneSidedCriterion.lean#L28-L36).
8. Zwischen β und 1 ist keiner der Teiler an ρ null [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L69-L111). Also ist die Summe der ursprünglichen Ordnungen null. Wie bei den Murmeln muss jede einzelne Ordnung null sein, und damit hat auch unsere Funktion an ρ keine Nullstelle [5](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Analytic/Landau/PolarLandau.lean#L64-L73) [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/OneSidedCriterion.lean#L28-L36).

Das Murmelbeispiel erklärt den letzten Schluss. Warum es die passende Primzahl gibt und warum das Residuum verschwindet, leisten die eigenen Sätze [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Analytic/QuadraticTwist/ZeroFreeTwist.lean#L193-L206) und [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Analytic/Landau/PolarLandau.lean#L88-L136).

**Warum muss man zuerst wissen, dass die Twists an ρ keine Nullstellen haben?**

<details><summary>Lösung und Quellen</summary>

Sonst könnte sich eine positive Ordnung mit einer abgezogenen positiven Ordnung ausgleichen. Erst nach der Wahl aus [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Analytic/QuadraticTwist/ZeroFreeTwist.lean#L193-L206) bleiben nur Anzahlen übrig, die mindestens 0 sind [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L69-L111) [5](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Analytic/Landau/PolarLandau.lean#L64-L73).

- [entireL_ne_zero_of_primeError_le · New/Endgame/OneSidedCriterion.lean · Z. 28–36](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/OneSidedCriterion.lean#L28-L36)
- [exists_entireL_quadTwist_ne_zero · Lib/Analytic/QuadraticTwist/ZeroFreeTwist.lean · Z. 193–206](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Analytic/QuadraticTwist/ZeroFreeTwist.lean#L193-L206)
- [IsPolar.landau · Lib/Analytic/Landau/PolarLandau.lean · Z. 88–136](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Analytic/Landau/PolarLandau.lean#L88-L136)
- [isPolar_primeError · New/Endgame/PrimeError.lean · Z. 69–111](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L69-L111)
- [tendsto_sub_mul_logDeriv_entireL · Lib/Analytic/Landau/PolarLandau.lean · Z. 64–73](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Analytic/Landau/PolarLandau.lean#L64-L73)
- [entireL_ne_zero · Lib/Analytic/Landau/PolarLandau.lean · Z. 55–56](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/Analytic/Landau/PolarLandau.lean#L55-L56)

</details>

## 7. Warum bleibt nur die Mitte übrig?

Du kannst mit einem Spiegelbild zwei Möglichkeiten ausschließen. Dafür brauchst du nur die Zahlen zwischen 0 und 1 und die Rechnung 1 minus eine Zahl.

Zeichne eine 10 cm lange Strecke. Schreibe links 0, rechts 1 und in die Mitte 0,5. Der Punkt bei 0,3 liegt 2 cm links von der Mitte. Klappst du das Blatt an der Mitte um, landet er bei 0,7, denn 1 − 0,3 = 0,7.

1. Eine Funktion ordnet einer Eingabe ein Ergebnis zu. Eine Nullstelle ist eine Eingabe, bei der 0 herauskommt. Hier heißt die Funktion L und χ sagt, welche L-Funktion gemeint ist. [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L10-L12)
2. Stell dir die Eingabe s als Punkt auf einem Blatt vor. Ihre waagerechte Koordinate heißt Realteil, kurz Re(s). Wir betrachten nur Punkte mit 0 < Re(s) < 1. [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L10-L12)
3. Wir dürfen eine Regel benutzen, die für alle betrachteten L-Funktionen gilt. Rechts von 0,5 gibt es in diesem Streifen keine Nullstelle. Die mögliche Ausnahme bei s = 1 liegt außerhalb. [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L6-L8)
4. Was wäre, wenn links eine Nullstelle läge? Laut der Spiegelregel gibt es zwei Möglichkeiten. Entweder ist ein Hilfsfaktor namens Gammafaktor null, oder die zugehörige Funktion mit dem Zeichen χ⁻¹ hat bei 1 − s eine Nullstelle. [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/ZeroSymmetry.lean#L27-L33)
5. Im Streifen kann der Gammafaktor nicht null sein. Also müsste die zweite Möglichkeit gelten. Die waagerechte Koordinate des neuen Punkts ist 1 − Re(s). [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L194-L196) [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/ZeroSymmetry.lean#L27-L33)
6. Lag der erste Punkt links von 0,5, so liegt der neue rechts davon und noch vor 1. Genau dort verbietet unsere Regel auch für χ⁻¹ eine Nullstelle. Deshalb bleibt nur die Mitte Re(s) = 0,5. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L194-L196) [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L6-L8)

Die Faltung zeigt nur die waagerechte Koordinate. Sie beweist weder die Spiegelregel noch die Regel für die rechte Hälfte. Wir haben auch nicht gezeigt, dass jeder Punkt in der Mitte eine Nullstelle ist.

**Eine vermutete Nullstelle hat die waagerechte Koordinate 0,2. Wo müsste ihr Gegenstück liegen und warum geht das nicht?**

<details><summary>Lösung und Quellen</summary>

Bei 1 − 0,2 = 0,8. Das liegt zwischen 0,5 und 1. Dort ist eine Nullstelle der zugehörigen Funktion ausgeschlossen. [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L6-L8)

- [New.zeros_on_line · New/Main.lean · Z. 194–196](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L194-L196)
- [LFunction_one_sub_eq_zero · Lib/General/NumberTheory/ZeroSymmetry.lean · Z. 27–33](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/ZeroSymmetry.lean#L27-L33)
- [DirichletLZerosOnLine · Statements.lean · Z. 10–12](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L10-L12)
- [DirichletLNonvanishingRightOfHalf · Statements.lean · Z. 6–8](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L6-L8)

</details>

## 8. Warum reicht ein Beweis für alle auch für eine kleine Gruppe?

Du kannst erkennen, wann ein Sonderfall schon in einer allgemeineren Aussage steckt. Dafür musst du nur unterscheiden, wer zu welcher Gruppe gehört.

Alle 30 Kinder einer Klasse bekommen ein Heft. Vier dieser Kinder spielen in der Schulband. Du weißt schon, dass diese vier ein Heft bekommen. Ob sie Musik machen, spielte bei der Verteilung keine Rolle.

1. Im Beweis gibt es eine ganze Gruppe von L-Funktionen. Eine positive ganze Zahl N und ein Zeichen χ legen fest, um welche Funktion es geht. Solche Zeichen heißen Dirichlet-Charaktere. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Main.lean#L12-L13) [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Main.lean#L10-L10)
2. Für die ganze Gruppe schließt New.grh Nullstellen in der rechten Hälfte des betrachteten Streifens aus. New.zeros_on_line benutzt das und die Spiegelregel. Damit müssen die Nullstellen im Streifen auf der Mittellinie liegen. [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L194-L196) [5](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L174-L190)
3. In Lean steht für diese Kombination die kurze Zeile LFunction_eq_zero_re := New.zeros_on_line New.grh. Das Zeichen := sagt hier, welcher Beweis für den Satz benutzt wird. [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Main.lean#L10-L10)
4. Die neue Aufgabe betrifft nur die Charaktere mit der Zusatzeigenschaft „primitiv“. Sie gehören ebenfalls zur ganzen Gruppe. [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L14-L16)
5. Deshalb setzt Lean einfach N und χ in den allgemeinen Satz ein. Im Ausdruck fun N _ χ _ ↦ LFunction_eq_zero_re N χ bleibt der letzte Unterstrich für den unbenutzten Nachweis der Zusatzeigenschaft stehen. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Main.lean#L12-L13)

Nur die zusätzliche Eigenschaft ist hier entbehrlich. Die Voraussetzung, dass die Nullstelle im offenen Streifen liegt, bleibt erhalten. Aus einem Beweis allein für die kleine Gruppe dürfte man nicht auf alle schließen.

**Wenn du nur weißt, dass die vier Bandmitglieder ein Heft haben, kannst du dann schließen, dass die ganze Klasse eines hat?**

<details><summary>Lösung und Quellen</summary>

Nein. Über die anderen 26 Kinder weißt du nichts. Im Lean-Beweis geht es in der sicheren Richtung von allen Charakteren zu einer Teilgruppe. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Main.lean#L12-L13) [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L14-L16)

- [LFunction_eq_zero_re_of_isPrimitive · Main.lean · Z. 12–13](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Main.lean#L12-L13)
- [LFunction_eq_zero_re · Main.lean · Z. 10–10](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Main.lean#L10-L10)
- [PrimitiveDirichletLZerosOnLine · Statements.lean · Z. 14–16](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Statements.lean#L14-L16)
- [New.zeros_on_line · New/Main.lean · Z. 194–196](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L194-L196)
- [New.grh · New/Main.lean · Z. 174–190](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Main.lean#L174-L190)

</details>

## 9. Welcher Faktor macht das Produkt null?

Du kannst erklären, wie eine Nullstelle auf eine einfachere Funktion übertragen wird. Die Grundregel lautet, dass ein Produkt nur dann null ist, wenn mindestens ein Faktor null ist.

Bei 3 · a = 0 kannst du durch 3 teilen. Also ist a = 0. Bei 0 · a = 0 klappt das nicht. Auch a = 8 wäre möglich. Darum muss man zuerst wissen, ob der Zusatzfaktor null sein kann.

1. Wir beginnen mit einer Stelle s, an der L(χ,s) = 0 ist. Der Satz verlangt auch Re(s) ≠ 0 und s ≠ 1. Re(s) ist die waagerechte Koordinate des Punktes s. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/ZeroSymmetry.lean#L27-L33)
2. Das Zeichen χ beschreibt eine Rechenregel für Zahlen. Laut [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/ZeroSymmetry.lean#L21-L23) kann man sie aus einer Grundregel ψ gewinnen. Diese heißt primitiv und arbeitet mit einer Zahl M, die die ursprüngliche Zahl N ohne Rest teilt.
3. Beim Übergang von ψ zu χ kommen zusätzliche Faktoren hinzu. Sie gehören zu bestimmten Primzahlen und heißen Eulerfaktoren. Zusammen bilden sie einen Multiplikator E, sodass L(χ,s) = L(ψ,s) · E gilt. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/ZeroSymmetry.lean#L27-L33)
4. Weil Re(s) ≠ 0 ist, ist E nicht null. Das ist die wichtige Zusatzinformation aus [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/ZeroSymmetry.lean#L14-L17). Wie bei 3 · a = 0 muss daher L(ψ,s) = 0 sein.
5. Für die Grundregel gibt es eine Spiegelregel. Welche Variante passt, hängt vom Wert bei −1 ab. Dieser Wert bleibt beim Übergang von ψ zu χ gleich. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/ZeroSymmetry.lean#L27-L33)
6. Die Spiegelregel liefert zwei Möglichkeiten. Ein Hilfsfaktor namens Gammafaktor hat in Lean den Wert null, oder es gibt bei 1 − s eine Nullstelle zur umgekehrten Grundregel ψ⁻¹. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/ZeroSymmetry.lean#L27-L33)
7. Im zweiten Fall wechseln wir wieder zur größeren Zahl N. Die zusätzlichen Faktoren können aus einem Produkt mit null keinen anderen Wert machen. Also gilt dann L(χ⁻¹,1 − s) = 0. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/ZeroSymmetry.lean#L27-L33)

Ohne weitere Voraussetzung bleibt das Ergebnis ein Entweder-oder. Die Rechnung mit 3 erklärt den Schritt zum einfacheren Faktor. Sie beweist die Spiegelregel selbst nicht.

**Warum muss E auf dem Hinweg sicher von null verschieden sein, auf dem Rückweg aber nicht?**

<details><summary>Lösung und Quellen</summary>

Auf dem Hinweg wissen wir nur, dass das Produkt null ist. Wäre E null, wüssten wir nichts über den anderen Faktor. Auf dem Rückweg wissen wir schon, dass ein Faktor null ist. Dann ist das ganze Produkt null. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/ZeroSymmetry.lean#L27-L33) [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/ZeroSymmetry.lean#L14-L17)

- [LFunction_one_sub_eq_zero · Lib/General/NumberTheory/ZeroSymmetry.lean · Z. 27–33](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/ZeroSymmetry.lean#L27-L33)
- [prod_euler_factor_ne_zero · Lib/General/NumberTheory/ZeroSymmetry.lean · Z. 14–17](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/ZeroSymmetry.lean#L14-L17)
- [exists_isPrimitive_changeLevel_eq · Lib/General/NumberTheory/ZeroSymmetry.lean · Z. 21–23](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/ZeroSymmetry.lean#L21-L23)

</details>

## 10. Wie kann man weiterzählen, ohne die Summe zu ändern?

Du lernst, eine Summe durch zusätzliche Nullen zu verlängern. Dazu brauchst du Brüche und die Regel für den positiven Teil einer Zahl.

Das kleine Plus oben rechts bedeutet, dass du negative Ergebnisse durch 0 ersetzt. So ist 3⁺ = 3 und (−1)⁺ = 0. Nimm A = 12 und z = 4. Für die Zahl 2 ergibt sich (12/2 − 12/4)⁺/12 = (6 − 3)/12 = 1/4. Für 6 bekommst du (2 − 3)⁺/12 = 0.

1. Wir zählen mit ganzen Zahlen ν ab 1. Das griechische ν liest man „nü“. Jede Zahl bekommt ein Gewicht λ(ν), das heißt einen Wert, mit dem ihr Beitrag multipliziert wird. [5](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L25-L25)
2. In primeError werden zwei Summen voneinander abgezogen. Für jede Zahl ν bis z entsteht so der Beitrag λ(ν) · (1/ν − 1/z). Liegt z zwischen zwei ganzen Zahlen, endet die Liste bei der kleineren. [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L29-L29) [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L38-L39)
3. Jetzt wählen wir eine ganze Zahl A mit 0 < z ≤ A. Für ν ≤ z ist 1/ν mindestens so groß wie 1/z. Der Unterschied ist also nicht negativ. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L60-L64)
4. Wir multiplizieren beide Brüche mit A und teilen danach wieder durch A. Weil A positiv ist, verändert das den Wert nicht. So entsteht (A/ν − A/z)⁺/A. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L60-L64)
5. Für ν > z ist A/ν kleiner als A/z. Der positive Teil macht daraus 0. Wir können deshalb bis A weiterzählen, ohne die Summe zu verändern. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L60-L64)
6. Zum Schluss ziehen wir dieselben beiden Zahlen ab wie zuvor. Ihre Namen in der Formel sind log(z)/φ(M) und der Realteil von logDerivMean(d,M,1). Wir haben nur die Summe umgeschrieben, deshalb müssen wir diese Zahlen hier nicht ausrechnen. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L60-L64) [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L38-L39) [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L33-L34)

Im Beispiel haben wir nur den Bruch vor dem Gewicht ausgerechnet. Für den ganzen Beitrag musst du ihn noch mit λ(ν) multiplizieren. Die Voraussetzung z > 0 verhindert die Division durch null.

**A ist 12 und z ist 4. Welcher Bruch bleibt für ν = 3 übrig? Was passiert bei ν = 4?**

<details><summary>Lösung und Quellen</summary>

Bei ν = 3 bleibt (4 − 3)/12 = 1/12. Bei ν = 4 erhältst du (3 − 3)/12 = 0. Die Zahl an der Grenze trägt also schon nichts mehr bei. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L60-L64)

- [primeError_eq_sum · New/Endgame/PrimeError.lean · Z. 60–64](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L60-L64)
- [lambdaSum · New/Endgame/PrimeError.lean · Z. 29–29](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L29-L29)
- [primeError · New/Endgame/PrimeError.lean · Z. 38–39](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L38-L39)
- [logDerivMean · New/Endgame/PrimeError.lean · Z. 33–34](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L33-L34)
- [lambdaClass · New/Endgame/PrimeError.lean · Z. 25–25](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L25-L25)

</details>

## 11. Welche Zahlen zählen mit und wie stark?

Du kannst zwei Teile der Rechnung unterscheiden. Zuerst wählt man Zahlen über ihren Divisionsrest aus. Dann berechnet man, wie stark jede ausgewählte Zahl zur Summe beiträgt.

Teile 7 und 8 durch 3. Es gilt 7 = 2 · 3 + 1 und 8 = 2 · 3 + 2. Nur 7 hat Rest 1. Wenn M = 3 ist, besteht 7 die erste Prüfung und 8 fällt heraus.

1. Wir wählen eine positive Grenze x und zählen ganze Zahlen ν von 1 bis x. Ist x zum Beispiel 14,6, dann ist 14 die letzte Zahl. [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L29-L29)
2. Das Gewicht λ(ν) ist 0, falls ν bei der Division durch M nicht denselben Rest wie 1 hat. Sonst beginnt die Rechnung mit einem Grundgewicht Λ(ν), dem von-Mangoldt-Gewicht. [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L25-L25)
3. Dazu kommt der Faktor 1 − χ_K(ν). Das Zeichen χ_K steht hier für das Legendre-Symbol zur Primzahl d. Es kann den Wert −1, 0 oder 1 liefern. Der Faktor ist dann 2, 1 oder 0. [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L25-L25) [5](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/QuadField.lean#L22-L22)
4. Ein Beispiel mit d = 5 zeigt, wie das geht. Die Quadrate von 0, 1, 2, 3 und 4 haben bei Division durch 5 die Reste 0, 1, 4, 4 und 1. [5](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/QuadField.lean#L22-L22)
5. Die 7 hat Rest 2, der in dieser Liste fehlt. Darum ist das Legendre-Symbol hier −1 und das Grundgewicht wird verdoppelt. [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L25-L25) [5](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/QuadField.lean#L22-L22)
6. Nun setzen wir x = 14. Bei r = 0 liefert die erste Summe für ν = 7 den Beitrag λ(7)/7. Bei r = 1 liefert die zweite Summe λ(7)/14. [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L29-L29)
7. Wir ziehen ab und erhalten λ(7) · (1/7 − 1/14) = λ(7)/14. Genauso entsteht allgemein der Faktor 1/ν − 1/x. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L38-L39) [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L29-L29)
8. Von der gesamten Summe ziehen wir zuerst log(x)/φ(M) ab. Der natürliche Logarithmus log(x) sagt, welche Hochzahl man bei der festen Zahl e ≈ 2,718 braucht, um x zu erhalten. So ist log(1) = 0, denn e hoch 0 ist 1. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L38-L39)
9. Die Zahl φ(M) zählt, wie viele Zahlen von 1 bis M mit M keinen gemeinsamen Teiler größer als 1 haben. Bei M = 3 sind das 1 und 2, also ist φ(3) = 2. Der erste Abzug ist dann log(x)/2. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L38-L39)
10. Zuletzt ziehen wir noch den Realteil von logDerivMean(d,M,1) ab. Das ist bei festem d und M immer dieselbe Zahl, auch wenn wir die Grenze x ändern. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L38-L39) [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L33-L34)

Rest 1 reicht allein nicht für einen positiven Beitrag. Auch der Faktor 1 − χ_K(ν), das Grundgewicht oder die Differenz der Brüche können null sein. Wir haben die Summe zerlegt, ohne den Logarithmus oder die feste Korrektur auszurechnen.

**Eine Zahl hat den passenden Rest. Was geschieht mit ihrem Grundgewicht, wenn χ_K(ν) = 1 ist?**

<details><summary>Lösung und Quellen</summary>

Der Faktor wird 1 − 1 = 0. Selbst ein großes Grundgewicht wird beim Multiplizieren mit 0 zu 0. [4](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L25-L25) [5](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/QuadField.lean#L22-L22)

- [primeError · New/Endgame/PrimeError.lean · Z. 38–39](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L38-L39)
- [lambdaSum · New/Endgame/PrimeError.lean · Z. 29–29](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L29-L29)
- [logDerivMean · New/Endgame/PrimeError.lean · Z. 33–34](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L33-L34)
- [lambdaClass · New/Endgame/PrimeError.lean · Z. 25–25](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L25-L25)
- [chiK_eq_legendreSym · Lib/General/NumberTheory/QuadField.lean · Z. 22–22](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/Lib/General/NumberTheory/QuadField.lean#L22-L22)

</details>

## 12. Wie groß kann die ganze Summe höchstens sein?

Du kannst aus einer Obergrenze für einen einzelnen Beitrag eine Obergrenze für die Summe bilden. Die Anzahl der Beiträge und der Exponent haben dabei verschiedene Aufgaben.

Vier Schachteln enthalten jeweils höchstens 32 Murmeln. Insgesamt können es höchstens 4 · 32 = 128 Murmeln sein. Dafür musst du nicht wissen, wie viele Murmeln tatsächlich in jeder Schachtel liegen.

1. Im Satz heißt die Grenze x = exp(v). Wir brauchen nur, dass x positiv ist. Die Summe enthält für jede ganze Zahl k von 1 bis x einen Beitrag. Bei x = 4 gibt es also vier Beiträge. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L45-L48) [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L29-L29)
2. Das Gewicht λ(k) hat höchstens den Betrag 2k. Der Betrag ist der Abstand einer Zahl von 0. Weil k mindestens 1 ist, hat λ(k)/k höchstens den Betrag 2. [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L41-L43)
3. Jetzt wird mit k hoch r multipliziert. Für x = 4 und r = 2 ist k² höchstens 4² = 16. Daher hat jeder Beitrag vor der letzten Division höchstens den Betrag 2 · 16 = 32. [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L29-L29)
4. Wie bei den vier Schachteln kommen wir auf höchstens 4 · 32 = 128. Auch bei verschiedenen Vorzeichen ist der Betrag einer Summe höchstens die Summe der Beträge. Diese Regel heißt Dreiecksungleichung. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L45-L48)
5. In lambdaSum steht am Ende noch die Division durch x hoch r. Hier teilen wir also 128 durch 16 und erhalten 8. Genau das ist 2 · 4. [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L29-L29)
6. Allgemein ist r eine ganze Zahl ab 0. Weil k ≤ x ist, gilt k hoch r ≤ x hoch r. Es gibt höchstens x Beiträge, jeder mit Betrag höchstens 2 · x hoch r. [2](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L41-L43) [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L29-L29)
7. Zusammen ergibt das höchstens 2 · x · (x hoch r). Wir teilen durch die positive Zahl x hoch r. Übrig bleibt 2 · x, also 2 · exp(v). [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L45-L48)

Die Rechnung zeigt eine Obergrenze. Sie sagt nicht, dass die Summe diese Grenze erreicht. Der Exponent r sagt, welche Potenz wir bilden, und zählt keine Beiträge.

**Nimm x = 3 und r = 2. Wie viele Beiträge gibt es, und welche Obergrenze bleibt nach der letzten Division?**

<details><summary>Lösung und Quellen</summary>

Es gibt drei Beiträge. Jeder hat vor der Division höchstens den Betrag 2 · 3² = 18. Zusammen sind das höchstens 54. Wir teilen durch 3² = 9 und erhalten als Obergrenze 6. [1](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L45-L48) [3](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L29-L29)

- [abs_lambdaSum_exp_le · New/Endgame/PrimeError.lean · Z. 45–48](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L45-L48)
- [lambdaClass_nonneg_and_abs_le · New/Endgame/PrimeError.lean · Z. 41–43](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L41-L43)
- [lambdaSum · New/Endgame/PrimeError.lean · Z. 29–29](https://github.com/lsernau/grh-lean/blob/72fead102f663d5c7a407964a13dc0cf9d977207/grh-compact/src/New/Endgame/PrimeError.lean#L29-L29)

</details>
