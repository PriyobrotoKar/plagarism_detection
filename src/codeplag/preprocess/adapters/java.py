from .base import Adapter

ADAPTER = Adapter(
    language="java",
    comment_types=frozenset({"line_comment", "block_comment", "comment"}),
    identifier_types=frozenset({"identifier", "type_identifier"}),
    number_types=frozenset(
        {"decimal_integer_literal", "hex_integer_literal", "octal_integer_literal",
         "binary_integer_literal", "decimal_floating_point_literal", "hex_floating_point_literal"}
    ),
    string_types=frozenset({"string_literal", "character_literal", "text_block"}),
    library_names=frozenset(
        """System out err in println print printf Scanner nextInt nextLine next nextDouble nextLong
        hasNext hasNextInt close Math max min abs sqrt pow floor ceil random String Integer Long
        Double Character Boolean parseInt parseLong parseDouble valueOf length charAt substring
        equals equalsIgnoreCase compareTo indexOf toCharArray toString split trim isEmpty ArrayList
        LinkedList HashMap TreeMap HashSet TreeSet List Map Set Queue Deque Stack Arrays Collections
        StringBuilder append reverse add get put set remove size contains containsKey getOrDefault
        keySet values entrySet sort asList fill isDigit isLetter BufferedReader InputStreamReader
        readLine""".split()
    ),
    call_contexts=frozenset({"method_invocation", "field_access"}),
    library_type_contexts=frozenset({"type_identifier"}),
    binary_types=frozenset({"binary_expression"}),
    cf_symbols={
        "for_statement": "L", "enhanced_for_statement": "L", "while_statement": "L", "do_statement": "L",
        "if_statement": "B", "switch_expression": "B", "switch_statement": "B", "ternary_expression": "B",
        "method_invocation": "C", "object_creation_expression": "C",
        "return_statement": "R",
    },
)
