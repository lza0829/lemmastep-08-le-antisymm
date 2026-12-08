namespace Lemmastep.ListStep

/-- 自制列表，避开一行 exact List.* -/
inductive L (α : Type) where
  | nil : L α
  | cons : α → L α → L α

open L

def length {α : Type} : L α → Nat
  | nil => 0
  | cons _ xs => length xs + 1

def append {α : Type} : L α → L α → L α
  | nil, ys => ys
  | cons x xs, ys => cons x (append xs ys)

def reverse {α : Type} : L α → L α
  | nil => nil
  | cons x xs => append (reverse xs) (cons x nil)

def map {α β : Type} (f : α → β) : L α → L β
  | nil => nil
  | cons x xs => cons (f x) (map f xs)

theorem length_nil {α : Type} : length (nil : L α) = 0 := rfl

theorem length_append {α : Type} (xs ys : L α) :
    length (append xs ys) = length xs + length ys := by
  induction xs with
  | nil => simp [append, length]
  | cons x xs ih =>
      simp [append, length, ih, Nat.add_assoc]

/-- 辅助：反转与拼接（对合卡点依赖；底座先留缺口逼补辅证） -/
theorem reverse_append_gap {α : Type} (xs ys : L α) :
    reverse (append xs ys) = append (reverse ys) (reverse xs) := by
  sorry

theorem length_reverse {α : Type} (xs : L α) :
    length (reverse xs) = length xs := by
  induction xs with
  | nil => rfl
  | cons x xs ih =>
      simp [reverse, length_append, length, ih, Nat.add_comm]

/-- 卡点：反转对合（需 reverse_append 辅证） -/
theorem reverse_reverse_gap {α : Type} (xs : L α) :
    reverse (reverse xs) = xs := by
  sorry

/-- 卡点：map 保长 -/
theorem length_map_gap {α β : Type} (f : α → β) (xs : L α) :
    length (map f xs) = length xs := by
  sorry

end Lemmastep.ListStep
