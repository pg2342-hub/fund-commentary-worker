"""A fund commentary Worker, laid out the way a Lemma Worker is: a Connection brings data in, Functions do the
deterministic work, one agent State does the writing, a check State decides what can stand, and a handoff State
waits for a named person. Every State's output is written to the run log, so any run can be replayed or resumed."""
