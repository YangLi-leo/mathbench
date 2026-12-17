-- Appended by the harness after a submission for a ProveOrDisprove item.
-- Prints "MB_COMMIT <ok|fail|unknown> head=<head constant> decl=<declaration>".
-- The proof must apply one of the two constructors at the top level, so the head
-- constant of the elaborated proof term has to be proved or disproved.
open Lean Meta in
#eval show MetaM Unit from do
  let env ← getEnv
  let declName := "__THM_NAME__".toName
  match env.find? declName with
  | none => IO.println ("MB_COMMIT unknown decl=" ++ declName.toString)
  | some info =>
    -- ConstantInfo.value? does not expose theorem bodies in this toolchain,
    -- so the constructors are matched explicitly.
    let value? : Option Expr := match info with
      | .thmInfo v => some v.value
      | .defnInfo v => some v.value
      | _ => none
    match value? with
    | none => IO.println ("MB_COMMIT unknown decl=" ++ declName.toString)
    | some v =>
      let mut e := v
      let mut fuel := 200
      while fuel > 0 do
        fuel := fuel - 1
        match e with
        | .lam _ _ b _ => e := b
        | .letE _ _ _ b _ => e := b
        | .mdata _ b => e := b
        | _ => break
      let headName := match e.getAppFn with | .const n _ => n.toString | _ => "<not-a-const>"
      let ok := headName == "MathBench.ProveOrDisprove.proved" || headName == "MathBench.ProveOrDisprove.disproved"
      IO.println ("MB_COMMIT " ++ (if ok then "ok" else "fail") ++ " head=" ++ headName ++ " decl=" ++ declName.toString)
