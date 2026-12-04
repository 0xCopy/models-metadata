# Flat grammar table: one line per known path, "path<TAB>types<TAB>enum<TAB>nullable".
# Consumed by scripts/grammar.sh (jq only). Every host integration embeds the result and checks
# keys against it: a known path is recognized, "path.*" allows any child, anything else warns.
#
# Every path passed into a recursive call is bound to a variable first: jq evaluates a function
# argument lazily in the callee's scope, so passing a parameter expression by name would let a
# deeper call rebind it (observed: scope.provider became concurrency.concurrency.scope).
def spec(node; defs; prefix):
  if (node | type) != "object" then empty
  elif (node.ref // "") != "" and (node.ref | startswith("#/$defs/"))
  then (node.ref | sub("^#/\\$defs/"; "")) as $name | prefix as $p | spec(defs[$name]; defs; $p)
  else
    def props:
      [node.properties // {} | to_entries[] | .key as $k
       | (if prefix == "" then $k else prefix + "." + $k end) as $p
       | spec(.value; defs; $p)] | add // [];
    (if (node.types // []) != [] then (node.types | join("|")) else "any" end) as $types
    | (if (node.enum // []) != [] then (node.enum | map(tostring) | join(",")) else "" end) as $enum
    | (if node.nullable then "nullable" else "" end) as $null
    | [prefix + "\t" + $types + "\t" + $enum + "\t" + $null]
    + props
    + (if node.items then prefix as $p | spec(node.items; defs; $p) else [] end)
    + (if (node.additional | type) == "object" then
         (prefix + ".*") as $w | [$w + "\tany\t\t"] + spec(node.additional; defs; $w)
       else [] end)
  end;
