import Std

/- Diese Aufgaben prüfen nur die Rechenbeispiele und logischen Teilschritte
der Lernkarten. Keine der analytischen oder geometrischen Originalaussagen
wird hier vorausgesetzt oder als Ergebnis beansprucht. -/
namespace AnalyticChecks

-- Drei Inselhöhen mit derselben positiven Untergrenze.
theorem card051 : 0 < 2 ∧ 2 ≤ 4 ∧ 2 ≤ 2 ∧ 2 ≤ 7 := by decide

-- Für q = 3 und t = 2 prüfen wir den Nenner der Kehrzahl und die Skalierung eines Beispielbetrags.
theorem card052 : 3 * 2 = 6 ∧ 2 * 4 = 8 ∧ 2 * 4 ≠ 4 := by decide

-- Für q = 9 ist die positive Wurzel 3. Sie geht als Faktor ein.
theorem card053 : 3 ^ 2 = 9 ∧ 9 * 2 = 18 ∧ (3 * 2) * 4 = 24 := by decide

-- Ein möglicher Zahlenwert unterhalb der Obergrenze, kein gemessener Theta-Wert.
theorem card054 : 3 * 5 = 15 ∧ 12 ≤ 15 ∧ 12 ≠ 15 := by decide

-- Der Nullfaktor reicht im ganzzahligen Rechenbeispiel aus.
theorem card055 (a : Int) : a * 0 = 0 := by simp

-- Die hintere Fläche beträgt 7. Wir rechnen mit ganzen Flächeneinheiten.
theorem card056 (front : Nat) (h : front + 7 ≤ 2 * 7) : front ≤ 7 := by omega

-- Streifengrenzen und 1,8 in Zehnteln.
theorem card057 : 5 ≤ 18 ∧ 18 ≤ 20 := by decide

-- Nur die Werte der beiden Profile und ihrer gemeinsamen Grenze bei null.
theorem card058 : 0 < 3 ∧ 1 < 3 := by decide

-- Abstände von null in halben Einheiten für −1, 0 und ½.
theorem card059 : (-2 : Int).natAbs ≤ 2 ∧ (0 : Int).natAbs ≤ 2 ∧
    (1 : Int).natAbs ≤ 2 := by decide

-- Wir bestimmen die Tabellenstelle und halbieren einen fiktiven geraden Tabellenwert.
theorem card060 : 2 + 1 = 3 ∧ 14 / 2 = 7 := by decide

-- Nenner und Zähler des einzelnen Beitrags 1/9, keine ganze Reihe.
theorem card061 : ((1, 3 ^ 2) : Nat × Nat) = (1, 9) := by decide

-- Die Stelle 3 liegt rechts von null und außerhalb des Streifens bis 2.
theorem card062 : 0 < 3 ∧ ¬ (3 ≤ 2) := by decide

-- Vollständige Liste der fünf möglichen Quadratreste und Vorzeichenwechsel bei Rest 2.
theorem card063 : (∀ n : Fin 5, n.val ^ 2 % 5 ≠ 2) ∧ (-1 : Int) * (-1) = 1 := by decide

-- Resttest für 7 samt Teilerfremdheit und abweichendem Vorzeichen.
theorem card064 : 7 % 3 = 1 ∧ 7 % 5 = 2 ∧ Nat.gcd 7 15 = 1 ∧
    (1 : Int) * (-1) ≠ 1 := by decide

-- Gewicht 16 wird zweimal geviertelt, der Ausgangsfaktor 1 zweimal verdoppelt.
theorem card065 : (1 * 2 * 2) * (16 / 4 / 4) = (1 * 16) / 4 := by decide

-- Die Flächenformel ist vorgegeben. Nur die Bruchrechnung 2/8 = 1/4 wird geprüft.
theorem card066 : 2 ^ (2 + 1) = 8 ∧ (1 * 2) * 4 = 1 * 8 := by decide

-- Für die Gerade x + 3 ändert sich beim Wechsel des Mittelpunkts der konstante Term.
theorem card067 (x : Int) : x + 3 = (x - 2) + 5 ∧ (3 : Int) ≠ 5 := by omega

-- Die Eingabe 0,9 liegt außerhalb des garantierten Bereichs, gemessen in Zehnteln.
theorem card068 : ¬ (10 ≤ 9) := by decide

-- Die beiden Zerlegungen zeigen im Beispiel den Unterschied der Primfaktoren.
theorem card069 : 9 = 3 ^ 2 ∧ 10 = 2 * 5 ∧ 2 ≠ 5 ∧ Nat.gcd 2 5 = 1 := by decide

-- Als Beispiel ist (z − 3)² bei 4 ungleich null. Bei 5 prüfen wir den gekürzten Quotienten.
theorem card070 : ((4 : Int) - 3) ^ 2 ≠ 0 ∧
    ((5 : Int) - 3) * (2 * (5 - 3)) = 2 * (5 - 3) ^ 2 := by decide

-- Zerlegung des Zählers in ganzen Zahlen und Einsetzen in den verbleibenden Faktor.
theorem card071 (x : Int) : x * x - 1 = (x - 1) * (x + 1) ∧ (1 : Int) + 1 = 2 := by
  constructor
  · rw [Int.sub_mul, Int.mul_add, Int.one_mul, Int.mul_one]
    omega
  · decide

-- Nur die Logik der Folgerung. Ein verschwindender Teil erzwingt ohne Zusatzregel keine zweite Null.
theorem card072 : ∃ residue error : Int, residue = 0 ∧ error ≠ 0 := by
  exact ⟨0, 3, by decide⟩

-- Die Radien 1/10 und 1/9 entsprechen 9 und 10 Neunzigsteln.
theorem card073 : 10 * 9 = 90 ∧ 9 * 10 = 90 ∧ 0 < 9 ∧ 9 < 10 := by decide

-- Vereinfachung der strikten Abschätzung bei Änderung null.
theorem card074 (value radius : Nat) (h : radius * 0 < value) : 0 < value := by
  simpa using h

-- Nur die Restbedingung für die Beispielzahl 17, kein Logarithmusfenster.
theorem card075 : 4 ^ 2 = 16 ∧ 17 % (4 ^ 2) = 1 := by decide

-- Grenze für die Anzahl der Muster bei T = 3.
theorem card076 (count : Nat) (h : count ≤ 3 ^ 2) : count ≤ 9 := h

-- Über jeder vorgegebenen natürlichen Grenze gibt es noch eine Quadratzahl.
theorem card077 (n : Nat) : n < (n + 1) ^ 2 := by
  rw [Nat.pow_two, Nat.mul_add, Nat.mul_one]
  omega

-- Zwei Türen mit getrennten Schlüsseln. Einzelne Lösungen reichen nicht für eine gemeinsame.
theorem card078 : (∀ door : Bool, ∃ key : Bool, key = door) ∧
    ¬ (∃ key : Bool, ∀ door : Bool, key = door) := by
  constructor
  · exact fun door => ⟨door, rfl⟩
  · rintro ⟨key, h⟩
    exact Bool.false_ne_true ((h false).symm.trans (h true))

-- Quadrat im Teiler von 12 und Wirkung des vorgegebenen Möbius-Werts null.
theorem card079 (weight : Int) : 12 % (2 ^ 2) = 0 ∧ weight * 0 = 0 := by
  exact ⟨by decide, by simp⟩

-- Nur der Widerspruch zwischen notwendiger Grenze und größerem Beispielwert.
theorem card080 (zero : Prop) (h : zero → 5 ^ 2 ≤ 20) : ¬ zero := by
  exact fun hz => (by decide : ¬ 5 ^ 2 ≤ 20) (h hz)

-- Eine einzige verletzte Bedingung reicht. Das Doppelte von 8 ist ein Quadrat.
theorem card081 : 2 * 8 = 4 ^ 2 := by decide

-- Jeder weitere Summand ist hier nichtnegativ.
theorem card082 (rest : Nat) : ¬ (5 ^ 2 + rest ≤ 20) := by omega

-- Zahl der Kopien und derselbe Gesamtbeitrag bei Wiederholung.
theorem card083 (a b : Int) : 0 * a + 4 * b = b + b + b + b := by omega

-- Eine Verschiebung der drei Funktionen verteilt sich auf die einzelnen Summanden.
theorem card084 (a b c : Int → Int) (x t : Int) :
    (fun z => a z + b z + c z) (x + t) = a (x + t) + b (x + t) + c (x + t) := rfl

-- Beim Multiplizieren mit null gehen Unterschiede verloren.
theorem card085 : 0 * 2 = 0 * 5 ∧ 2 ≠ 5 := by decide

-- Ein Schloss zeigt im Beispiel nur die Zehnerziffer, hier in einer Gruppe von zehn Einstellungen.
theorem card086 : (∀ n : Fin 10, (30 + n.val) / 10 = 3) ∧ 40 / 10 ≠ 3 := by decide

-- Beispiel einer Umgebung über Endziffern. Gleiche letzte drei Stellen erhalten eine Endnull.
theorem card087 (x y : Nat) (h : x % 10 = 0) (near : y % 1000 = x % 1000) :
    y % 10 = 0 := by omega

-- Die fünf Wahrheitswerte stehen für fünf einzelne Zulässigkeitsproben.
theorem card088 : [true, true, true, true, false].all id = false := by decide

-- Waage in Gramm mit Anzeige ganzer Kilogramm. Die Differenz ist ein Vielfaches von 10 Gramm.
theorem card089 : 1210 ≠ 1230 ∧ (1230 - 1210) % 10 = 0 ∧ 1210 / 1000 = 1230 / 1000 := by decide

-- Beispiel einer Verschiebung mit beliebigem ganzzahligen Ausgleichsfaktor.
theorem card090 (value : Nat → Int) (factor : Int) :
    factor * value (8 - 3) = factor * value 5 := rfl

-- Spiegelung der beiden Beispielpunkte an der waagerechten Achse.
theorem card091 : ((3, -(2 : Int)) : Int × Int) = (3, -2) ∧
    ((4, -(0 : Int)) : Int × Int) = (4, 0) := by decide

-- Ein Sichtfenster mit einer offenen Stelle liest den fünften Eintrag aus.
theorem card092 (a b c d : Int) :
    0 * a + 0 * b + 0 * c + 0 * d + 1 * 9 = 9 := by simp

-- Ein einzelner markierter Punkt wird um y verschoben. Der Vergleich liest die Überdeckung ab.
theorem card093 (y : Nat) :
    (if 0 + y = 0 then 1 else 0) = (if y = 0 then 1 else 0) := by simp

-- Streifen der Periode 3 bleiben gleich, eine einfache Ortsmarkierung wandert.
theorem card094 (x : Nat) : (x + 3) % 3 = x % 3 ∧ x + 3 ≠ x := by omega

-- Eine Bewegung um drei nach oben hat horizontale Änderung null.
theorem card095 (x y : Int) : (x + 0, y + 3) = (x, y + 3) := by simp

-- Zwei Wegstücke und ein beispielhafter Vorzeichenfaktor. Die Schrittzahl allein genügt nicht.
theorem card096 : 2 + 3 = 5 ∧ (-1 : Int) * (2 + 3) ≠ 5 := by decide

-- Der Punkt (−1, 0) liegt auf dem Einheitskreis und ist vom Ursprung verschieden.
theorem card097 : (-1 : Int) ^ 2 + 0 ^ 2 = 1 ∧ (-1 : Int) ≠ 0 := by decide

-- Die Zwölfstundenuhr und die Wirkung des neutralen Faktors.
theorem card098 : (7 + 12) % 12 = 7 ∧ (-1 : Int) * 1 = -1 := by decide

-- Bei einem Drittel Seitenlänge ist der Flächenfaktor ein Neuntel. Kreuzprodukt für 9/9 = 1.
theorem card099 : 0 < 3 ∧ 9 = 1 * (3 * 3) := by decide

-- Zwei verschiedene Vertreter desselben Restes.
theorem card100 : 7 ≠ 17 ∧ 7 % 5 = 2 ∧ 17 % 5 = 2 := by decide

end AnalyticChecks
