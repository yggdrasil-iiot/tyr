"""Editor 2.12.0: the 2.11.0 generation contract with bounded selectors (P4-F C2b-2).

A selector picks one of its candidates by an index read from a source. The contract declares the selecting product node,
the index node, the candidate nodes in order and the out-of-range policy, and the checker compares the graph with them;
a previousIndex input (product state) is refused and the selection policy must reference the selector's out-of-range
policy. The rules live in interpretation_contracts_211.check; nothing is run.
"""
import interpretation_contracts_211 as c211

VERSION = "2.12.0"
OPS = c211.OPS | {"bounded-selector"}


def check_generation_contract_212(contract, snapshot, bundle, profile, decisions, context, wire, previous_contexts=()):
    """One 2.12.0 generation contract. Refuses with one code; otherwise returns verdicts and blockers."""
    return c211.check(contract, snapshot, bundle, profile, decisions, context, wire, previous_contexts, VERSION, OPS)
