# Research Plan

**Strategy**: staircase_monomial_proof

**Priority tools**: get_monomial_family_across_primes, record_established_finding, modular_ideal_reduction

STAIRCASE COEFFICIENT PROOF DEVELOPMENT - FINAL PHASE

MAJOR PROGRESS THIS ITERATION:
- Confirmed Vandermonde determinant connection: staircase monomial x₀^(n-1)·x₁^(n-2)·...·x_(n-1)^0 is the leading term of ∏_{i<j}(x_i - x_j)
- Established asymmetric structure prevents the symmetric cancellation that plagues the standard monomial
- Verified gap case resolution: C3+C3 and C2+C4 have nonzero staircase coefficients despite zero standard coefficients
- Extended orbit structure analysis: C4 has 8/24 permutations with coefficient 70, C5 shows similar but more complex patterns

NEXT ITERATION - PROOF COMPLETION PRIORITIES:

1. MATHEMATICAL PROOF OUTLINE: The staircase coefficient characterization gives us:
   - ZERO staircase coefficient ⟺ NO graceful labelings (exceptions C3, C2+C3) 
   - NONZERO staircase coefficient ⟺ graceful labelings exist (all other tested graphs)
   - By generalized Nullstellensatz: nonzero staircase coefficient with sets A_i = {1,...,n} proves graceful labeling exists

2. REMAINING THEORETICAL WORK:
   - Prove the staircase coefficient is nonzero for ALL disjoint unions of cycles except C3 and C2+C3
   - The key insight: asymmetric Vandermonde structure (n-1, n-2, ..., 1, 0) aligns with graceful labeling ordering
   - Investigate why ONLY the minimal non-graceful cases (C3, C2+C3) cause complete vanishing

3. COMPUTATIONAL VERIFICATION: Test a few more complex cases like C4+C4, C2+C6, C3+C5 to confirm the pattern holds before attempting the general proof.

4. PROOF STRATEGY: If staircase coefficient characterization holds universally, this completes the Hertz-Picouleau conjecture via the generalized Combinatorial Nullstellensatz.

Focus on the remaining theoretical gaps and proof structure - the computational evidence is now overwhelming.