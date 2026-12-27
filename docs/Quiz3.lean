import Std

-- Rechenproben und vereinfachte Modelle. Bruchteile sind in gleichen Einheiten gezählt.
namespace Quiz3

theorem card576 : 60 % 60 = 0 := by decide
theorem card577 : ∀ a b c : Nat, (a + b) + c = a + (b + c) := by exact Nat.add_assoc
theorem card579 : ∀ n : Nat, n * 0 = 0 := by intro n; simp
theorem card580 : 3^(1*2) = 9 ∧ 4^(1*2) = 16 := by decide
theorem card585 : (true && false) = false := by decide
theorem card587 : 4^2 = 16 := by decide
theorem card591 : 2 * 3 / 2 = 3 := by decide
theorem card592 : ∀ n : Nat, (∀ m : Nat, n*m=0) → n=0 := by intro n h; simpa using h 1
theorem card595 : ∀ t : Nat, t * 0 = 0 := by intro t; simp
theorem card597 : ∀ n : Int, n + (-n) = 0 := by intro n; omega
theorem card598 : ([0,4,0,2].filter (fun n : Nat => n != 0)).length = 2 := by decide
theorem card599 : ∀ a b : Nat, 3 * (a + b) = 3*a + 3*b := by intro a b; omega
theorem card600 : 4 % 2 = 0 ∧ 2 % 4 ≠ 0 := by decide
theorem card602 : (2 : Nat) ≠ 1 := by decide
theorem card604 : 3 * 5 = 15 := by decide
theorem card605 : 3^2 = 9 := by decide
theorem card608 : (true && false) = false := by decide
theorem card612 : 4 * 3 = 12 := by decide
theorem card619 : 2 % 12 = 14 % 12 ∧ 2 % 12 ≠ 15 % 12 := by decide
theorem card623 : -(-7 : Int) = 7 := by decide
theorem card624 : (2 : Nat)^3 = 2*2*2 := by decide
theorem card626 : ∀ n : Nat, 0 < n → 0 < 3*n := by intro n h; omega
theorem card627 : ∀ n : Int, n-n = 0 := by intro n; omega
theorem card629 : (-1 : Int) * (-1) = 1 := by decide
theorem card630 : ∀ n : Int, 1 * n = n := by intro n; simp
theorem card632 : 2 % 2 = 0 ∧ 1 % 2 ≠ 0 := by decide
theorem card635 : ∀ n : Nat, n * 1 = n := by intro n; simp
theorem card642 : [true,false,true].all id = false := by decide
theorem card645 : 2 * 6 % 3 = 0 ∧ (6 : Nat) ≠ 0 := by decide
theorem card648 : ∀ a b : Nat, 2*a = 2*b → a=b := by intro a b; omega
theorem card655 : ¬((0 : Int) < -1) := by decide
theorem card656 : 0 * 3 = 0 * 7 ∧ (3 : Nat) ≠ 7 := by decide
theorem card658 : 4 * 3 = 12 ∧ 10 < 12 := by decide
theorem card661 : 2^4 = 16 := by decide
theorem card662 : 6 ∣ 12 ∧ (6 : Nat) ≠ 12 := by decide
theorem card665 : ¬(2 ≤ 1) := by decide
theorem card666 : ¬(4 ≤ 3) := by decide
theorem card668 : (3 : Nat) - 5 = 0 := by decide
theorem card675 : (1 : Int).natAbs = (-1 : Int).natAbs := by decide
theorem card677 : 10 * 2 = 20 := by decide
theorem card678 : 2 * 3 * 5 = 30 := by decide
theorem card679 : 3^2 = 9 := by decide
theorem card680 : 6^2 = 36 := by decide
theorem card683 : 4 % 2 = 0 := by decide
theorem card684 : 2^2 = 4 := by decide
theorem card685 : (3 : Int) + (-1) = 2 := by decide
theorem card687 : (1 : Nat) ≤ 1 := by decide
theorem card688 : ¬(5 ∣ 12) := by decide
theorem card689 : 6 * 3 = 18 := by decide
theorem card690 : ¬(4 ≤ 3) := by decide
theorem card692 : 3 + 8 = 11 := by decide
theorem card693 : ¬(0 ≤ (-2 : Int)) := by decide
theorem card694 : 5 - 3 = 2 := by decide
theorem card695 : 3 + 2 * 2 + 2 * 5 = 17 := by decide
theorem card696 : 4 * 6 = 24 := by decide
theorem card697 : 3 + 7 = 10 := by decide
theorem card698 : 2 * 4 = 8 := by decide
theorem card699 : 9 - 1 - 3 = 5 := by decide
theorem card700 : 100 - 4 * 5 = 80 := by decide

end Quiz3
