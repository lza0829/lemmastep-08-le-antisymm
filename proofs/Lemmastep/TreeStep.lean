namespace Lemmastep.TreeStep

inductive Bin (α : Type) where
  | leaf : α → Bin α
  | node : Bin α → Bin α → Bin α

def size {α : Type} : Bin α → Nat
  | .leaf _ => 1
  | .node l r => size l + size r

def mirror {α : Type} : Bin α → Bin α
  | .leaf x => .leaf x
  | .node l r => .node (mirror r) (mirror l)

theorem size_pos {α : Type} (t : Bin α) : 0 < size t := by
  induction t with
  | leaf _ => simp [size]
  | node l r ihl ihr =>
      simp [size]
      exact Nat.add_pos_left ihl _

theorem size_mirror {α : Type} (t : Bin α) : size (mirror t) = size t := by
  induction t with
  | leaf _ => rfl
  | node l r ihl ihr =>
      simp [mirror, size, ihl, ihr, Nat.add_comm]

/-- 缺口：镜像对合 -/
theorem mirror_mirror_gap {α : Type} (t : Bin α) : mirror (mirror t) = t := by
  sorry

end Lemmastep.TreeStep
