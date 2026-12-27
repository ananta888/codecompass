import Std

-- Rechenproben und vereinfachte Modelle. Bruchteile sind in gleichen Einheiten gezählt.
namespace Quiz2

theorem card451 : ¬(3 ∣ 7) ∧ ¬(3 ∣ 5) := by decide
theorem card453 : 3 ∣ 3 ∧ ¬(3^2 ∣ 3) := by decide
theorem card454 : 8 ≤ 10 ∧ ¬(10 ≤ 8) := by decide
theorem card455 : 10 - 4 ≤ (12 - 3 : Nat) := by decide
theorem card456 : 4 ≤ (7 : Nat) := by decide
theorem card457 : 3 * 4 = 12 := by decide
theorem card458 : ¬(3 ≤ 2) := by decide
theorem card460 : 7 - 3 = 4 := by decide
theorem card461 : (8 * 3) % 4 = 0 := by decide
theorem card462 : (2^3 * 5) % 4 = 0 := by decide
theorem card463 : (3 : Int) * 5 - 2 * 4 = 7 := by decide
theorem card464 : 9 = 3 * 3 ∧ 1 < 3 ∧ 3 < 9 := by decide
theorem card465 : ¬([1, 0, 2].all (fun n : Nat => n ≤ 1) = true) := by decide
theorem card467 : (3^2)^2 = 81 := by decide
theorem card468 : 37 % 10 = 7 ∧ 537 % 100 = 37 ∧ 41 % 10 ≠ 7 := by decide
theorem card469 : 1 * 2 * 3 = 6 := by decide
theorem card470 : ([1,2,3,4,5,6].filter (fun n => Nat.gcd n 6 == 1)) = [1,5] := by decide
theorem card471 : ((fun n : Nat => n + 1) ∘ (fun n => n * 2)) 3 = 7 := by decide
theorem card472 : 2 * 3 * 4 = 24 := by decide
theorem card473 : 2^3 = 8 := by decide
theorem card475 : ∀ n : Nat, n * 0 = 0 := by intro n; simp
theorem card476 : 2 * 4 = 8 := by decide
theorem card477 : ¬(0 < (0 : Nat)) := by decide
theorem card478 : (2^3)^2 = 64 := by decide
theorem card480 : [true,false].all id = false := by decide
theorem card482 : ¬(12 ≤ 10) := by decide
theorem card484 : 3 * 2 + 1 * 5 = 11 := by decide
theorem card486 : ∀ n : Nat, 0 * n = 0 := by intro n; simp
theorem card487 : 9 - 4 = 5 := by decide
theorem card488 : 3 * 5 = 15 := by decide
theorem card490 : 3 * 2 / 3 = 2 ∧ 3 * 2 % 3 = 0 := by decide
theorem card491 : (4 % 2 = 0) ∧ (4 ≠ 0) := by decide
theorem card496 : [1,2,3].sum = [3,1,2].sum ∧ 1 * 2 * 3 = 3 * 1 * 2 := by decide
theorem card498 : 2 * 2 = 4 := by decide
theorem card502 : - (1 : Int) = -1 := by decide
theorem card503 : (-1 : Int) + 1 = 0 := by decide
theorem card504 : 2 * 4 + 3 * 1 = 11 := by decide
theorem card507 : (-1 : Int) ^ 1 = -1 := by decide
theorem card508 : (-1 : Int) ^ 2 = 1 := by decide
theorem card509 : (6 / 2)^2 = 9 := by decide
theorem card510 : [2,0,7][0]? = some 2 ∧ [2,0,7][2]? = some 7 := by decide
theorem card511 : (5 : Nat) ≠ 0 := by decide
theorem card517 : 2 * 7 = 14 := by decide
theorem card518 : 2 * 3 * 4 = 24 := by decide
theorem card522 : 1 * 0 * 3 = 0 := by decide
theorem card524 : ∀ n : Nat, (n % 2) % 2 = n % 2 := by intro n; simp
theorem card525 : (4 : Nat) ≤ 4 := by decide
theorem card526 : 6^2 = 36 ∧ 36 < 7^2 := by decide
theorem card527 : 2^3 = 8 := by decide
theorem card528 : ¬ (1 * 2 > 2) := by decide
theorem card532 : 2^(3-1) = 4 := by decide
theorem card537 : max 3 3 = 3 := by decide
theorem card538 : 2 + 1 = 3 := by decide
theorem card539 : 2 * 3 = 6 := by decide
theorem card540 : 5^2 = 25 := by decide
theorem card541 : 3 * 3 = 9 := by decide
theorem card542 : (7 + 1) / 4 = 2 := by decide
theorem card543 : (-1 : Int) * 7 = -7 := by decide
theorem card545 : 2^2 % 7 = 4 := by decide
theorem card546 : 2 * 4 = 8 := by decide
theorem card547 : (-1 : Int) * 11 = -11 := by decide
theorem card549 : (0 : Int)^2 + 7 = 7 := by decide
theorem card551 : [1,1].eraseDups.length = 1 := by decide
theorem card553 : 5 % 5 = 0 := by decide
theorem card554 : 3 ∣ 18 := by decide
theorem card555 : 3 ∣ 6 := by decide
theorem card558 : 7 - 1 = 6 := by decide
theorem card559 : 2 * 4 - 1 = 7 := by decide
theorem card561 : 2^2 ∣ (3+1)*2 := by decide
theorem card562 : (3+1)*2 = 8 := by decide
theorem card563 : (0 : Int) ≠ -1 := by decide
theorem card564 : (1 : Nat) ≤ 1 := by decide
theorem card567 : 2^3 = 8 := by decide
theorem card568 : 2 + 5 = 7 := by decide
theorem card569 : 2^2 ∣ 12 ∧ ¬ (2^3 ∣ 12) ∧ 3^2 ∣ 18 ∧ ¬ (3^3 ∣ 18) := by decide
theorem card570 : (0 : Nat) < 1 ∧ (0 : Nat) ≠ 1 := by decide
theorem card572 : ∀ a b : Nat, a ≤ b → 100 * a ≤ 100 * b := by intro a b h; exact Nat.mul_le_mul_left 100 h
theorem card573 : 2 % 5 ≠ 0 ∧ 5 % 5 = 0 := by decide

end Quiz2
