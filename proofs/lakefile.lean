import Lake
open Lake DSL

package «lemmastep» where
  -- pure stdlib ladder; no mathlib
  moreLeanArgs := #["-DwarningAsError=false"]

@[default_target]
lean_lib «Lemmastep» where
  globs := #[.submodules `Lemmastep]
