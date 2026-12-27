import Std

/-! Geprüft werden ausschließlich die Beispielrechnungen und einige
vereinfachte Modelle. Bruchteile werden wo nötig in gleich großen
Einheiten gezählt. Die abstrakten Originalsätze sind eigenständig. -/
namespace Quiz1

theorem card326 : [1, 0, 1].map (fun n : Nat => n / 1) = [1, 0, 1] := by decide
theorem card327 : [8 * 1, 0 * 0, 5 * 1] = [8, 0, 5] := by decide
theorem card328 : (((2 : Int) + (-2)) / 2) = 0 := by decide
theorem card329 : ((List.range 10).map (fun x => x % 5)).eraseDups.length = 5 := by decide
theorem card330 : 1 * 2^2 * 3^2 = 36 := by decide
-- Vier Viertel beziehungsweise acht Achtel bilden eine Einheit.
theorem card331 : (4 * 1) / 4 = 1 ∧ (8 * 1) / 8 = 1 := by decide
-- Zehntel als Maßeinheit.
theorem card332 : ¬ ((11 : Nat) ≤ 10) := by decide
theorem card334 : 2 * 3 = 6 ∧ 2 * 4 = 8 := by decide
theorem card336 : [true, true, true, false].all id = false := by decide
theorem card337 : 3 * 100 / 100 = 3 := by decide
theorem card342 : 24 / (2 * 3) = 4 ∧ 24 % (2 * 3) = 0 := by decide
theorem card343 : let cm := fun n : Nat => n * 100; cm 3 = 300 ∧ cm 3 / 100 = 3 := by decide
theorem card344 : 2 * 100 = 200 := by decide
theorem card346 : (∀ n ∈ [1, 2], n ∈ [1, 2, 3]) ∧ 3 ∉ [1, 2] := by decide
-- Die Grundzahlen 1 und 5 werden erst vorwärts, dann rückwärts verschoben.
theorem card347 : [1,5].map (fun n : Nat => (n + 10) - 10) = [1, 5] := by decide
theorem card351 : 3 ≤ (3 : Nat) ∧ ¬ (4 ≤ (3 : Nat)) := by decide
theorem card352 : 3^2 * 2 = 18 := by decide
-- Vierteldrehung eines Pfeils mit Länge 7, geprüft über das Längenquadrat.
theorem card353 : (7 : Int)^2 + 0^2 = 0^2 + (-7 : Int)^2 ∧ 7^2 = 49 := by decide
theorem card354 : [0, 1, 2].filter (fun n => decide (n > 1)) = [2] := by decide
theorem card355 : 6 + 8 = 14 ∧ 2 ∣ (6 + 8 : Nat) := by decide
theorem card358 : ¬ (6 < (5 : Nat)) := by decide
theorem card359 : 3 + 2 = 5 ∧ (3 : Int) + (-2) = 1 := by decide
-- Drei Kopien zählen nach Normierung zusammen wie ein Original.
theorem card360 : [7, 7, 7].sum / 3 = 7 := by decide
theorem card361 : 4 * 3 = 12 ∧ 5 * 3 = 15 := by decide
theorem card363 : 2^3 = 8 ∧ ∀ x : Int, 0 * x ≠ 1 := by
  exact ⟨rfl, fun x => by simp⟩
theorem card365 : 3 * 4 = 12 ∧ ¬ (13 ≤ (3 * 4 : Nat)) := by decide
theorem card366 : [true, false].all id = false := by decide
-- Eine Vierteldrehung permutiert die Ecken des Quadrats.
theorem card368 : ([(1,1), (-1,1), (-1,-1), (1,-1)] : List (Int × Int)).map (fun p => (-p.2, p.1)) = [(-1,1), (-1,-1), (1,-1), (1,1)] := by decide
-- Dieselbe relative Lage nach Verschieben der ersten bzw. zweiten Höhe.
theorem card369 : ((4 : Int) + 3) - 7 = 4 - (7 - 3) ∧ 7 - 3 = 4 := by decide
private def mirror (p : Int × Int) := (p.1, -p.2)
theorem card370 : mirror (5, 1) = (5, -1) ∧ mirror (2, 3) = (2, -3) := by decide
theorem card371 : 2 * 3 = 6 ∧ 1 * 3 = 3 := by decide
theorem card373 : ([9, 4, 7].filter (fun n => decide (n > 4))).length = 2 := by decide
theorem card374 : 9 - 7 = 2 ∧ 7 - 5 = 2 := by decide
theorem card375 : 2 * 3 = 6 ∧ 4 * 3 = 12 := by decide
theorem card376 : [1, 1, 1, 1].sum = 4 := by decide
theorem card377 : 5 * 3 = 15 ∧ 5 * 2 = 10 := by decide
theorem card378 : 3 + 5 = 8 ∧ 2 + 7 = 9 := by decide
theorem card379 : (2, 3) ≠ (3, 2) ∧ ((2 : Int), (3 : Int)) = (-(-2), -(-3)) := by decide
theorem card380 : 3 + 4 = 7 ∧ 4 + 3 = 7 := by decide
theorem card381 : ¬ ∃ n : Int, 2 * n = 1 := by
  omega
-- Die Beiträge werden in Vierteln gezählt.
theorem card382 : [1, 1, 1, 1].sum = 4 ∧ [1, 1, 1, 1].sum / 4 = 1 := by decide
theorem card384 : 1 % 5 = 1 ∧ 1 % 3 = 1 := by decide
theorem card386 : 12 % 2 = 0 ∧ 12 % 3 = 0 := by decide
-- Innere Grenzen 2,9 und 3,1 in Zehnteln.
theorem card387 : 20 < (29 : Nat) ∧ 29 ≤ (31 : Nat) ∧ 31 < (40 : Nat) := by decide
theorem card388 : [0, 0, 0].set 1 1 = [0, 1, 0] := by decide
theorem card390 : 18 % 2 = 0 ∧ 18 % 3 = 0 ∧ 6 ∣ (18 : Nat) := by decide
theorem card391 : 8 % 5 = 3 ∧ 13 % 5 = 3 := by decide
theorem card392 : (6 - 1) % 5 = 0 := by decide
theorem card393 : 2 * 2 = 4 := by decide
theorem card395 : 1 < (2 : Nat) := by decide
theorem card396 : 2 * (1 * (-1 : Int)) = -2 := by decide
theorem card397 : 6 / 2 * 2 = 6 ∧ 6 * 2 / 2 = 6 := by decide
theorem card398 : 2 * 3 = 6 := by decide
theorem card399 : 2 * 5 = 10 ∧ 3 * 5 = 15 := by decide
theorem card401 : 2 * 3 = 6 ∧ 0 < (2 * 3 : Nat) := by decide
-- Modell mit festem Zähler 24 und Ausgangsfläche 3.
theorem card402 : 24 / (4 * 3) = (24 / 3) / 4 ∧ 24 / (4 * 3) = 2 := by decide
theorem card403 : 2 * 100 = 200 ∧ 2 * 100 - 1 = 199 := by decide
theorem card405 : -(-5 : Int) = 5 ∧ -(3 : Int) = -3 := by decide
theorem card406 : ([false, true, false].filter id).length = 1 := by decide
theorem card409 : 2^2 = 4 ∧ 3^2 = 9 ∧ 3^(2+2) = 9 * 3^2 := by decide
theorem card410 : 1 ≠ (6 : Nat) ∧ 1 % 5 = 6 % 5 := by decide
theorem card411 : [true, false, true, true].all id = false := by decide
theorem card412 : 4 * 3 = 12 ∧ 4 * (-2 : Int) = -8 := by decide
theorem card413 : (5 * 1) % 5 = 0 ∧ (5 * 1) / 5 = 1 := by decide
theorem card415 : 9 % 7 = 2 ∧ 16 % 7 = 2 := by decide
theorem card416 : 11 % 5 = 1 ∧ 12 % 5 = 2 := by decide
theorem card417 : 2 ∣ (6 : Nat) ∧ ¬ (2 ∣ (7 : Nat)) := by decide
theorem card419 : 8 * 1 = 8 := by decide
-- Keine Zehnerpotenz ist durch 3 teilbar. Also keine endliche Darstellung von 1/3.
theorem card421 (n : Nat) : 10^n % 3 = 1 := by
  induction n with
  | zero => rfl
  | succ n ih =>
    rw [Nat.pow_succ, Nat.mul_mod, ih]
theorem card422 : -(4 : Int) = -4 ∧ -(3 : Int) = -3 := by decide
theorem card424 : mirror (mirror (mirror (mirror (1, 3)))) = (1, 3) := by decide
theorem card427 : 2 * 3 % 5 = 1 := by decide
theorem card428 : (4 : Int)^2 + 0^2 = 0^2 + 4^2 ∧ 4^2 = 16 := by decide
theorem card429 : 13 % 6 = 1 ∧ 13 % 3 = 1 ∧ 13 % 2 = 1 := by decide
theorem card430 : 7 % 5 = 2 ∧ 11 % 5 = 1 := by decide
theorem card431 : 12 % 5 = 2 ∧ 17 % 5 = 2 := by decide
theorem card433 : ¬ (3 ∣ (10 : Nat)) ∧ ¬ (3 ∣ (11 : Nat)) := by decide
theorem card436 : 3^2 = 9 ∧ 3^3 = 27 := by decide
theorem card437 : 5 ∣ (5 : Nat) ∧ ¬ (25 ∣ (5 : Nat)) := by decide
theorem card438 : ((List.range 22).map (fun x => x % 11)).eraseDups.length = 11 := by decide
theorem card440 : 3 ∣ (12 : Nat) := by decide
theorem card445 : ¬ (2 ≤ (1 : Nat)) ∧ ¬ (2 ∣ (1 : Nat)) := by decide
theorem card446 : 3 * 4 = 12 := by decide
theorem card447 : 4 * 3 * 3 = 36 ∧ 36 % 12 = 0 ∧ 4 * 2 * 2 = 16 := by decide
theorem card448 : 3 ∣ (12 : Nat) ∧ ¬ (9 ∣ (12 : Nat)) ∧ 1 + 1 = 2 ∧ 2^2 * 3 = 12 := by decide
theorem card450 : 0 < (85 : Nat) ∧ 85 < (100 : Nat) := by decide

end Quiz1
