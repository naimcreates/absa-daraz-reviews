# Changelog — V2.3 → V2.4 (third adversarial privacy check, 14 Dec 2026)

Trigger: Naim asked for another check after two failed "clean" claims.
Third check with new adversarial methods
(`../v2.3/THIRD_PRIVACY_CHECK.md`) found V2.3 still contained personal
names (sellers, riders, delivery men, hub agent, reviewer signatures):
40 name mentions, 6 named small shops, 2 channel/group names,
1 partial order number, 1 hash-like ID. No phones/emails/credentials/
precise addresses survived. No new collection; 96,774 rows in/out;
46 rows changed; V2.3 untouched. Normalized text/hash/counts and
exact-duplicate groups (2,159 groups / 14,460 rows) regenerated.
Full adversarial suite re-run on V2.4: phone-like 0, emails 0,
name residual = verified false positives only.
Residual: generic seller mentions, town/district locations, verbatim
searchability — de-identified, not anonymous. **Use V2.4; V2.3 is
superseded.**
