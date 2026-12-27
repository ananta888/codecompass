import Std

/-! Rechenproben und Modelle zu den Karten 101–150. Die Aussagen betreffen nur
die Beispiele. Die allgemeinen Sätze der Originaldateien bleiben eigenständig.
Brüche werden bei Bedarf durch ganze Anzahlen gleich großer Teile dargestellt. -/
namespace ArithmeticChecks

-- Im Bruch 7/1 enthält der Nenner keinen Faktor 3.
theorem card101 : 7 / 1 = 7 ∧ ¬ (3 ∣ (1 : Nat)) := by decide

-- Gemeinsamer Nenner und Minimalität für Viertel und Sechstel.
theorem card102 : 12 = 4 * 3 ∧ 12 = 6 * 2 ∧
    ∀ n : Nat, 0 < n → 4 ∣ n → 6 ∣ n → 12 ≤ n := by
  refine ⟨rfl, rfl, ?_⟩
  intro n hn h₄ h₆
  omega

-- 0, 1, 2 zählen halbe Schritte. Der Bogen trifft die Nulllinie nur an den Enden dieser Liste.
theorem card103 : let arc := fun x : Int => x * (2 - x)
                  arc 0 = 0 ∧ arc 2 = 0 ∧ arc 1 ≠ 0 := by decide

-- Drei Meter einzeln oder zusammen in Zentimeter umrechnen.
theorem card104 : 100 + 100 + 100 = 3 * 100 ∧ 3 * 100 = 300 := by decide

-- Zwei Pläne mit genau einem unterschiedlichen Eintrag.
theorem card105 : [1, 2, 3] ≠ [1, 4, 3] := by decide

private def mirror (p : Int × Int) := (p.1, -p.2)

-- Spiegelung der beiden Beispielpunkte an der waagerechten Achse.
theorem card106 : mirror (4, -2) = (4, 2) ∧ mirror (2, 3) = (2, -3) := by decide

-- Zwei Halbierungen des ganzzahligen Messwerts 8.
theorem card107 : 4 = 2 * 2 ∧ 8 / 2 = 4 ∧ 8 / 2 / 2 = 2 := by decide

-- Teilbarkeit der vorgeschlagenen Faktoren bei den Nennern 2 und 3.
theorem card108 : 2 ∣ 6 ∧ 3 ∣ 6 ∧ 2 ∣ 4 ∧ ¬ (3 ∣ (4 : Nat)) := by decide

-- Zwei entgegengesetzte Pfeile auf der Zahlengeraden.
theorem card109 : ((3 : Int) + (-3)) ^ 2 = 0 := by decide

-- Beim Rechteck ist das Flächenquadrat das Produkt der Seitenquadrate.
theorem card110 : (2 * 4)^2 = 2^2 * 4^2 ∧ (2 * 4)^2 = 64 := by decide

-- Höhe in ganzen Einheiten bis 3 bei fester Breite 3, mit erreichter Obergrenze.
theorem card111 : (∀ h : Nat, h ≤ 3 → (3 * h)^2 ≤ 81) ∧ (3 * 3)^2 = 81 := by
  refine ⟨?_, rfl⟩
  intro h hh
  have casesH : h = 0 ∨ h = 1 ∨ h = 2 ∨ h = 3 := by omega
  rcases casesH with rfl | rfl | rfl | rfl <;> decide

-- Grenzfall eines geraden Prismas mit Grundfläche 6 und Höhe 2.
theorem card112 : (6 * 2)^2 = 6^2 * 4 ∧ (6 * 2)^2 = 144 := by decide

private def dot (p q : Int × Int) := p.1 * q.1 + p.2 * q.2
private def turn (p : Int × Int) := (-p.2, p.1)

-- Rechtwinklige Beispielpfeile vor und nach einer Vierteldrehung.
theorem card113 : dot (2, 0) (0, 3) = 0 ∧ dot (turn (2, 0)) (turn (0, 3)) = 0 := by decide

-- Nur die Längen der Intervalle mit Endpunkten 3, 3 beziehungsweise 3, 4.
theorem card114 : 3 - 3 = 0 ∧ 0 < (4 : Nat) - 3 := by decide

-- Ein einziger Maßstab für drei markierte Orte auf einer Geraden.
theorem card115 : ∃ k : Nat, k * 2 = 6 ∧ k * 3 = 9 ∧ k * 5 = 15 := by
  exact ⟨3, rfl, rfl, rfl⟩

-- Die Vielfachen von 5 sind genau die Vielfachen von −5 über den ganzen Zahlen.
theorem card116 (n : Int) : (∃ k : Int, n = 5 * k) ↔ (∃ k : Int, n = -5 * k) := by
  constructor
  · rintro ⟨k, rfl⟩
    exact ⟨-k, by omega⟩
  · rintro ⟨k, rfl⟩
    exact ⟨-k, by omega⟩

-- Flächenvergrößerung bei den Längenfaktoren 2 und 3.
theorem card117 : 3 * 2^2 = 12 ∧ 3 * 3^2 = 27 := by decide

-- Zahlenbeispiel für den Unterschied zwischen einer Grenze je Wert und einer für alle.
theorem card118 : (∀ n : Nat, ∃ c : Nat, n < c) ∧ ¬ (∃ c : Nat, ∀ n : Nat, n < c) := by
  refine ⟨fun n => ⟨n + 1, Nat.lt_succ_self n⟩, ?_⟩
  rintro ⟨c, h⟩
  exact (Nat.lt_irrefl c) (h c)

-- Nur die endliche Produktumordnung und der ausgeschlossene Randwert.
theorem card119 : (2 * 3) * (5 * 7) = (2 * 5) * (3 * 7) ∧ ¬ (1 < (1 : Nat)) := by decide

-- Bei 1,01 bleibt ein Hundertstel Abstand zu 1. Hundert davon ergeben ein Ganzes.
theorem card120 : 101 - 100 = 1 ∧ 100 * (101 - 100) = 100 := by decide

-- In 6 steckt genau eine 2, in 5 keine.
theorem card121 : 2 ∣ 6 ∧ ¬ (4 ∣ (6 : Nat)) ∧ ¬ (2 ∣ (5 : Nat)) := by decide

-- Der Nenner des Dreiermesswerts ist hier die höchste teilende Dreierpotenz.
theorem card122 : 3^3 = 27 ∧ 3^3 ∣ 27 ∧ ¬ (3^4 ∣ (27 : Nat)) := by decide

-- Gewichte addieren und einmal die zugehörigen Größenlimits multiplizieren.
theorem card123 : 1 + 1 + 3 = 5 ∧ 2 * 4 * 8 = 2^(1 + 2 + 3) := by decide

-- Beispiel für die Verkettung zweier Potenzen mit Hochzahlen 3 und 4.
theorem card124 : 3 * 4 = 12 ∧ (2^3)^4 = 2^12 := by decide

-- Im Modell der Zweiermessung steht jeder Faktor 2 im Nenner für eine Verdopplung.
theorem card125 : [1, 3, 5].map (fun n => n * 2) = [2, 6, 10] ∧ 2^1 > (1 : Nat) := by decide

-- Der halbe Abstand wird durch Verdoppeln aus der Gleichung entfernt.
theorem card126 : ¬ ∃ n : Int, 2 * n = 3 * 1 := by omega

private def move (p v : Int × Int) := (p.1 + v.1, p.2 + v.2)

-- Nur mit gespiegeltem Pfeil stimmt in diesem Beispiel der Zielpunkt.
theorem card127 : mirror (move (1, 2) (2, 3)) = move (mirror (1, 2)) (mirror (2, 3)) ∧
    mirror (move (1, 2) (2, 3)) ≠ move (mirror (1, 2)) (2, 3) := by decide

-- Ein Spielkatalog mit zwei verschiedenen Einträgen für dieselbe Kennzahl.
theorem card128 : ∃ a b : Int, a ≠ b ∧ a^2 = 9 ∧ b^2 = 9 := by
  exact ⟨3, -3, by decide⟩

-- Anzahlen von Sechsteln für Drittel und Hälften. Fünftel passen nicht ins Raster.
theorem card129 : 3 * 2 = 6 ∧ 2 * 3 = 6 ∧ ¬ (5 ∣ (6 : Nat)) := by decide

-- Waagerechter Anteil in halben Einheiten, mit zwei Hälften pro ganzer Einheit.
theorem card130 : let step := 1
                  step + step = 2 ∧ (step + step) / 2 = 1 := by decide

-- In halben Einheiten wird der Grundschritt von einem ganzen Schritt abgezogen.
theorem card131 (h : Int) : ((2 : Int) - 1, (0 : Int) - h) = mirror (1, h) := by
  simp [mirror]

-- Prüfdifferenz des ausgeschlossenen Zahlenpaars.
theorem card132 : (3 : Int)^3 - 27 * 1^2 = 0 := by decide

-- Nur die Rechenbedingung der beiden erlaubten Zahlenpaare.
theorem card133 : (0 : Int)^3 ≠ 27 * 1^2 ∧ (2 : Int)^3 ≠ 27 * 1^2 := by decide

-- Verdreifachte gerade Zahlen als 3 mal 2 mal eine ganze Zahl.
theorem card134 : (∃ n : Int, 3 * (2 * n) = 12) ∧ ¬ (∃ n : Int, 3 * (2 * n) = 15) := by
  exact ⟨⟨2, rfl⟩, by omega⟩

-- Bei jeder natürlichen Länge ist die Rückteilung nach Vervierfachung exakt.
theorem card135 (n : Nat) : 4 * n / 4 = n := Nat.mul_div_cancel_left n (by decide)

-- Beide Maßstabsänderungen für die Kästchen im Bauplan sind ohne Rest möglich.
theorem card136 : 9 = 3 * 3 ∧ 9 / 3 = 3 ∧ 6 / 2 = 3 := by decide

-- Die neue rechteckige Zelle ist sechs Einheiten breit und zwei hoch.
theorem card137 : (3 * 2) * (1 * 2) = 3 * 2^2 ∧ 3 * 2^2 = 12 := by decide

-- Farbwechsel zwischen zwei Farben als Spielregel für aufeinanderfolgende Bahnen.
theorem card138 : let color := fun n : Nat => n % 2
                  color 0 ≠ color 1 ∧ color 0 = color 2 := by decide

-- Nur das Einsetzen beider Beispielwerte in die Formel für die zweite Kennzahl.
theorem card139 : 4 * (1 : Int)^3 - 3 * 1 = 1 ∧ 4 * (2 : Int)^3 - 3 * 2 = 26 := by decide

-- Probe mit 2 als freiem Parameter ohne Annahme eines zugehörigen Gitters.
theorem card140 : (2 : Int)^4 - 64 = -48 := by decide

-- Bei den Kennzahlen 2 und 1 werden zwei verschiedene Höhen für x = 1 geprüft.
theorem card141 : let onCurve := fun x y : Int => y^2 = 4 * x^3 - 2 * x - 1
                  ¬ onCurve 1 2 ∧ onCurve 1 1 := by decide

-- Auf einem Raster in halben Einheiten liegen nur gerade Marken im Ganzzahlgitter.
theorem card142 : (2 ∣ (2 : Nat)) ∧ ¬ (2 ∣ (1 : Nat)) := by decide

-- Zwei Drittelschritte treffen keine ganzzahlige Marke, zwei halbe Schritte schon.
theorem card143 : (¬ ∃ n : Int, 3 * n = 1 + 1) ∧ 2 * 1 = 1 + 1 := by
  exact ⟨by omega, rfl⟩

-- Bei z = −t liegt die verschobene Stelle im Beispielgitter der Vielfachen von 5.
theorem card144 (t : Int) : -t + t = 0 ∧ (5 : Int) ∣ -t + t := by omega

-- Punktesumme für einen Zweier und zwei Dreier.
theorem card145 : [2, 3, 3].sum = 8 ∧ [1, 1, 2].sum = 4 := by decide

-- Sprungmodell auf dem Zahlenstrahl. In jedem Raster mit n+1 Teilen pro Einheit
-- haben die Marken 0 und 1/(n+1) unterschiedliche Werte, unabhängig von der Feinheit.
theorem card146 (n : Nat) :
    let spike := fun k : Nat => if k = 0 then 1 else 0
    ∃ k : Nat, 0 < k ∧ k ≤ n + 1 ∧ spike 0 ≠ spike k := by
  exact ⟨1, by decide, by omega, by decide⟩

-- Flächenverhältnisse bei Verdopplung und Verdreifachung im Quadratgitter.
theorem card147 : 2^2 / 1^2 = 4 ∧ 3^2 / 1^2 = 9 := by decide

-- Endliches Ausmultiplizieren und der Beitrag der beiden größeren Faktoren.
theorem card148 : (1 + 2) * (1 + 3) = 1 + 2 + 3 + 6 ∧ 2 * 3 = 6 := by decide

-- Die Eingabe 3 widerlegt die konstante Ausgabe 1 für diese Spielregel.
theorem card149 : ¬ ∀ n : Nat, (if n % 2 = 0 then (1 : Int) else -1) = 1 := by
  intro h
  have h₃ := h 3
  contradiction

-- Die genaue Zerlegung der Beispielzahl und das Fehlen des Faktors 5.
theorem card150 : 72 = 2^3 * 3^2 ∧ ¬ (5 ∣ (72 : Nat)) := by decide

end ArithmeticChecks
