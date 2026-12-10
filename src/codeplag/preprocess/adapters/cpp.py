from .base import Adapter
from .c import C_ALWAYS, C_CF_SYMBOLS, C_LIBRARY

ADAPTER = Adapter(
    language="cpp",
    comment_types=frozenset({"comment"}),
    identifier_types=frozenset(
        {"identifier", "field_identifier", "type_identifier", "namespace_identifier",
         "statement_identifier"}
    ),
    number_types=frozenset({"number_literal"}),
    string_types=frozenset({"string_literal", "char_literal", "system_lib_string"}),
    atomic_types=frozenset({"raw_string_literal"}),
    library_names=C_LIBRARY
    | frozenset(
        """std vector string map set pair unordered_map unordered_set queue stack deque list
        priority_queue array push_back pop_back emplace_back size length begin end rbegin rend sort
        reverse max min swap getline make_pair insert erase find count empty clear front back top
        push pop first second substr to_string stoi accumulate lower_bound upper_bound""".split()
    ),
    always_keep=C_ALWAYS | frozenset({"cout", "cin", "cerr", "endl", "nullptr"}),
    call_contexts=frozenset(
        {"call_expression", "field_expression", "qualified_identifier", "template_function"}
    ),
    library_type_contexts=frozenset({"type_identifier", "namespace_identifier", "field_identifier"}),
    binary_types=frozenset({"binary_expression"}),
    cf_symbols=C_CF_SYMBOLS | {"for_range_loop": "L"},
)
