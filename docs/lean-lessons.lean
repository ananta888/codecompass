import Std
import Std.Internal.Rat
open Std.Internal

/- Elementary illustrations for lessons 7–12 only.
   These statements do not prove any theorem about L-functions. -/
namespace LessonsB

-- Lesson 7. Horizontal position, in tenths of the width.
theorem reflected : 10 - 3 = 7 ∧ 7 > 5 ∧ 10 - 5 = 5 := by decide

theorem middle (x : Nat) (inside : x < 10)
    (right : x ≤ 5) (left : 10 - x ≤ 5) : x = 5 := by omega

-- Lesson 8. A general rule also works on a subset.
theorem team {P : Nat → Prop} (whole : ∀ i, i < 30 → P i)
    (j : Nat) (inClass : j < 30) (_inTeam : j < 4) : P j :=
  whole j inClass

-- Lesson 9. A nonzero extra factor cannot cause the product to vanish.
theorem factor (a : Nat) (h : 3 * a = 0) : a = 0 := by omega
theorem zeroFactor : 0 * 8 = 0 ∧ (8 : Nat) ≠ 0 := by decide

-- Lesson 10. Only the positive part of the difference contributes.
def weight (n : Rat) : Rat :=
  let t := (12 : Rat) / n - 12 / 4
  (if t < 0 then 0 else t) / 12
theorem cut : weight 2 = 1/4 ∧ weight 4 = 0 ∧ weight 6 = 0 ∧ weight 3 = 1/12 := by decide

-- Lesson 11. Residues of squares modulo 5.
theorem residues : 7 % 3 = 1 ∧ 7 % 5 = 2 ∧
    ([0,1,2,3,4] : List Nat).map (fun n => n^2 % 5) = [0,1,4,4,1] := by decide
theorem difference : (1:Rat) / 7 - 1 / 14 = 1 / 14 := by decide

-- Lesson 12. Count and exponent play different roles.
theorem cap : 4 * (2 * 4^2) = 128 ∧ 128 / 4^2 = (8:Nat) := by decide
theorem shorter : 3 * (2 * 3^2) / 3^2 = (6:Nat) := by decide
end LessonsB

-- Six elementary classroom examples. No statement about zeta or L-functions.
namespace LessonA

def EvenEight : Prop := 8 = 2 * 4
theorem eightEq : 8 = 2 * 4 := rfl
theorem eightEven : EvenEight := eightEq

-- Positions measured in tenths.
theorem opposite : 10 - 2 = 8 ∧ 2 < 5 ∧ 5 < 8 ∧ 10 - 5 = 5 := by decide

-- Positions measured in thousandths.
theorem gap : 755 - 500 = 51 * 5 ∧ 0 < 5 ∧ 5 < 10 ∧
    500 + 8 * 5 = 540 ∧ 500 < 540 ∧ 540 < 755 := by decide

theorem twoParts (a b : Int) (ha : a ≤ 12) (hb : b ≤ 2) : a + b ≤ 14 := by omega
theorem signedExample : (12 : Int) + (-5) = 7 := by decide

theorem cancelHeight (h r : Int) (bound : h - 3 ≤ h - r + 5) : r ≤ 8 := by omega

theorem emptyBoxes (a b c : Nat) (count : a + b + c = 0) : a = 0 ∧ b = 0 ∧ c = 0 := by omega
theorem cancellation : (2 : Int) - 2 = 0 := by decide

end LessonA
