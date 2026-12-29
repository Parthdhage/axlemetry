# Electrical guardrail scope

The existing `guardrails.py` predicates reference BAJA SAEINDIA eBAJA 2026 Rev01. They are a limited evidence checklist, not certification or a substitute for the current rulebook/technical inspection. The `RULES` mapping contains clause locators, implementation status and pending checks. No current-edition validity is asserted here.

- Unknown inputs must remain unknown, not pass.
- The Category I/II boundaries, declared instantaneous power and main low-voltage source are evaluated only for supplied operating points.
- The protection predicates check declared ratings; they do not establish coordination, safe installation or compliance.
- Controller ranking is a mass comparison after a narrow declared voltage/current screen; it is not a purchasing or design recommendation.
- Hardware evidence must establish conditions, provenance, duty cycle and uncertainty. Battery predictions remain exploratory because the committed validation missed 7 of 22 comparisons.

Run `python -m unittest discover -s tests -v` to check software behavior. Review the original rulebook and have a qualified reviewer confirm scope, updates and applicability before use.
