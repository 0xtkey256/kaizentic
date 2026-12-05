# Kaizentic's own guarantees

Kaizentic checks code against its spec, so Kaizentic is checked against this one. The implementation under
test is the installed `kaizentic` package, reached through `adapters/kaizentic_self.py`.

Terms. A *property* is one generated test function. A *variant* is one of the independent properties written
for the same clause. A *repair* is a candidate implementation returned by the coding model; it is *accepted*
when it replaces the implementation. A *mutant* is a deliberately wrong version of an implementation; a test
suite *kills* it when a test that passes on the real implementation fails on the mutant. The *probe inputs* are
a fixed list of calls used to compare a mutant with the real implementation; a mutant that is not identical on
them is *live*. The *reference implementation* is a trusted implementation used to validate properties. The
*slug* of a clause id is the id with every non-alphanumeric character replaced by an underscore, so K-1.1 has
the slug K_1_1.

1. A repair MUST NOT be accepted if a property that passed before the repair fails after it.
2. A mutant whose behaviour is identical on the probe inputs MUST NOT count toward intent coverage.
3. Intent coverage MUST equal the number of killed live mutants divided by the number of live mutants.
4. A property that fails on the reference implementation MUST NOT count as evidence of a violation.
5. A test name built from a clause id and a variant number MUST parse back to that clause id's slug and that variant.
6. A human decision MUST keep only the chosen variant of the decided clause.
7. The rule splitter MUST turn every sentence that contains MUST or MUST NOT into a clause of its own.
