from .base import Adapter

C_LIBRARY = frozenset(
    """printf scanf puts gets fgets getchar putchar malloc calloc realloc free strlen strcpy strncpy
    strcmp strncmp strcat strchr strstr memset memcpy memmove qsort bsearch abs labs fabs sqrt pow
    floor ceil exit fopen fclose fprintf fscanf sprintf sscanf fread fwrite atoi atol atof rand srand
    time toupper tolower isdigit isalpha isspace""".split()
)
C_ALWAYS = frozenset({"NULL", "EOF", "stdin", "stdout", "stderr", "INT_MAX", "INT_MIN"})
C_CF_SYMBOLS = {
    "for_statement": "L", "while_statement": "L", "do_statement": "L",
    "if_statement": "B", "switch_statement": "B", "conditional_expression": "B",
    "call_expression": "C",
    "return_statement": "R",
}

ADAPTER = Adapter(
    language="c",
    comment_types=frozenset({"comment"}),
    identifier_types=frozenset(
        {"identifier", "field_identifier", "type_identifier", "statement_identifier"}
    ),
    number_types=frozenset({"number_literal"}),
    string_types=frozenset({"string_literal", "char_literal", "system_lib_string"}),
    library_names=C_LIBRARY,
    always_keep=C_ALWAYS,
    call_contexts=frozenset({"call_expression", "field_expression"}),
    binary_types=frozenset({"binary_expression"}),
    cf_symbols=C_CF_SYMBOLS,
)
