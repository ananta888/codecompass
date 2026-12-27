import Std

/- Rechenbeispiele und kleine Vergleichsmodelle aus dem Quiz.
   Die Originalaussagen über die analytischen Funktionen bleiben außerhalb dieser Tests. -/
namespace Quiz0

-- Positive Brüche p/q und r/s sind Kehrwerte, falls p·r = q·s.
private def reciprocal (p q r s : Nat) : Bool :=
  p > 0 && q > 0 && r > 0 && s > 0 && p * r == q * s

private def mirror (p : Int × Int) := (p.1, -p.2)

theorem card201 : reciprocal 2 1 1 2 ∧ reciprocal 4 1 1 4 := by decide
theorem card202 : 3 * 5 = 15 := by decide
-- (1/2)² · 4 = 1 mit beseitigtem Nenner.
theorem card204 : 1 ^ 2 * 4 = 2 ^ 2 ∧ 0 < 2 := by decide
theorem card207 : mirror (2, 3) = (2, -3) := by decide
theorem card210 : Prod.swap ("A","B") = ("B","A") := by decide
theorem card212 : 3 * 4 = 12 := by decide
-- Zwischen null und eins liegt keine ganze Zahl.
theorem card214 : (0 : Int) < 1 ∧ Int.toNat (1 - 0) = 1 := by decide
-- Erst q (verdoppeln), dann p (eins hinzufügen).
theorem card216 : ((fun n : Nat => n + 1) ∘ (fun n => 2 * n)) 4 = 9 := by decide
theorem card217 : [3, 5].map (2 * ·) = [6, 10] := by decide
theorem card218 : 12 / 3 = 4 ∧ 12 % 3 = 0 := by decide
theorem card219 : (3 : Int) + (-3) = 0 := by decide
theorem card223 : 1 * 8 = 8 := by decide
theorem card224 : mirror (0, 1) = (0, -1) := by decide
theorem card225 : 1 * (-6 : Int) = -6 := by decide
theorem card226 : 0 < 3 ∧ 3 ^ 2 = 9 := by decide
theorem card227 : 1 + 0 * 7 = 1 := by decide
theorem card230 : 2 * 3 = 6 ∧ 3 * 3 = 9 := by decide
theorem card232 : reciprocal 4 1 1 4 := by decide
theorem card234 : ¬ (7 ≤ 6) := by decide
theorem card235 : (fun x : Nat => x + 4) 0 = 4 := by decide
-- Selbstvergleich des Einheitsvektors (1,0).
theorem card236 : 1 * 1 + 0 * 0 = 1 := by decide
theorem card238 : (0 * 3, 0 * 4) = (0, 0) := by decide
theorem card240 : 1 * (-3 : Int) = -3 ∧ (-1 : Int) * (-3) ≠ -3 := by decide
theorem card249 : (6 : Int) + 3 + (-3) = 6 := by decide
theorem card251 : 0 * 42 = 0 := by decide
-- Größter ganzzahliger Wert bei der angegebenen Schranke.
theorem card252 : 10 * 2 ≤ 20 ∧ 20 < 10 * 3 := by decide
theorem card255 : (1 * 3, 1 * 7) = (3, 7) := by decide
theorem card257 : [[1,2,3], [4,5,6]].flatten.length = 6 := by decide
theorem card259 : 2 * (3 + 4) = 14 ∧ 2 * (3 + 4) = 2 * 3 + 2 * 4 := by decide
theorem card261 : 3 / 3 = 1 ∧ 3 % 3 = 0 := by decide
theorem card262 : [("links",2), ("rechts",3)].length = 2 := by decide
theorem card263 : (-1 : Int) ^ 2 = 1 := by decide
theorem card266 : reciprocal 1 2 2 1 := by decide
theorem card267 : 17 % 6 = 5 ∧ (17 % 6) % 3 = 2 ∧ 17 % 3 = 2 := by decide
theorem card269 : 3 * 4 = 12 := by decide
-- Exakte Halbierung, keine Rundung.
theorem card272 : 6 = 3 * 2 ∧ 6 / 2 = 3 := by decide
theorem card273 : ¬ ((101 : Nat) < 100) := by decide
theorem card275 : (0 : Int) * (-7) = 0 := by decide
theorem card276 : ([] : List Nat).foldl Nat.add 7 = 7 := by decide
theorem card278 : 2 * 3 = 6 ∧ 4 / 2 = 2 ∧ 4 % 2 = 0 := by decide
theorem card279 : List.range 3 = [0,1,2] := by decide
theorem card280 : 3 * 2 = 6 := by decide
-- Einfache lineare Abbildung mit Ausgabe 3·x.
theorem card285 : 3 * (5 * 2) = 5 * (3 * 2) := by decide
theorem card286 : mirror (mirror (2, 5)) = (2, 5) := by decide
theorem card291 : 12 % 4 = 0 ∧ 14 % 4 = 2 := by decide
theorem card296 : 4 * 3 = 12 := by decide
theorem card298 : 2 * 7 = 14 := by decide
theorem card299 : (2 + 6) / 2 = 4 ∧ (2 + 6) % 2 = 0 := by decide
theorem card303 : 1 * 0 + 0 * 1 = 0 := by decide
theorem card306 : -(3 : Int) + 3 = 0 ∧ -(0 : Int) = 0 := by decide
theorem card308 : ¬ (6 ≤ 5) := by decide
theorem card309 : (2 + 0, 5 + 0) = (2, 5) := by decide
-- Positive Wurzeln für zwei Quadratzahlen.
theorem card311 : 3 ^ 2 = 9 ∧ 5 ^ 2 = 25 ∧ 0 < 5 := by decide
theorem card314 : 1 * 11 = 11 := by decide
theorem card315 : 7 - 3 = 4 := by decide
theorem card325 : reciprocal 2 1 1 2 := by decide

end Quiz0
