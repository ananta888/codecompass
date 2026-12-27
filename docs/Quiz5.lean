import Std

/-! Geprüft werden ausschließlich die Beispielrechnungen und einige
vereinfachte Modelle. Bruchteile werden wo nötig in gleich großen
Einheiten gezählt. Die abstrakten Originalsätze sind eigenständig. -/
namespace Quiz5

-- Umkehrbarkeit einer 2×2-Tabelle über Resten modulo 2 per Determinante.
private def binary := [0, 1]
private def allTables := binary.flatMap fun a => binary.flatMap fun b =>
  binary.flatMap fun c => binary.map fun d => (a, b, c, d)
private def invertible (t : Nat × Nat × Nat × Nat) :=
  (t.1 * t.2.2.2 + t.2.1 * t.2.2.1) % 2 == 1
theorem card826 : (allTables.filter invertible).length = 6 ∧ 3 * 2 = 6 := by decide
theorem card827 : let line := fun x : Int => x - 1; line 0 = -1 ∧ line 1 - line 0 = 1 := by decide
theorem card828 : 8 - 1 = 7 ∧ 9 - 1 = 8 := by decide
theorem card830 : 7 - 3 = 4 := by decide
-- Eine Tabelle ohne Zeilen hat genau eine mögliche Belegung.
theorem card831 (f g : Fin 0 → Nat) : f = g := by
  funext i
  exact Fin.elim0 i
theorem card832 : -(-2 : Int) = 2 ∧ -(3 : Int) = -3 := by decide
theorem card833 : 2 * 3 = 6 := by decide
theorem card835 : (-1 : Int)^4 = 1 ∧ (-1 : Int)^2 = 1 ∧ 2 < (4 : Nat) := by decide
theorem card836 : 6 / 2 = 3 ∧ 12 / 3 = 4 ∧ 12 % 3 = 0 := by decide
theorem card837 : (0 : Int)^3 = 0 ∧ (0 : Int)^2 ≠ 1 := by decide
theorem card838 : 3 ∣ (6 : Nat) ∧ ¬ (3 ∣ (8 : Nat)) ∧ 3 ∣ (9 : Nat) := by decide
theorem card839 : ([0, 1, 0, 1].filter (fun n => n == 0)).length = 2 := by decide
theorem card840 : (List.range 3) = [0, 1, 2] ∧ 5^(2^0) = 5 := by decide
theorem card842 : 2 ≠ (3 : Nat) ∧ (if (2 : Nat) = 3 then 7 else 0) = 0 := by decide
theorem card843 : 2^3 - 1 = 7 ∧ 3^2 - 1 = 8 := by decide
theorem card844 : (-1 : Int)^5 = -1 := by decide
theorem card845 : [3, 1, 2].sum = [1, 2, 3].sum := by decide
private def sumsTo (n : Nat) :=
  (List.range (n+1)).flatMap fun a =>
    ((List.range (n+1)).filter (fun b => a + b == n)).map fun b => (a,b)
theorem card846 : sumsTo 2 = [(0,2), (1,1), (2,0)] ∧ (sumsTo 3).length = 4 := by decide
theorem card847 : 4 + 2 = 6 := by decide
theorem card848 : ¬ (0 ≤ (-1 : Int)) := by decide
private def keepEven (l : List Nat) := l.filter (fun n => n % 2 == 0)
theorem card849 : keepEven (keepEven [1,2,3,4]) = [2,4] ∧ keepEven [1,2,3,4] = [2,4] := by decide
-- Die Farbcodes 1 und 2 sind disjunkt.
theorem card850 : ([1, 2, 3].filter (fun n => n == 1 || n == 2)) = [1, 2] := by decide
theorem card851 : [2, 3].map (fun n => 2 * n) = [4, 6] := by decide
theorem card852 : 3 ∉ List.range 3 ∧ 2 ∈ List.range 3 := by decide
theorem card854 : -(-4 : Int) = 4 ∧ -(7 : Int) = -7 := by decide
theorem card855 : ([0, 1, 2].map (fun n => if n = 0 then 1 else 0)) = [1, 0, 0] := by decide
theorem card856 : 3 < (4 : Nat) ∧ 4 ∉ List.range 4 := by decide
theorem card857 : 6 / 3 = 2 ∧ 6 / 2 = 3 := by decide
-- Grade der Leitmonome x und x beziehungsweise x und x².
theorem card858 : 1 + 1 = 2 ∧ 1 + 2 = 3 ∧ 3^1 * 3^2 = 3^3 := by decide
theorem card860 : 4 < (2 + 3 : Nat) ∧ 2 + 3 = 5 := by decide
theorem card866 : 2 * 3 + 1 * 4 = 10 := by decide
theorem card868 : (-1 : Int)^3 = -1 ∧ (-1 : Int)^4 = 1 := by decide
theorem card869 (x : Int) : x - 3 = 0 ↔ x = 3 := by
  omega
theorem card870 : ((List.replicate 8 true).filter id).length = 8 := by decide
theorem card872 : ¬ ∃ n : Nat, 2*n = 1 := by
  omega
theorem card875 : (2 : Int) * 3 - 0 * 0 = 6 := by decide
theorem card876 : (List.range 3).map (fun i => 2 * 3^i) = [2, 6, 18] ∧ 2 * 3^2 = 18 := by decide
theorem card877 : ([2, 3, 4, 5].map (fun n => n^2)).length = 4 := by decide
private def east (p : Int × Int) := (p.1 + 1, p.2)
private def north (p : Int × Int) := (p.1, p.2 + 1)
theorem card879 : east (east (north (0,0))) = (2,1) ∧ north (east (east (0,0))) = (2,1) := by decide
theorem card880 : (([false, false, false].set 1 true).filter id).length = 1 := by decide
theorem card881 : [2,3,5].length = 3 ∧ [2,3,5,7].length ≠ 3 := by decide
theorem card882 : ([1, 2] ++ [2, 3]).eraseDups.length = 3 := by decide
theorem card883 : 3 * 2 = 6 ∧ 1 * 2 = 2 := by decide
-- Beispiel einer Geraden durch die beiden angegebenen Stützpunkte.
theorem card885 : let f := fun x : Int => x + 5; f 2 = 7 ∧ f 4 = 9 := by decide
theorem card886 : [3, 0].all (fun n => decide (0 < n)) = false := by decide
theorem card888 : 2 * 3 = 3 * 2 ∧ (2 : Nat) ≠ 3 := by decide
theorem card889 : [1, 2, 3] ≠ [1, 2, 4] := by decide
theorem card891 : (7 : Int) - 7 = 0 := by decide
-- Ein einziger Grundschritt erlaubt eine beliebig große Wiederholungszahl.
theorem card892 (n : Nat) : n < (n + 1) * 1 := by
  omega
theorem card893 : ([0, 0, 0].eraseDups).length = 1 := by decide
theorem card896 (x : Int) : x - 8 = 0 ↔ x = 8 := by
  omega
theorem card897 : 2^3 = 8 ∧ 2^4 = 16 := by decide
theorem card898 (x : Int) : 5*x - 5*x = 0 := by
  omega
theorem card899 : ([1, 4, -1] : List Int).map (fun i => i + 2) = [3, 6, 1] := by decide
theorem card901 : ((2 : Int) - 2)^2 = 0 ∧ ((2 : Int) - 2) * 5 = 0 := by decide
theorem card902 : (0 : Int) * (-3) = 0 ∧ (0 : Int) * 7 = 0 := by decide
theorem card903 : (true && false) = false := by decide
theorem card905 : ([[1,2], [3,4], [5,6]].map List.sum).length = 3 := by decide
theorem card906 : 2 * 10 * 10 = 200 ∧ 2 * 10 * 10 = 2 * 100 := by decide
theorem card908 : 3 * 100 = 300 ∧ 2 * 100 = 200 := by decide
theorem card909 : (-3 : Int) + 3 = 0 := by decide
theorem card911 : ¬ ((-4 : Int) ≤ -5 ∧ (-5 : Int) ≤ 4) := by decide
theorem card912 : ([2, 2, 2, -4] : List Int).map (fun x => -x) = [-2, -2, -2, 4] := by decide
theorem card913 : [0, 2, 4].sum = 6 ∧ 3 + 5 = 8 := by decide
theorem card915 : (9 : Int) - 4 = 5 ∧ (4 : Int) - 9 = -5 := by decide
theorem card916 : (-1 : Int) + 3 = 2 ∧ 2 + 3 = 5 := by decide
theorem card917 : 2 + 5 = 7 ∧ 5 + 2 = 7 := by decide
theorem card918 : north (north (north (east (east (0, 0))))) = (2,3) := by decide
theorem card919 : ((7 : Int) + 3 - 3) % 12 = 7 := by decide
theorem card921 : 3 * 4 = 12 ∧ 5 * 4 = 20 := by decide
private def turn (p : Int × Int) := (-p.2, p.1)
private def twice (p : Int × Int) := (2*p.1, 2*p.2)
theorem card922 : turn (twice (3, 0)) = (0,6) ∧ twice (turn (3, 0)) = (0,6) := by decide
theorem card923 : [6, 2].map (fun n => n + 0) = [6, 2] := by decide
theorem card925 : (-3 : Int) + 3 = 0 := by decide
theorem card927 : (List.replicate 3 1).sum = 3 := by decide
theorem card928 : 7 * 2 = 14 := by decide
theorem card929 : ((0 : Int), (3 : Int)) ≠ (0,0) := by decide
theorem card931 : [4,4,4].sum = 12 := by decide
theorem card935 : 2 % 5 = 7 % 5 ∧ 2 ≠ (7 : Nat) := by decide
theorem card936 : 2*100 = 200 ∧ 2*100 ≤ (200 : Nat) ∧ 200 ≤ (2*100 : Nat) := by decide
theorem card938 : ([1, 2, 3].filter (fun n => decide (n ∉ [2, 1, 3]))) = [] := by decide
theorem card939 : 2 % 5 = 2 ∧ 7 % 5 = 2 := by decide
theorem card940 (c : Int) : 3*c - 2*c = 5 ↔ c = 5 := by
  omega
theorem card941 : 2^3 = 8 ∧ 3^2 = 9 := by decide
theorem card945 : (6 : Int) * (-1) = -6 ∧ (-6 : Int) * (-1) = 6 := by decide
theorem card946 : (10 : Nat) ≠ 0 ∧ 10 % 5 = 0 := by decide
theorem card948 : 3 * 4 = 12 ∧ 12 / 2 = 6 ∧ 2 * 6 = 12 := by decide
theorem card949 : 5^2 = 25 ∧ 2^4 = 16 := by decide

end Quiz5
