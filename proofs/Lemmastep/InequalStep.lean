namespace Lemmastep.InequalStep

/-- 自制 ≤，避免一行 exact Nat.le_* -/
inductive LE : Nat → Nat → Prop where
  | refl (n : Nat) : LE n n
  | succ_r (n m : Nat) : LE n m → LE n (m + 1)

open LE

theorem le_refl (n : Nat) : LE n n := LE.refl n

theorem le_succ (n : Nat) : LE n (n + 1) := LE.succ_r n n (LE.refl n)

theorem zero_le (n : Nat) : LE 0 n := by
  induction n with
  | zero => exact LE.refl 0
  | succ n ih => exact LE.succ_r 0 n ih

/-- 卡点：传递 -/
theorem le_trans_gap {a b c : Nat} (h₁ : LE a b) (h₂ : LE b c) : LE a c := by
  sorry

/-- 卡点：反对称推相等 -/
theorem le_antisymm_gap {a b : Nat} (h₁ : LE a b) (h₂ : LE b a) : a = b := by
  sorry

end Lemmastep.InequalStep
