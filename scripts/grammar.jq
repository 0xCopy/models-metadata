# Grammar extraction: a facts/listing JSON Schema node -> a small, comparable grammar node.
# Consumed by scripts/grammar.sh (jq only; no Python).
def node:
  if type == "object" then
    if has("anyOf") then
      ([.anyOf[] | select(.type != "null")] | first) as $branch
      | ($branch | node)
        + (if ([.anyOf[] | select(.type == "null")] | length) > 0 then {nullable: true} else {} end)
    elif has("oneOf") then
      ([.oneOf[] | select(.type != "null")] | first) as $branch
      | ($branch | node)
        + (if ([.oneOf[] | select(.type == "null")] | length) > 0 then {nullable: true} else {} end)
    elif has("$ref") then
      {ref: .["$ref"]}
    else
      (if has("type") then
         {types: (if (.type | type) == "array" then .type else [.type] end)}
       else {} end)
      + (if has("enum") then {enum: .enum} else {} end)
      + (if has("pattern") then {pattern: .pattern} else {} end)
      + (if has("properties") then {properties: (.properties | with_entries(.value |= node))} else {} end)
      + (if has("additionalProperties") then
           {additional: (if (.additionalProperties | type) == "object" then (.additionalProperties | node)
                         else .additionalProperties end)}
         else {} end)
      + (if has("items") then {items: (.items | node)} else {} end)
      + (if has("patternProperties") then {pattern_properties: (.patternProperties | keys)} else {} end)
    end
  else . end;
