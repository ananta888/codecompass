import Std

/- Zahlenbeispiele und kleine Modelle der Lernkarten. Keine Beweise der ursprünglichen Fachsätze. -/
namespace Quiz7
open Std.Internal

-- Größenbudgets und Zählbeispiele.
theorem card1076 : [1,1,1,1].sum > 1 := by decide
theorem card1079 : 4*3 = 12 := by decide
theorem card1080 : (20 : Rat)/(5-1) = 5 := by decide
theorem card1081 : 4^2 * 3 = 48 := by decide
theorem card1083 : 2*3*5 = 30 := by decide
theorem card1084 : ¬ (12/10 : Rat) ≤ 1 := by decide
theorem card1085 : 4*6 = 24 := by decide
theorem card1086 (n : Int) : 0*n ≠ 7 := by simp
theorem card1089 : (List.range 8).length = 8 := by decide
theorem card1091 : (List.range 12).length = 12 := by decide
theorem card1093 : (20 : Int) - 2*3 = 14 := by decide
theorem card1094 : 4*3 = 12 := by decide
theorem card1095 : 10 - 3 = 7 := by decide
theorem card1096 : ¬ 8 ≤ 6 := by decide
theorem card1097 : 9%2 = 1 ∧ 3 ∣ 9 ∧ 9/3 = 3 := by decide
theorem card1100 : ¬ 6 ≤ 5 := by decide
theorem card1101 (x : Int) : (x+5) - x = 5 := by omega
theorem card1104 : 2*4-3 = 5 := by decide
theorem card1105 : 2*3+4-5 = 5 := by decide
theorem card1106 : (3 : Int) - 5 = -2 := by decide

-- Prüfe alle möglichen Teiler zwischen zwei und n−1 im kleinen Testintervall.
private def primeTest (n : Nat) : Bool :=
  n > 1 && (List.range n).all (fun k => k < 2 || n % k != 0)

theorem card1108 : (List.range 7).filter primeTest = [2,3,5] := by decide
theorem card1109 : (List.range 5).head? = some 0 := by decide
theorem card1110 : 5^2 = 25 ∧ (-5 : Int)^2 = 25 := by decide
theorem card1111 (rate : Int) : rate*0 = 0 := by simp
theorem card1113 : 6+7 = 13 ∧ ¬ 6+7 ≤ 12 := by decide
theorem card1114 : 3*2*1*1 = 6 := by decide
theorem card1115 : 3^2 = 9 := by decide
theorem card1117 : 4 * 6 = 24 := by decide
theorem card1118 : 2^3 = 8 := by decide
theorem card1119 : ([List.range 4, List.range 4].getD 1 []).length = 4 := by decide
theorem card1120 : 6^2 = 36 := by decide
theorem card1122 : 8 ∣ 40 ∧ 40 / 8 = 5 := by decide
theorem card1124 : 6 ∣ 18 := by decide
theorem card1125 : ¬ 5 ∣ 24 := by decide
theorem card1127 : 2^0 = 3^0 ∧ (2 : Nat) ≠ 3 := by decide
theorem card1129 : ((9 : Int) * 100) / 100 = 9 := by decide
theorem card1131 : [2,3,5].foldl (· * ·) 1 = 30 := by decide
private def mirror (p : Int × Int) := (p.1, -p.2)
theorem card1132 : mirror (2,3) = (2,-3) ∧ (mirror (2,3)).2 < 0 := by decide

-- Für t² = −5 stellt (a,b) die Zahl a + b·t dar.
private def times (x y : Int × Int) : Int × Int :=
  (x.1*y.1 - 5*x.2*y.2, x.1*y.2 + x.2*y.1)
theorem card1133 : times (0,1) (0,1) = (-5,0) ∧ times (0,1) (0,-1) = (5,0) := by decide
theorem card1135 : ¬ 0 ∣ 9 := by decide
theorem card1136 : 2*3 ∣ 18 ∧ 3*6 = 18 := by decide
theorem card1137 : 7*3 = 21 := by decide
theorem card1138 (n : Int) : n + (-n) = 0 := by omega
theorem card1139 : 0 + 7*5 = 35 := by decide
theorem card1140 : [5,5,5].foldl (· * ·) 1 = 5^3 := by decide
theorem card1141 : 3^2 = 9 ∧ 3 > 0 ∧ 4*3 = 12 := by decide

-- Kleine Zahlen dienen nur dem Verständnis der jeweiligen Rechenregel.
theorem card1142 (a b : Nat) (h : a ≤ 30) (k : b ≤ a) : b ≤ 30 := by omega
theorem card1143 (a b x y : Nat) (h : a ≤ x) (g : x < y) (k : y ≤ b) : a ≠ b := by omega
theorem card1144 : 5 < 8 → 5 ≤ 8 := by decide
theorem card1145 : 9999 < 10000 ∧ 9999+1 = 10000 := by decide
theorem card1146 : ¬ 21 ≤ 20 := by decide
theorem card1147 (k : Nat) (h : 0 < k) : k ≠ 0 := by omega
theorem card1148 : ¬ 12 ≤ 11 := by decide
theorem card1149 : 18/2 = 9 ∧ 18%2 = 0 := by decide
theorem card1150 : 15/2 = 7 ∧ 15%2 = 1 := by decide
theorem card1151 : 11+6 = 17 := by decide
theorem card1152 : 8+7+1 = 16 := by decide
theorem card1153 (n : Nat) : ¬ 2 ∣ 2*n + 1 := by omega
theorem card1154 : 10000/2 = 5000 ∧ 10000%2 = 0 := by decide
theorem card1155 : 7 ≤ 9 := by decide
theorem card1156 : (20 : Rat)/5 = 4 ∧ (20 : Rat)/2 = 10 := by decide
theorem card1157 : 2*15 = 30 := by decide
theorem card1158 : 3 ∣ 15 ∧ ¬ 3^2 ∣ 15 := by decide
theorem card1159 : ¬ 13 ∣ 12 := by decide
theorem card1161 (x d : Int) : x+d = x ↔ d = 0 := by omega
theorem card1163 : ((List.range 8).map (fun i => 7-i)).length = 8 := by decide
theorem card1165 : (2 : Rat) * (1/2) * 1 = 1 ∧ (2 : Rat) ≠ 1 := by decide
theorem card1166 : Nat.gcd 7 20 = 1 := by decide
theorem card1167 : 2^3 = 8 ∧ (2 : Rat)*2*2*(1/5) = 8/5 := by decide
theorem card1168 : 30-3*4+5 = 23 := by decide

-- Einzelbeispiele für Filter, Vergleichswerte und Kehrwerte.
theorem card1171 : ¬ [1,3,3,5].Nodup := by decide
theorem card1172 : ¬ 0 < (0 : Nat) := by decide
theorem card1173 : (if (2 : Nat) = 3 then 1 else 0) = 0 := by decide
theorem card1174 : (1 : Rat) ≤ 1 ∧ ¬ (3/2 : Rat) ≤ 1 := by decide
theorem card1176 : 3*4 + 2*5 ≠ 4+5 := by decide
theorem card1177 : (1 : Rat)/(3/7) = 7/3 := by decide
theorem card1178 : ["A","B","C"].reverse = ["C","B","A"] := by decide
theorem card1179 : 2^3 = 8 ∧ (2*3)^3 = 8*3^3 := by decide
theorem card1180 : 4*3*2 = 24 := by decide
theorem card1181 : 5*3 = 15 := by decide
theorem card1183 : 5*3 = 15 := by decide
theorem card1184 (n : Int) : 0*n = 0 := by simp
theorem card1185 : 3 ∈ [1,2,3] ∧ 3 ∉ [1,2] := by decide
theorem card1186 : 2*(3+5) = 2*3+2*5 := by decide
theorem card1188 : List.range 3 = [0,1,2] := by decide
theorem card1189 (b m : Nat) : 4*0*b^(7*m)+0 = 0 := by simp
theorem card1190 (n : Nat) : 3*n = n+n+n := by omega
theorem card1191 : (4 : Rat)*(1/100) = 4/100 := by decide
theorem card1193 : [2,4,1].sum = 7 := by decide
theorem card1194 : (1/4 : Rat) < 1/2 ∧ (1/2 : Rat) < 1 := by decide
theorem card1195 : (([1,2,3,4].filter (fun n => n%2 = 0)).filter (fun n => n%2 = 0)) = [2,4] := by decide
theorem card1196 : 2*5000+2 = 10002 := by decide
theorem card1197 : [4].length > 0 ∧ [4].length ≠ 2 := by decide
theorem card1198 : ¬ [2,3,2].Nodup := by decide
theorem card1199 : (if 10000 ≤ 10000 then "Standard" else "Sonderfall") = "Standard" := by decide
theorem card1200 : (1/2 : Rat) * 6 ≠ 6 := by decide

end Quiz7
