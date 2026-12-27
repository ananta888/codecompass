import Std
/- Elementare Beispiele zum Schlussbeweis. Die Beispiele prüfen nur den genannten
   Rechenschritt, nicht die Sätze des Originalprojekts. -/
namespace FinalChecks

-- Alle drei nummerierten Plätze bleiben fest.
theorem card001 (f : Fin 3 → Fin 3) (h : ∀ i, f i = i) : f = id := funext h

-- Zwei Abstände sind gleich, nach dem Verschieben des Endes verschieden.
theorem card002 : 3 - 1 = 5 - 3 ∧ 3 - 1 ≠ 6 - 3 := by decide

-- Vier verschiedene Schubladennummern zwischen 0 und 2 sind unmöglich.
theorem card003 (a b c d : Fin 3) :
    a = b ∨ a = c ∨ a = d ∨ b = c ∨ b = d ∨ c = d := by omega

-- Zwei Mindestbedingungen zugleich ab zehn.
theorem card004 (x : Nat) (h : 10 ≤ x) : 5 ≤ x ∧ 8 ≤ x := by omega

-- Verdopplung eines Exponenten beim Ersetzen von x durch x².
theorem card005 (x : Nat) : (x^2)^4 = x^8 := (Nat.pow_mul x 2 4).symm

-- Zwei Vergrößerungen der Exponenten hintereinander.
theorem card006 : (5 * 2) * 3 = 30 := by decide

-- Vier Gruppen zu je drei Stellen.
theorem card007 : 4 * 3 = 12 ∧ 6 * 2 = 12 := by decide

-- Genau sieben Markierungen, die letzte Karte zählt nicht mit.
theorem card008 : ([1,1,1,1,1,1,1,0].filter (· == 1)).length = 7 := by decide

-- Eine Vierteldrehung und drei weitere ergeben eine volle Drehung.
theorem card009 : (1 + 3) % 4 = 0 := by decide

-- Drei Zweierfaktoren.
theorem card010 : 2^(2+1) ∣ 24 ∧ 24 ≠ 8 := by decide

-- Verschiedene ganze Zahlen können denselben Rest haben.
theorem card011 : 2 % 5 = 7 % 5 := by decide

-- Zweimal verdoppeln oder direkt vervierfachen.
theorem card012 (n : Nat) : 2 * (2 * n) = 4 * n := by omega

-- Nach dem Teilen ist immer noch ein Faktor drei vorhanden.
theorem card013 : 3 ∣ (71+1)/4 ∧ (79+1)/4 = 20 := by decide

-- Eine strenge Grenze schließt den Rand aus.
theorem card014 : ¬ (64 < 64) ∧ 64 < 65 := by decide

-- Beispiel für die Auswahl nach der Teilereigenschaft.
theorem card015 : 3 ∣ 12 ∧ ¬ (5 ∣ 12) := by decide

-- Vier Pakete zu je fünfzehn.
theorem card016 : 3 * 5 ∣ 60 ∧ 60 / 15 = 4 := by decide

-- 8 und 9 haben nur den Teiler eins gemeinsam, 8 und 12 auch vier.
theorem card017 : Nat.gcd 8 9 = 1 ∧ Nat.gcd 8 12 = 4 := by decide

-- Konkrete Zerlegung von x² − 1 beim Wert x = 5.
theorem card018 : 5^2 - 1 = (5-1)*(5+1) := by decide

-- Untere Schranke weitergeben.
theorem card019 (f g : Int) (lo : 10 ≤ g) (h : g ≤ f) : 10 ≤ f := by omega

-- Strikt getrennte Grenzen.
theorem card020 (f g : Int) (a : f ≤ 8) (b : 11 ≤ g) : f < g := by omega

-- Wie aus strikt kleiner die schwächere Aussage folgt.
theorem card021 (x y : Nat) (h : x < y) : x ≤ y := Nat.le_of_lt h

-- Wer zur Gruppe gehört, hat die feste Markierung.
theorem card022 (P : Nat → Prop) (f : Nat → Int) (h : ∀ i, P i → f i = -1)
    (i : Nat) (a : P i) : f i = -1 := h i a

-- Eine positive Untergrenze genügt.
theorem card023 (x y : Int) (a : 0 < x) (b : x ≤ y) : 0 < y := by omega

-- Abstand zur Null.
theorem card024 : Int.natAbs (-7) = 7 := by decide

-- Null selbst ist nichtnegativ.
theorem card025 : (0 : Int) ≤ 0 := by decide

-- Der Rest ist eins.
theorem card026 : 31 % 15 = 1 ∧ 46 % 15 = 1 := by decide

-- Quadriertes Verhältnis.
theorem card027 : 6^2 / 3^2 = 4 ∧ 3^2 = 9 := by decide

-- Vergleich mit einem festen Nenner.
theorem card028 : 15 / 5 = 3 := by decide

-- Acht Beiträge von mindestens vier.
theorem card029 (n : Nat) (h : 4 ≤ n) : 32 ≤ 8*n := by omega

-- Gleiche Richtungen lassen sich mit entgegengesetzten Vorzeichen auslöschen.
theorem card030 (x : Int) : x + (-x) = 0 := by omega

-- Eine andere Gewichtung kann das Ergebnis ändern.
theorem card031 : (2 + 8)/2 ≠ (2 + 2*8)/3 := by decide

-- Der linke Rand gehört zum Suchfenster.
theorem card032 : ∃ u : Nat, 3 ≤ u ∧ u ≤ 3^2 ∧ u ≠ 6 := ⟨3, by decide⟩

-- Die Obergrenze ist das Doppelte.
theorem card033 : 2 * 7 = 14 ∧ 2 * 9 = 18 := by decide

-- Eine Koordinate bestimmt nicht die andere.
theorem card034 : ((3,4) : Nat × Nat).1 = (3,7).1 ∧ (3,4) ≠ (3,7) := by decide

-- Die Differenz von Anzahlen.
theorem card035 : (5 : Int) - 3 = 2 := by decide

-- Vielfache eines waagerechten Pfeils reichen nicht nach oben.
theorem card036 (n : Int) : (n,0) ≠ ((0,1) : Int × Int) := by intro h; exact (by decide : (0:Int) ≠ 1) (congrArg Prod.snd h)

-- Fast alles ist weniger als alles.
theorem card037 : 99 < 100 := by decide

-- Die Summe der Beträge übersteigt den Betrag der Summe.
theorem card038 : Int.natAbs 5 + Int.natAbs (-5) = 10 ∧ Int.natAbs (5-5) = 0 := by decide

-- Der erste Beitrag fällt weg.
theorem card039 (n x y : Int) : n * (x-x) + y = y := by simp

-- Die Spiegelung ist nur als Voraussetzung gegeben. Koordinaten in Zehnteln.
theorem card040 (hasZero : Int → Prop)
    (right : ∀ x, 5 < x → ¬hasZero x)
    (mirror : ∀ x, x < 5 → hasZero x → hasZero (10-x))
    (x : Int) (h : hasZero x) : x = 5 := by
  by_cases a : x < 5
  · exact False.elim (right (10-x) (by omega) (mirror x a h))
  · by_cases b : 5 < x
    · exact False.elim (right x b h)
    · omega

-- Zähler und Nenner für dieselbe Stufe.
theorem card041 (n : Nat) (h : 0 < n) : (3*n)/n = 3 := Nat.mul_div_cancel 3 h

-- Ein halber Schritt auf einem Gitter mit Abstand zwei verlässt das Gitter.
theorem card042 (k : Int) : (2*k+1) % 2 = 1 := by omega

-- Eine erhöhte Grenze muss nicht erreicht werden.
theorem card043 : 6 < 5 + 3 := by decide

-- Der gemeinsame Faktor in drei Richtungen.
theorem card044 : 2^3 = 8 := by decide

-- Ein Korrekturfaktor kann das Produkt ändern.
theorem card045 : 2 * (3*4) ≠ 3*4 := by decide

-- Zwei verschiedene Richtungen können je eine Gerade aufspannen.
theorem card046 : ((1,0) : Nat × Nat) ≠ (0,1) := by decide

-- Dieselbe Regel kann zwei Ergebnisse liefern.
theorem card047 : 2*3 ≠ 2*4 := by decide

-- Dieselbe Fläche bei verschiedenen Seitenlängen.
theorem card048 : 2 * 6 = 3 * 4 ∧ (2,6) ≠ (3,4) := by decide

-- In einer einelementigen Auswahl stimmen alle Einträge überein.
theorem card049 (x y : Nat) (a : x ∈ [7]) (b : y ∈ [7]) : x = y := by
  simp at a b
  omega

-- Eine leere Auswahl enthält höchstens einen Eintrag.
theorem card050 (x y : Nat) (a : x ∈ ([] : List Nat)) : x = y := by simp at a
end FinalChecks
