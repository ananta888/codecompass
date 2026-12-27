import Std

/- Nur Rechenproben und elementare Modelle zu den Aufgaben.
   Die abstrakten Aussagen über Darstellungen und Integrale werden hier nicht bewiesen. -/
namespace Quiz4

private def mirror (p : Int × Int) := (p.1, -p.2)
private def dot (p q : Int × Int) := p.1 * q.1 + p.2 * q.2
private def reciprocal (p q r s : Nat) : Bool :=
  p > 0 && q > 0 && r > 0 && s > 0 && p * r == q * s

-- Beispiel einer Drehung um einen rechten Winkel. Wir vergleichen die Längenquadrate.
theorem card701 : dot (0,7) (0,7) = dot (7,0) (7,0) ∧ 7 ^ 2 = 49 := by decide
theorem card702 : (3 : Int).natAbs = (-3 : Int).natAbs ∧ (3 : Int) ≠ -3 := by decide
theorem card703 : dot (1,0) (0,1) = 0 := by decide
theorem card704 : 3 * 5 = 15 := by decide
theorem card705 : 12 - 5 = 7 := by decide
theorem card707 : 1 * 4 + 2 * 3 = 10 ∧ 1 * 3 + 2 * 4 = 11 ∧ 11 - 10 = 1 := by decide
theorem card709 : reciprocal 4 1 1 4 := by decide
theorem card710 : 3 * 4 = 12 := by decide
theorem card711 : 3 * 4 = 15 - 3 ∧ 3 * 4 = 12 := by decide
theorem card712 : (5 : Int) - 2 = 3 ∧ (2 : Int) - 5 = -3 := by decide
theorem card714 : ([1,3,5].filter (· < 5)).length = 2 := by decide
theorem card715 : 2 * 3 * 4 ≠ 0 ∧ 7 - 7 = 0 := by decide
theorem card716 : (1 : Int) + (-1) = 0 := by decide
theorem card717 : 1 ^ 2 = 1 ∧ 2 ^ 2 = 4 ∧ 2 ^ 2 ≠ 2 := by decide
-- Beispiel x = 2 und y = 3.
theorem card718 : 2 ^ 2 * 3 = 12 ∧ 3 ^ 2 * 2 = 18 := by decide
theorem card719 : 2 * 6 = 12 := by decide
theorem card720 : (8 : Int) - 3 = 5 ∧ (3 : Int) - 8 = -5 := by decide
theorem card721 : reciprocal 1 4 4 1 ∧ reciprocal 1 5 5 1 := by decide
theorem card722 : 2 * 3 * 4 = 24 := by decide
theorem card725 : (6 * 4) / 3 = 8 ∧ (6 * 4) % 3 = 0 := by decide
theorem card727 : 3 * 5 = 15 := by decide
theorem card728 : 8 + 9 = 17 := by decide
theorem card729 : ¬ (0 < (-2 : Int)) := by decide
theorem card731 : (-5 : Int) < -2 := by decide
theorem card733 : mirror (3,-4) = (3,4) := by decide
theorem card735 : 3 + 4 = 7 := by decide
theorem card736 : [1].length ≥ 1 ∧ [1].length ≠ 0 := by decide
theorem card737 : mirror (mirror (3,-2)) = (3,-2) := by decide
-- Gegenrichtungen auf der Zahlengeraden.
theorem card738 : (-4 : Int).natAbs = 4 ∧ (4 : Int).natAbs = 4 := by decide
-- Vergleich in Zehnteln.
theorem card739 : ¬ (10 ≤ 7) := by decide
theorem card740 : 2 + 4 + 1 = 7 := by decide
theorem card741 : 2 * 6 = 4 + 8 := by decide
theorem card742 : 3 ≤ 5 ∧ ¬ (7 ≤ 5) := by decide
theorem card744 : 0 * 37 = 0 := by decide
theorem card746 : 4 ≤ 5 := by decide
-- Rückrechnung durch Tausch der beiden Koordinaten.
theorem card747 : Prod.swap (Prod.swap (2,7)) = (2,7) := by decide
theorem card748 : 2 * 1 ≠ 3 * 1 := by decide
theorem card749 : 0 ^ 2 = 0 ∧ 0 ≤ (0 : Int) ^ 2 := by decide
theorem card750 : (-3 : Int) ^ 2 * 2 = 18 ∧ 2 ^ 2 = 4 := by decide
theorem card751 : 4 ^ 2 = 16 := by decide
theorem card754 : 1 ^ 2 = 1 ∧ 0 < 1 := by decide
theorem card755 : Nat.lcm 2 3 = 6 := by decide
theorem card756 : 4 * 3 ^ 2 = 36 := by decide
theorem card758 : ¬ (6 ≤ 5) := by decide
theorem card759 : (2 + 3) * 100 = 500 ∧ 2 * 100 + 3 * 100 = 500 := by decide
-- Koeffizient und Exponent der beiden Produktbeispiele.
theorem card762 : (2 * 3, 2 + 3) = (6, 5) ∧ (4 * 5, 1 + 2) = (20, 3) := by decide
theorem card768 : 7 + 3 = 10 := by decide
theorem card769 : (2 ^ 2) ^ 3 = 64 := by decide
theorem card770 : 3 * 4 = 12 := by decide
theorem card771 : 2 * 7 = 7 + 7 := by decide
theorem card772 : 7 ^ 0 = 1 := by decide
theorem card773 : ((List.range 6).filter (2 < ·)) = [3,4,5] := by decide
theorem card775 : 2 ^ 2 * 3 = 12 := by decide
theorem card779 : dot (0,1) (0,1) = 1 := by decide
-- Nur bei Höhe null bleibt im Beispiel die Spiegelung unverändert.
theorem card782 : mirror (2,0) = (2,0) ∧ mirror (2,1) ≠ (2,1) := by decide
theorem card783 : mirror (-2,5) = (-2,-5) := by decide
theorem card784 : 5 + 1 - 2 = 4 := by decide
theorem card785 : 2 * 3 * 4 = 24 := by decide
theorem card786 : (6 * 8) / 4 = 12 ∧ (6 * 8) % 4 = 0 := by decide
-- Gleichzeitige Vierteldrehung.
theorem card787 : dot (1,0) (3,1) = 3 ∧ dot (0,1) (-1,3) = 3 := by decide
theorem card790 : (fun x : Nat => x ^ 0) 8 = 1 := by decide
theorem card794 : 3 + 5 = 8 := by decide
theorem card801 : Nat.gcd 3 8 = 1 ∧ Nat.gcd 4 8 = 4 := by decide
-- Modell einer übernommenen Nullstelle mit zusätzlichem Faktor.
theorem card802 : ((3 : Int) - 3) * (3 + 2) = 0 := by decide
theorem card803 : 6 % 2 = 0 ∧ 7 % 2 = 1 := by decide
theorem card804 : (-(5 : Int)) < 0 := by decide
-- Beispiel einer Koeffizientenliste in aufsteigender Potenzreihenfolge.
theorem card805 : [2,0,4,1].length - 1 = 3 ∧ [2,0,4,1][3]? = some 1 := by decide
theorem card807 : (List.range 4).length = 4 := by decide
theorem card809 : 7 - 2 = 5 := by decide
theorem card810 : 2 * 5 = 10 := by decide
theorem card811 : 2 ^ 2 + 3 ^ 2 = 13 := by decide
theorem card812 : ((5 : Int) - 5 = 0) ∧ ((3 : Int) - 5 ≠ 0) := by decide
theorem card815 : 2 ≠ (1 : Nat) := by decide
-- Beispiel einer monischen Klammer X, die die Liste [2,5] um eine Stelle verschiebt.
theorem card816 : [0,2,5].all (· ≤ 5) ∧ [2,5].all (· ≤ 5) := by decide
theorem card818 : 2 ^ (5 * 1) = 32 := by decide
-- Kleinster ganzzahliger Signalbetrag im Rechenbeispiel.
theorem card822 : 4 * 2 < 12 ∧ 12 ≤ 4 * 3 := by decide
-- Abweichungen 0,4 und 0,6 in Zehnteln mit Grenze ½.
theorem card823 : 4 ≤ 5 ∧ ¬ (6 ≤ 5) := by decide
theorem card825 : ([] : List Nat).length ≤ 1 ∧ ¬ ([1,2].length ≤ 1) := by decide

end Quiz4
