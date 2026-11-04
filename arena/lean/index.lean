-- Declaration suffixes mirror `context.lean` so both paths agree on generated names.
meta def arenaGeneratedSuffixes : List String :=
  ["inj", "injEq", "brecOn", "binductionOn", "sizeOf_spec", "eq_def", "ext_iff", "noConfusion",
    "noConfusionType", "below", "ibelow", "casesOn", "recOn", "rec", "congr_simp", "induct",
    "induct_unfolding"]

-- Compiler-made numbered names (`match_1`, `eq_2`, `proof_3`) that `Name.isInternal` misses.
meta def arenaNumberedAux (last : String) : Bool :=
  ["match_", "eq_", "proof_"].any (fun lead =>
    last.startsWith lead && last.length > lead.length &&
      (last.drop lead.length).all (fun c => c.isDigit || c == '_'))

meta unsafe def arena_indexModuleRanges (moduleName : Lean.Name) : IO (Array (Lean.Name × Lean.DeclarationRanges)) := do
  let fileName ← Lean.findOLean moduleName
  let parts ← Lean.readModuleDataParts #[fileName, Lean.OLeanLevel.server.adjustFileName fileName]
  for (data, _) in parts do
    for (extension, entries) in data.entries do
      if extension == Lean.declRangeExt.name then
        return unsafeCast entries
  return #[]

open Lean Elab Command Meta in
elab "arena_index" : command => do
  let env ← getEnv
  let outputPath : System.FilePath := @@INDEX_PATH@@
  let handle ← IO.FS.Handle.mk outputPath .write
  let moduleRanges ← IO.mkRef ({} : Std.HashMap Lean.Name (Std.HashMap Lean.Name Lean.DeclarationRanges))
  -- A private name `_private.<Module>.0.<user name>` is judged by its user name: the `_private` prefix alone
  -- makes every private declaration internal, though in-file and `import all` code can use it.
  let isGenerated (declName : Lean.Name) : Bool :=
    let userName := (Lean.privateToUserName? declName).getD declName
    userName.isInternal || userName.isInternalDetail || Lean.isAuxRecursor env declName || Lean.isNoConfusion env declName ||
      Lean.Meta.isMatcherCore env declName || match userName with
        | .str _ last => arenaGeneratedSuffixes.contains last || arenaNumberedAux last
        | _ => false
  let declKind (declName : Lean.Name) (info : Lean.ConstantInfo) : String :=
    if Lean.Meta.isInstanceCore env declName then "instance" else
    match info with
    | .thmInfo _ => "theorem"
    | .axiomInfo _ => "axiom"
    | .defnInfo _ => "def"
    | .opaqueInfo _ => "opaque"
    | .inductInfo _ => if isClass env declName then "class" else if isStructure env declName then "structure" else "inductive"
    | .ctorInfo _ => "constructor"
    | .recInfo _ => "recursor"
    | .quotInfo _ => "quot"
  let rec stripPi : Nat → Lean.Expr → Lean.Expr
    | 0, expr => expr
    | fuel + 1, .forallE _ _ body _ => stripPi fuel body
    | fuel + 1, .mdata _ body => stripPi fuel body
    | _, expr => expr
  let headOf (expr : Lean.Expr) : String :=
    match (stripPi 100 expr).getAppFn with
    | .const declName _ => declName.toString
    | _ => ""
  let typeText (info : Lean.ConstantInfo) : CommandElabM String := do
    try
      let formatted ← liftTermElabM (do pure (← ppExpr info.type).pretty)
      pure (if formatted.length > 600 then (String.ofList (formatted.toList.take 599)) ++ "…" else formatted)
    catch _ => pure ""
  let rangesFor (declName : Lean.Name) : CommandElabM (Option (Nat × Nat)) := do
    match ← findDeclarationRanges? declName with
    | some range => pure (some (range.range.pos.line, range.range.endPos.line))
    | none =>
      match env.getModuleIdxFor? declName with
      | none => pure none
      | some idx => do
        let moduleName := env.header.moduleNames[idx.toNat]!
        let ranges ← match (← moduleRanges.get)[moduleName]? with
          | some ranges => pure ranges
          | none => do
            let found ← try unsafe arena_indexModuleRanges moduleName catch _ => pure #[]
            let table : Std.HashMap Lean.Name Lean.DeclarationRanges :=
              found.foldl (fun acc item => acc.insert item.1 item.2) {}
            moduleRanges.modify (·.insert moduleName table)
            pure table
        match ranges[declName]? with
        | some range => pure (some (range.range.pos.line, range.range.endPos.line))
        | none => pure none
  -- Types already printed for this workspace and toolchain by an earlier row: Python fills them in.
  let cachedNames : Std.HashSet String := ((← IO.FS.readFile @@CACHED_PATH@@).splitOn "\n").foldl
    (fun acc line => if line.isEmpty then acc else acc.insert line) {}
  let rows := env.constants.map₁.toList ++ env.constants.map₂.toList
  for (declName, info) in rows do
    let privateName := isPrivateName declName
    let generated := isGenerated declName
    -- A constant of the current file has no module index.
    let moduleName := match env.getModuleIdxFor? declName with
      | none => "(this file)"
      | some idx => (env.header.moduleNames[idx.toNat]!).toString
    let range ← rangesFor declName
    -- A private name is usable from this file exactly when Lean resolves its user name to it here
    -- (same file, `import all`, or a private part loaded anywhere in the imports).
    let usable ← if privateName && !generated then do
        let found ← try resolveGlobalName ((Lean.privateToUserName? declName).getD declName) catch _ => pure []
        pure (found.any (·.1 == declName))
      else pure false
    let mut fields : List (String × Json) := [
      ("name", toJson declName.toString),
      ("kind", toJson (declKind declName info)),
      ("module", toJson moduleName),
      ("line", match range with | some (line, _) => toJson line | none => Json.null),
      ("end_line", match range with | some (_, line) => toJson line | none => Json.null),
      ("generated", toJson generated),
      ("private", toJson privateName),
      ("usable", toJson usable)]
    -- Search never shows generated declarations; handle resolution needs only the fields above, so skip the
    -- pretty-printer and constant walk for them. Private ones keep their type: the loader decides who sees them.
    let declText := declName.toString
    if !generated && moduleName != "(this file)" && cachedNames.contains declText then
      fields := fields ++ [("type", Json.null), ("head", toJson ""), ("consts", Json.arr #[]), ("cached", toJson true)]
    else if !generated then
      -- Imported types print in a neutral scope (no namespace, no `open`), so every row of the workspace
      -- shares one cached text; the row's own declarations print where they stand.
      let signature ← if moduleName == "(this file)" then typeText info else
        withScope (fun scope => { scope with currNamespace := .anonymous, openDecls := [] }) (typeText info)
      let consts := info.type.getUsedConstants.filter (fun used =>
        !((Lean.privateToUserName? used).getD used).isInternal && !Lean.Meta.isInstanceCore env used)
      fields := fields ++ [
        ("type", toJson signature),
        ("head", toJson (headOf info.type)),
        ("consts", Json.arr (((consts.toList.take 40).map (fun used => Json.str used.toString)).toArray))]
    else
      fields := fields ++ [("type", Json.null), ("head", toJson ""), ("consts", Json.arr #[])]
    handle.putStrLn (Json.mkObj fields).compress
  handle.flush

arena_index
