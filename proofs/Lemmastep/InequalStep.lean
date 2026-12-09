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

/-- 卡点：反对称推相等。
    现场只收口本条：先对自制 LE 的构造归纳，把 LE x y 建成差值存在 ∃ k, y = x + k；
    再由双向差值代入，用自然数加法结合与消去得到差为零，从而 a = b。 -/
theorem le_antisymm_gap {a b : Nat} (h₁ : LE a b) (h₂ : LE b a) : a = b := by
  have diff : ∀ {x y : Nat}, LE x y → ∃ k : Nat, y = x + k := by
    intro x y h
    induction h with
    | refl n => exact ⟨0, rfl⟩
    | succ_r n m hprev ih =>
      rcases ih with ⟨k, rfl⟩
      exact ⟨k + 1, rfl⟩
  rcases diff h₁ with ⟨d, hd⟩
  rcases diff h₂ with ⟨e, he⟩
  have hcalc : a + 0 = a + (d + e) := by
    calc
      a + 0 = a := Nat.add_zero a
      _ = b + e := he
      _ = (a + d) + e := by rw [hd]
      _ = a + (d + e) := Nat.add_assoc a d e
  have hde : d + e = 0 := (Nat.add_left_cancel hcalc).symm
  have hd0 : d = 0 := (Nat.add_eq_zero_iff.mp hde).1
  rw [hd0, Nat.add_zero] at hd
  exact hd.symm

end Lemmastep.InequalStep
