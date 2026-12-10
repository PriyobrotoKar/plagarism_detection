from .base import Adapter

ADAPTER = Adapter(
    language="python",
    comment_types=frozenset({"comment"}),
    identifier_types=frozenset({"identifier"}),
    number_types=frozenset({"integer", "float"}),
    string_types=frozenset({"string", "concatenated_string"}),
    library_names=frozenset(
        """print input len range int float str list dict set tuple bool sorted sum min max abs map
        filter zip enumerate open round pow reversed any all ord chr isinstance type format divmod
        append extend pop insert remove keys values items get sort split join strip lstrip rstrip
        upper lower replace find count index startswith endswith read readline readlines write
        math sqrt floor ceil log sys stdin stdout exit os collections defaultdict Counter deque
        heapq heappush heappop itertools functools reduce""".split()
    ),
    call_contexts=frozenset({"call", "attribute"}),
)
