namespace Lemmastep.NatStep

/-- 自制自然数，避免一行 exact 标准库收口 -/
inductive N where
  | z : N
  | s : N → N

open N

def add : N → N → N
  | z, m => m
  | s n, m => s (add n m)

theorem add_zero (n : N) : add n z = n := by
  induction n with
  | z => rfl
  | s n ih => simp [add, ih]

theorem zero_add (n : N) : add z n = n := rfl

theorem succ_add (n m : N) : add (s n) m = s (add n m) := rfl

theorem add_succ (n m : N) : add n (s m) = s (add n m) := by
  induction n with
  | z => rfl
  | s n ih => simp [add, ih]

theorem add_comm (n m : N) : add n m = add m n := by
  induction n with
  | z => simp [zero_add, add_zero]
  | s n ih => simp [succ_add, add_succ, ih]

/-- 卡点：结合律（不可直接引用 Nat.add_assoc） -/
theorem add_assoc_gap (a b c : N) : add (add a b) c = add a (add b c) := by
  sorry

end Lemmastep.NatStep
