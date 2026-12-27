import Std

/- Zahlenbeispiele und kleine Modelle der Lernkarten. Keine Beweise der ursprünglichen Fachsätze. -/
namespace Quiz6
open Std.Internal

-- Kreisverschiebung einer Sitzordnung und getrennte Gruppen.
theorem card951 : [4,7,9].sum = [9,4,7].sum := by decide
theorem card952 : 4 + 7 = 11 := by decide
theorem card953 : ((List.range 8) ++ (List.range 3)).length = 11 := by decide
theorem card954 : ¬ (9 > 7 ∧ 7 > 7) := by decide
theorem card955 : 10 - 5 < (10 - 2 : Nat) := by decide
theorem card956 : 9 - 4 = 5 := by decide

-- Modell einer eindeutigen Übertragung und eines beidseitigen Vergleichs.
theorem card958 (a b : Nat) (h : 3*a+1 = 3*b+1) : a = b := by omega
theorem card959 : (4*2)*7 = 4*(2*7) := by decide
theorem card960 : 3*(5*4) = 5*(3*4) := by decide
theorem card962 : 2 * 100 = 200 ∧ 2 ≠ 200 := by decide
theorem card963 (n : Nat) (h : n ≠ 1) : (if n = 1 then 5 else 0) = 0 := by simp [h]
theorem card965 : 3 + 5 = 8 ∧ 3 + 5 ≤ 9 := by decide
theorem card966 : 2^3 * 5 = 40 := by decide
theorem card969 : Nat.succ 3 = 4 := by decide
theorem card970 : (["A","B"] ++ ["B","C"]).eraseDups = ["A","B","C"] := by decide
theorem card971 : 2 ∣ 14 ∧ 14 = 7 * 2 := by decide

-- Ein Schritt nach rechts verändert die Spalte, nicht die Zeile.
theorem card972 : (3,4+1).1 = 3 ∧ (3,4+1).2 ≠ 4 := by decide
theorem card973 (i j m : Nat) (h : i + j = m) : ¬ i+j < m := by omega
theorem card974 : (if 7 % 2 = 1 then (-1 : Int) else 1) = -1 := by decide
theorem card975 : 4 + 3 * 2 = 10 := by decide
theorem card976 : 2 * 3 + 5 = 11 := by decide
theorem card977 : ([[1,0],[0,1]] ++ [[0,0],[0,0]]).drop 2 = [[0,0],[0,0]] := by decide
theorem card979 : (1/4 : Rat) * 4 = 1 := by decide
theorem card980 : ([1,2].flatMap (fun x => [1,2,3].map (fun y => (x,y)))).length = 6 := by decide
theorem card983 : 3^2 = 9 := by decide
theorem card985 (x : Int) (h : 6*x = 0) : x = 0 := by omega

-- Ein Teppich von drei mal fünf Einheiten wandert um vier nach rechts.
theorem card986 : ((3+4)-4)*5 = 15 := by decide
theorem card988 : ∃ bound : Nat, ∀ x ∈ [2,6,8], x ≤ bound := by
  exact ⟨8, by simp⟩
theorem card990 : (List.range 6).length = 6 := by decide
theorem card993 : 3 * 4 = 12 := by decide
theorem card995 : 2^12 = 4096 := by decide
theorem card996 : ((20 : Rat) / 2) / 2 = 5 := by decide
theorem card997 : 2^4 = 16 ∧ (160 : Rat) / 16 = 10 := by decide
theorem card998 : (1,100).1 ≤ 2 ∧ ¬ (1,100).2 ≤ 2 := by decide
theorem card999 (b : Nat) (h : 1000 ≤ b) : 2 ≤ b := by omega

-- Gewichtete Summen und Maßeinheiten.
theorem card1001 : 3 * 2 + 4 = 10 := by decide
theorem card1002 : 2*100*10 = 2000 ∧ 2*1000 = 2000 := by decide
theorem card1004 (n : Int) : (n + 7) - 7 = n := by omega
theorem card1007 : (if 7 % 3 = 0 then 8 else 0) = 0 := by decide
theorem card1008 : ([9,3,7].filter (fun x => x > 9)).length = 0 := by decide
theorem card1009 : 17 - 6 = 11 := by decide
theorem card1010 : (3 : Rat) * (1/2) = 3/2 ∧ (3 : Rat) * (1/2) ≠ 0 := by decide
theorem card1011 : (1/5 : Rat) ≠ 0 ∧ (1 : Rat) / (1/5) = 5 := by decide
theorem card1012 : (2 : Rat) * (1/2) = 1 := by decide
theorem card1013 : (fun x : Int => 3*x+2) 0 = 2 := by decide
theorem card1014 : 3 * 7 = 21 := by decide
theorem card1016 : (["A","B"].filter (fun x => ["B","C"].contains x)) = ["B"] := by decide
theorem card1018 : 5 ∈ List.range (5+1) := by decide
theorem card1020 : 2*3 = 6 := by decide
theorem card1023 : 1 ∉ [0] := by decide
theorem card1025 : 29*2 = 58 := by decide
theorem card1026 : 13 % 12 = 1 := by decide
theorem card1027 : 4^2 = 16 ∧ 4 > 0 := by decide
theorem card1028 : 2^2 + 3^2 = 13 := by decide

-- Konjugiertes Paar (4+i) und (4−i), getrennt nach beiden Koordinaten.
theorem card1029 : (4*4 - 1*(-1), 4*(-1)+1*4) = ((17 : Int),(0 : Int)) := by decide
theorem card1031 : ((List.range 14).map (fun x => x % 7)).eraseDups.length = 7 := by decide
theorem card1032 : (List.range 11).length > 10 := by decide
theorem card1033 : (12+12-1) % 12 + 1 = 12 := by decide
theorem card1034 : (12 : Rat) / 3 = 4 := by decide
theorem card1036 : ¬ 6 ∣ 5^2 := by decide
theorem card1037 : 8 * 3 = 24 := by decide
theorem card1038 : (42 :: [9,7]).head? = some 42 := by decide
theorem card1039 : 12 % 4 = 0 ∧ 12 % 3 = 0 := by decide
theorem card1040 : 4^3 = 64 := by decide
theorem card1042 : 2 * 2 + 2 = 6 ∧ 6/2 = 3 := by decide
theorem card1043 : 15 % 12 = 3 % 12 := by decide
theorem card1044 : ((1/2 : Rat) / 2) / 2 = 1/8 := by decide
theorem card1045 : 2^3 ∣ 8 ∧ ¬ 2^4 ∣ 8 := by decide

-- Auswahlfilter und Richtungen in der Ebene.
private def red (v : Nat × Nat) := (v.1, 0)
theorem card1048 : red (red (red (4,7))) = (4,0) := by decide
theorem card1050 (n : Nat) : n^0 = 1 := by simp
theorem card1051 : 4 * 4 * 4 = 4^3 ∧ 4^3 = 64 := by decide
theorem card1053 : red (0,7) = (0,0) ∧ red (7,0) = (7,0) := by decide
theorem card1054 : 3*2*4 = 24 ∧ 2*3*4 = 24 := by decide
theorem card1058 : (-1 : Int) ≠ 1 ∧ (-1 : Int)^2 = 1 := by decide
theorem card1060 : (1 : Int)*0 + 0*1 = 0 := by decide
theorem card1062 : ((List.range 3).map (fun i => 2 * 3^i)) = [2,6,18] := by decide
theorem card1063 : 4 * 2 = 8 := by decide
theorem card1064 : 5 - 3 = 2 := by decide
theorem card1066 : (List.range 11).length = 11 := by decide
theorem card1067 (x : Int) : x - 8 = 0 ↔ x = 8 := by omega
-- Modell einer Kennregel mit neutralem Multiplikator am reservierten Platz.
theorem card1068 : ([2,1,3].getD 1 0) * 7 = 7 ∧ [2,1,3].getD 1 0 = 1 := by decide
theorem card1069 : 6 * 4 = 24 := by decide
theorem card1072 : ((List.range 3).map Nat.succ) = [1,2,3] := by decide
theorem card1073 (x baseline : Int) (h : x ≤ baseline + 2) : x - baseline ≤ 2 := by omega
theorem card1074 : (1/4 : Rat) * 4 = 1 ∧ (1/4 : Rat) ≠ 0 := by decide

end Quiz6
