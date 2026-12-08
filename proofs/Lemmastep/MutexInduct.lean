namespace Lemmastep.MutexInduct

/-- 偶数归纳定义 -/
inductive Even : Nat → Prop where
  | zero : Even 0
  | succ_succ (n : Nat) : Even n → Even (n + 2)

/-- 奇数 -/
inductive Odd : Nat → Prop where
  | one : Odd 1
  | succ_succ (n : Nat) : Odd n → Odd (n + 2)

theorem even_zero : Even 0 := Even.zero

theorem odd_one : Odd 1 := Odd.one

/-- 缺口：偶加偶仍偶（需互斥归纳辅助） -/
theorem even_add_even_gap {a b : Nat} (ha : Even a) (hb : Even b) : Even (a + b) := by
  sorry

/-- 缺口：不能既偶又奇（互斥） -/
theorem even_odd_mutex_gap {n : Nat} (he : Even n) (ho : Odd n) : False := by
  sorry

end Lemmastep.MutexInduct
