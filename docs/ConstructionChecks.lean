import Std

/- Diese Aufgaben prüfen Rechenbeispiele und vereinfachte Modelle.
   Die zugehörigen Aussagen des großen Beweises werden hier nicht vorausgesetzt oder bewiesen. -/

namespace ConstructionChecks

-- Acht Fächer im Regal, davon sechs belegt.
theorem card151 : ∃ n : Nat, n ≤ 8 ∧ n ≠ 8 := ⟨6, by decide⟩

-- Die Liste benutzt nur erlaubte Zahlen, hat aber eine Dopplung.
theorem card152 : (∀ n ∈ [2, 4, 4], n ∈ [2, 4, 6]) ∧ ¬ [2, 4, 4].Nodup := by
  simp

-- Eine gemeinsame Hochzahl berechnet die Flächen aller Quadrate.
theorem card153 : ∃ k : Nat, ∀ n : Nat, n * n = n ^ k :=
  ⟨2, fun n => (Nat.pow_two n).symm⟩

-- Nur die beiden Zählfaktoren aus dem Rechenbeispiel.
theorem card154 : 2 * 3 * 4 = 24 := by decide

private def numerator : Nat → Nat
  | 0 => 1
  | n+1 => 2 * numerator n + 1

-- Für die Teilsumme bis 1/2^n mit Nenner 2^n fehlt im Zähler genau eins bis zur 2.
theorem card155 (n : Nat) : numerator n + 1 = 2 * 2 ^ n ∧ n < 2 ^ n := by
  induction n with
  | zero => decide
  | succ n ih =>
    rw [numerator, Nat.pow_succ]
    omega

-- Zwei Töne steigen je zwölf Halbtöne, ihr Abstand bleibt gleich.
theorem card156 (a b : Nat) : (b + 12) - (a + 12) = b - a ∧ a + 12 ≠ a := by
  omega

-- Die Nummernvergabe im Modell lässt sich rückgängig machen.
theorem card157 (a b : Nat) (h : 2*a + 1 = 2*b + 1) : a = b := by
  omega

-- Eine Eingabe 1 kann in einem einfachen Produkt ein anderes Ergebnis liefern.
theorem card158 : 7 * 1 = 7 ∧ 7 * 1 ≠ 1 := by decide

-- Im Heftladen steigt der Preis trotz fehlenden Aufschlags.
theorem card159 : 0 < 3 * 2 + 0 ∧ 3 * 2 + 0 < 3 * 4 + 0 := by decide

-- Vier konkrete Schrittpreise und das Gesamtbudget.
theorem card160 : 2 + 6 + 10 + 14 = 2 * 4 * 4 ∧ 2 * 4 * 4 = 32 := by decide

-- Der positive gemeinsame Multiplikator sechs beseitigt beide Beispielnenner.
theorem card161 : 0 < 6 ∧ 2 ∣ 6 ∧ 3 ∣ 6 := by decide

-- Die positiven Wurzeln sind hier durch ihre Quadrate geprüft.
theorem card162 : 3^2 = 9 ∧ 4^2 = 16 ∧ 3 * 4 = 12 := by decide

-- Zwei erlaubte Einzelschritte können zusammen weiter als ein Schritt reichen.
theorem card163 : ∃ x y : Nat, x ≤ 1 ∧ y ≤ 1 ∧ x + y > 1 :=
  ⟨1, 1, by decide⟩

-- Ein Fahrplan mit je zwei Linien pro Ziel funktioniert an beiden Wochentagstypen.
theorem card164 : ∃ route : Nat → Nat, ∀ _day : Bool, ∀ stop : Nat, ∃ bus, route bus = stop :=
  ⟨fun bus => bus / 2, fun _ stop => ⟨2 * stop, by dsimp; omega⟩⟩

-- Fester Maßstab drei im Zahlenbeispiel.
theorem card165 : 3 * 5 = 15 := by decide

-- Vergleich zweier Plättchenzahlen bei Sechsergruppen.
theorem card166 : 6 ∣ 24 ∧ 26 % 6 = 2 ∧ ¬ 6 ∣ 26 := by decide

-- Eine doppelte Ausweiskontrolle ist stärker als die erste allein.
theorem card167 : (∀ a b : Bool, a = true ∧ b = true → a = true) ∧
    ¬ (∀ a b : Bool, a = true → a = true ∧ b = true) := by decide

-- Hier wird nur der Betrag zweier ganzer Hochzahlen verglichen.
theorem card168 : Int.natAbs (-7) = 7 ∧ Int.natAbs (-7) > Int.natAbs 5 := by decide

-- Ein leerer Zusatzplan fügt der Stellenliste nichts hinzu.
theorem card169 (places : List Nat) : places ++ [] = places ∧ ([] : List Nat).length = 0 := by
  simp

-- Zwei Wege stimmen im Modell erst mit dem Korrekturfaktor überein.
theorem card170 : 2 * 3 ≠ 4 * 3 ∧ 2 * (2 * 3) = 4 * 3 := by decide

-- Drei Teilzahlungen liefern zusammen den zweifach gewichteten Vergleichswert.
theorem card171 : (2 * 1) + (2 * 3) + (2 * 4) = 2 * 8 := by decide

-- Ein ganzzahliges Beispiel für das Teilen durch zehn zum Quadrat.
theorem card172 : 700 / 10^2 = 7 ∧ 7 * 100 = 700 := by decide

private def det (a b c d : Int) := a*d - b*c

-- Zwei diagonale Streckungen der Ebene, einmal horizontal und einmal vertikal.
theorem card173 : det 2 0 0 5 = det 2 0 0 1 * det 1 0 0 5 ∧ det 2 0 0 5 = 10 := by decide

-- Bei zwei Streifen kann man jedem einzeln ausweichen, aber keinem Paar gleichzeitig.
theorem card174 : (∀ strip : Bool, ∃ shift : Bool, shift ≠ strip) ∧
    ¬ (∃ shift : Bool, ∀ strip : Bool, shift ≠ strip) := by decide

-- Die kleinste mögliche positive natürliche Dimension ist eins.
theorem card175 (d : Nat) (h : d ≠ 0) : 1 ≤ d := by omega

-- Die sieben Reste im Modell der gewöhnlichen Division.
theorem card176 : ((List.range 7).map (fun n => n % 7)) = [0,1,2,3,4,5,6] ∧
    (List.range 7).length = 7 := by decide

-- Eine Beispielmessung hält das Limit ein, eine andere überschreitet es.
theorem card177 : (∃ x ∈ [3, 8], x ≤ 5) ∧ ¬ (∀ x ∈ [3, 8], x ≤ 5) := by
  simp

-- Der halbe Wert der drei Beispielbeiträge.
theorem card178 : (1 + 2 + 3) / 2 = 3 ∧ 2 * 3 = 6 := by decide

-- Die Regalgrenze erlaubt auch eine kleinere Belegung.
theorem card179 : 3 * 4 * 2 = 24 ∧ 20 ≤ 3 * 4 * 2 := by decide

-- Erlaubt sind hier Apfel und Birne, ausgewählt wird nur Apfel.
theorem card180 : "Apfel" ∈ ["Apfel", "Birne"] ∧
    (∀ apple pear : Nat, 1 * apple + 0 * pear = apple) := by simp

-- Gleiche Richtung bei verschiedenem Maßstab ergibt verschiedene Rasterpunkte.
theorem card181 : (2 * 3, 0) ≠ (3 * 3, 0) := by decide

private def pairs (a b : Nat) :=
  (List.range a).flatMap (fun x => (List.range b).map (fun y => (x, y)))

-- Alle Möglichkeiten für zwei freie Kästchen mit je drei Werten.
theorem card182 : (pairs 3 3).length = 9 ∧ (pairs 3 3).Nodup := by decide

-- Zwei dreistufige Stellen und eine fünfstufige Stelle im Zahlenschloss.
theorem card183 : ((pairs 3 3).flatMap (fun _ => List.range 5)).length = 45 ∧
    3 ^ 2 * 5 = 45 := by decide

-- Zwölf Zahlen ergeben auf einer Sechseruhr genau sechs verschiedene Anzeigen.
theorem card184 : ((List.range 12).map (fun n => n % 6)).eraseDups.length = 6 := by decide

-- Die strengere Teilbarkeitsregel impliziert hier die schwächere, die Umkehrung scheitert.
theorem card185 : (∀ n : Nat, 6 ∣ n → 3 ∣ n) ∧ ¬ 6 ∣ 3 := by
  exact ⟨fun _ h => Nat.dvd_trans (by decide : 3 ∣ 6) h, by decide⟩

private def primeTest (n : Nat) : Bool :=
  n > 1 && (List.range n).all (fun k => k < 2 || n % k != 0)

-- Alle möglichen echten Teiler ab zwei werden in diesem kleinen Intervall geprüft.
theorem card186 : [11,12,13].filter primeTest = [11,13] := by decide

-- Startwagen und drei Zusatzwagen des Beispielzugs.
theorem card187 : 20 + 3 * 15 = 65 := by decide

-- Beispiel einer neunstelligen Liste mit zwei gleich langen Seiten.
theorem card188 : ([0,1] ++ [2,3,4,5,6] ++ [7,8]).length = 9 := by decide

-- Zwei Rechenwege stimmen mit einer festen Skala und einem Zusatz pro Variante überein.
theorem card189 : ∃ c : Nat, c ≠ 0 ∧ ∀ t : Nat, ∃ aux : Nat, ∀ x : Nat,
    c * x + 2 * t = aux + x + x := by
  refine ⟨2, by decide, fun t => ⟨2*t, fun x => ?_⟩⟩
  omega

-- Vielfache eines waagerechten Trägers erreichen den senkrechten Punkt nicht.
theorem card190 : ¬ ∃ k : Int, (k * 1, k * 0) = (0, 1) := by simp

-- Kein von null verschiedenes Objekt hat bei Verdopplung zugleich das dreifache Ergebnis.
theorem card191 : ¬ ∃ x : Int, x ≠ 0 ∧ 2*x = 3*x := by
  intro ⟨x, hn, h⟩
  omega

-- Ein kleines Routenbudget erlaubt verschiedene Entscheidungen für zwei Gruppen.
theorem card192 : ∃ a b : Nat, a ≠ b ∧ 0 < a ∧ 0 < b ∧ a + b ≤ 5 :=
  ⟨2, 3, by decide⟩

-- Zwei freigegebene Etiketten bestehen den Modelltest, ein drittes fällt durch.
theorem card193 : (∀ label ∈ [2,4], label % 2 = 0) ∧ 3 % 2 ≠ 0 := by simp

-- Die einzige ganzzahlige Nullstelle des ursprünglichen Etiketts.
theorem card194 (x : Int) : x - 1 = 0 ↔ x = 1 := by omega

private def keepFirst (p : Nat × Nat) := (p.1, 0)

-- Ein Filter behält die erste Koordinate und trifft das angegebene Ziel.
theorem card195 : (∃ p, keepFirst p = (7,0)) ∧ keepFirst (7,0) = (7,0) :=
  ⟨⟨(7,3), rfl⟩, rfl⟩

-- Ganze Meter werden immer durch dieselbe Regel in ganze Zentimeter übersetzt.
theorem card196 : ∃ convert : Nat → Nat, ∀ m : Nat, convert m = m * 100 :=
  ⟨fun m => m * 100, fun _ => rfl⟩

-- Dieselbe Grundzahl sieben mit zwei Faktoren und einem festen Zusatz.
theorem card197 : 2 * 7 + 1 = 15 ∧ 3 * 7 + 1 = 22 := by decide

-- In einer kleinen Liste kommt das doppelte Muster bei einem echten Beispiel vor.
theorem card198 : (∃ x ∈ [0,3], x ≠ 0 ∧ 2 * x = 6) ∧
    ¬ (∃ x ∈ [0,3], x ≠ 0 ∧ 2 * x = 0) := by simp

-- Die vier Zeilen und drei Potenzen sind hier jeweils ab null nummeriert.
theorem card199 : (pairs 4 3).length = 12 ∧ (pairs 4 3).Nodup := by decide

-- Beide größten gemeinsamen Teiler sind für das Hilfsprodukt eins.
theorem card200 : Nat.gcd 5 (7 * 11) = 1 ∧ Nat.gcd 12 (7 * 11) = 1 := by decide

end ConstructionChecks
