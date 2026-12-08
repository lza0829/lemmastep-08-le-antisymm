namespace Lemmastep.MapStep

def Assoc (α β : Type) := List (α × β)

def keys {α β : Type} : Assoc α β → List α
  | [] => []
  | (k, _) :: rest => k :: keys rest

def lookup {α β : Type} [BEq α] (k : α) : Assoc α β → Option β
  | [] => none
  | (k', v) :: rest => if k == k' then some v else lookup k rest

theorem lookup_nil {α β : Type} [BEq α] (k : α) :
    lookup (β := β) k ([] : Assoc α β) = none := rfl

/-- 辅助缺口：beq 反射（插入命中依赖） -/
theorem beq_refl_gap {α : Type} [BEq α] (k : α) : (k == k) = true := by
  sorry

/-- 卡点：刚插入的键必可查到（依赖 beq 反射辅证） -/
theorem lookup_cons_hit_gap {α β : Type} [BEq α] (k : α) (v : β) (rest : Assoc α β) :
    lookup k ((k, v) :: rest) = some v := by
  sorry

/-- 卡点：键表长度与表长一致 -/
theorem keys_length_gap {α β : Type} (m : Assoc α β) :
    (keys m).length = m.length := by
  sorry

end Lemmastep.MapStep
