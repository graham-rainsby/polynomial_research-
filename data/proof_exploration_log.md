# Proof Exploration Log

## Problem
Prove the staircase monomial coefficient in R = P mod vanishing ideal is nonzero
for all disjoint unions of directed cycles except C3 and C2+C3.

This would complete the Hertz-Picouleau conjecture via Alon's Theorem 1.2.

## Key Formula (established 2026-04-19)

```
staircase_coeff = SF(n) * sum_{sigma} sgn(sigma) * p2(sigma) * prod_i M[i, sigma_i]
```

Where:
- SF(n) = superfactorial = prod_{k=1}^{n-1} k! (ALWAYS nonzero)
- sgn(sigma) = sign of permutation
- p2(sigma) = edge distinctness polynomial evaluated at sigma
- M[i][a] = coefficient of x^{n-1-i} in the Lagrange basis polynomial L_a(x)
- det(M) = (-1)^{n(n-1)/2} / SF(n) (ALWAYS nonzero, proven for all n)
- p1(sigma) = sgn(sigma) * SF(n) for ALL permutations of {1,...,n}

So the question reduces to: is the inner sum nonzero?

## Exact Staircase Coefficients

| Graph | n | Coefficient |
|-------|---|-------------|
| C2 | 2 | 6 |
| C3 | 3 | 0 (exception) |
| C4 | 4 | -900 |
| C5 | 5 | -8,626,662,800 |
| C2+C3 | 5 | 0 (exception) |
| C6 | 6 | -6,388,439,840,657,280 |
| C7 | 7 | 7,965,681,039,665,190,858,240 |

Confirmed nonzero (mod multiple primes): C8, C9, C2+C2, C3+C3, C2+C4, C3+C4,
C2+C5, C3+C5, C4+C4, C2+C6, C2+C2+C2, C2+C2+C3

---

## Approaches Explored

### 1. Same-sign argument (RULED OUT 2026-04-20)
**Idea**: If all P(sigma)*W(sigma) terms have the same sign, the sum can't cancel.
**Result**: Only works for C2 (all positive) and C5 (all negative).
C4, C6, C7 all have mixed signs. C7 ratio is 1.0116 — very close to balanced.
**Status**: DEAD END for a general proof.

### 2. Factorization patterns (RULED OUT 2026-04-20)
**Idea**: Factor the exact integer coefficients to find a closed-form.
**Result**: Numbers are too large and irregular. C4=-900=-(2*3*5)^2 looks nice
but C5=-8626662800 = -2^4 * 3^2 * 5^2 * 7^2 * 11 * 13 * 17 has no pattern.
**Status**: DEAD END.

### 3. Dominance argument (NOT YET TRIED)
**Idea**: One graceful labeling contributes a term larger than all others combined.
**Status**: Unlikely given the close ratio for C7 (1.0116).

### 4. Determinant / permanent expression (PARTIALLY EXPLORED 2026-04-20)
**Idea**: Express staircase coefficient as det or permanent of a structured matrix.
**Result**: The formula is sum_sigma sgn(sigma) * p2(sigma) * prod_i M[i,sigma_i].
This is like a weighted determinant, but p2(sigma) depends on the full permutation,
not individual matrix entries. NOT a standard determinant or permanent.
det(M) itself = (-1)^{n(n-1)/2} / SF(n), always nonzero (proven).
**Status**: Partial progress. The matrix M is well-understood but the p2 weighting
prevents expressing the full coefficient as a simple determinant.

### 5. Symmetry breaking analysis (EXPLORED 2026-04-20)
**Idea**: Understand why the standard monomial cancels but staircase doesn't.
**Key finding**: For the symmetric monomial, W(sigma) = 1/SF(n)^2 is CONSTANT
for all permutations. So symmetric coeff = (1/SF) * sum P(sigma), which cancels
when P has the right symmetry (cycle rotations give opposite signs).
For the staircase, W(sigma) VARIES across permutations (e.g., for C4: 44/9, 77/12,
21/4, 14, 57/8, 19, 104/9, 91/6). The varying weights break the cancellation.
**Status**: Explains the MECHANISM but doesn't prove nonvanishing in general.
"Varying weights make cancellation harder" is not "impossible."

### 6. Working mod a prime p (IN PROGRESS 2026-04-20)
**Idea**: Inspired by Hefetz et al.'s antimagic labeling proof. They showed
coefficients are nonzero by working in GF(p) and using Fermat/Wilson theorems
to simplify expressions. If we can show the staircase coefficient is nonzero
mod some specific prime p (depending on graph structure), that suffices.
**Relevant precedent**: Hefetz proved graphs with C_p-factor are antimagic
by working mod p. The Alon-Tarsi conjecture is proven for n=p-1 and n=p+1
using finite field techniques (Drisko 1997, Glynn 2010).

**Results so far (2026-04-20):**

6a. **Scaling symmetry PROVES p=n+1 fails (PROVEN)**: When p=n+1 is prime,
   {1,...,n} = GF(p)*. The map x_i -> c*x_i (c in GF(p)*) permutes the evaluation
   grid, so P(cx) = c^{deg(P)} * P(x) = c^{n(n-1)} * P(x). This forces the
   coefficient of any monomial with total degree d to be 0 unless n | (d - n(n-1)).
   The staircase has d = n(n-1)/2, so need n | n(n-1)/2, i.e. n must be odd.
   But n+1 prime => n even (since n+1 > 2). Therefore staircase MUST be 0 mod n+1.
   **This is a complete algebraic proof, not just empirical.**

6b. **Primes > 2n empirically work**: For p > 2n, all edge differences are distinct
   mod p. Tested: every non-exceptional graph has nonzero staircase mod smallest
   prime > 2n. Specifically:
   - C2 mod 5=1, C4 mod 11=2, C5 mod 11=3, C6 mod 13=10, C7 mod 17=10, C8 mod 17=4
   - C2+C2 mod 11=9, C2+C4 mod 13=12, C3+C3 mod 13=6, C3+C4 mod 17=16
   - C2+C5 mod 17=16, C4+C4 mod 17=9, C2+C6 mod 17=16, C3+C5 mod 17=11

6c. **C5 zero mod 7, C8 zero mod 41**: Some primes happen to divide the exact
   integer coefficient. These are sporadic, not structural (unlike the n+1 case).

6d. **|p2| NOT constant for larger graphs**: |p2| varies across graceful labelings
   for C6 (5 values), C7 (8 values), C3+C3 (2 values). Constant only for C2, C4,
   C5, C2+C2, C2+C4. So factoring out |p2| won't simplify the general case.

**Still needed**: A closed-form or structural argument for WHY the coefficient is
nonzero mod some specific prime. The Hefetz trick used Wilson's theorem (p-1)! = -1
in GF(p) when the graph has a C_p factor. We need an analogous argument.
**Status**: PARTIAL PROGRESS. Scaling symmetry result is solid. Need proof of nonzero.

### 7. Alon-Tarsi orientation counting (IN PROGRESS 2026-04-20)
**Idea**: Express the coefficient as a difference of even/odd combinatorial
objects (Eulerian subdigraphs or similar). Then show the count is imbalanced.
**Status**: STARTING NOW.

### 8. |p2| constancy observation (PARTIAL 2026-04-20)
**Idea**: If |p2| is constant across graceful labelings, the formula simplifies to
|p2| * sum of sgn(sigma)*prod_i M[i,sigma_i] weighted by sgn(p2(sigma)).
**Result**: |p2| IS constant for C2, C4, C5, C2+C2, C2+C4 but NOT for C6, C7,
C3+C3, C3+C4. Edge label sets come in negated pairs (negation preserves |p2|).
**Status**: NOT a path to general proof. Interesting structural observation only.

### 9. W > 0 Theorem (PROVEN 2026-04-20)
**Theorem**: W(sigma) = prod_i M[i, sigma_i] > 0 for ALL permutations sigma of {1,...,n},
for ALL n >= 1.

**Proof**: The sign of M[i][a] is exactly (-1)^{i+a+n}. This follows from:
- M[i][a] = [x^{n-1-i}] L_a(x) = (-1)^i * e_i({1,...,n}\{a}) / g'(a)
- e_i({1,...,n}\{a}) > 0 (elementary symmetric polynomial of positive integers)
- g'(a) = (-1)^{n-a} * (a-1)! * (n-a)! has sign (-1)^{n-a} = (-1)^{n+a}
- Therefore sgn(M[i][a]) = (-1)^i / (-1)^{n+a} = (-1)^{i+n+a}

For ANY permutation sigma:
sgn(W) = prod_i (-1)^{i+sigma_i+n} = (-1)^{sum_i i + sum_i sigma_i + n^2}
= (-1)^{n(n-1)/2 + n(n+1)/2 + n^2} = (-1)^{2n^2} = 1.  QED.

**Consequence**: The staircase sum becomes
S = sum_{graceful} epsilon(sigma) * |p2(sigma)| * W(sigma)
where epsilon(sigma) = sgn(sigma)*sgn(p2(sigma)) in {+1,-1} and all other factors positive.

### 10. Epsilon structure analysis (2026-04-20)
**Finding**: The unweighted epsilon count is BALANCED for C4, C6, C7 (equal
number of eps=+1 and eps=-1 graceful labelings). Only C2 and C5 have all
epsilon the same sign.

**Cyclic rotation**: For C_n, rotating positions preserves epsilon (both sgn(sigma)
and sgn(p2) flip by (-1)^{n-1}, canceling in the product). Graceful labelings
form orbits of size n under position rotation, each orbit having constant epsilon.

**The mechanism**: Within each epsilon-orbit, W varies because different positions
have different Lagrange weights. The STAIRCASE exponents create position-dependent
weights that break the cyclic symmetry of C_n. Uniform exponents (like the standard
monomial) give constant W, leading to cancellation. The staircase specifically avoids this.

**Reflection formula (PROVEN)**: |p2| is invariant under position reflection.
So: S = sum_{half of graceful} |p2(sigma)| * [W(sigma) - W(reverse(sigma))]
where the sum is over one epsilon group, and reverse(sigma) is in the other.

**NOT same-sign**: The differences W(sigma)-W(reverse) have MIXED signs for C4, C6, C7.
Only C2 and C5 have all epsilon=-1 (trivially nonzero: sum of same-sign terms).

**Status**: Clean reformulation established. The general proof still needs an argument
that this mixed-sign sum doesn't cancel for non-exceptions.

---

## Key Observations

1. The staircase monomial is the leading term of the Vandermonde determinant p1.
2. For exceptions (C3, C2+C3): zero graceful labelings -> empty sum -> coeff = 0.
   This completely explains the exceptions.
3. The hard direction is showing the sum is nonzero when graceful labelings exist.
4. The problem seems fundamentally combinatorial, not algebraic — we need to show
   a weighted count of graceful labelings doesn't cancel, not manipulate polynomials.
5. The weights W(sigma) = prod_i M[i, sigma_i] depend on WHERE in the labeling
   each value is placed, creating an asymmetry that prevents cancellation.
6. p=n+1 is PROVABLY bad due to scaling symmetry of GF(p)*.
7. Primes > 2n empirically always work for non-exceptions.
8. M[0][a-1] = (-1)^{n-a} / ((a-1)!(n-a)!) — clean combinatorial form.
9. **(PROVEN)** W > 0 for ALL permutations. The sign structure of M is a clean
   checkerboard: sgn(M[i][a]) = (-1)^{i+a+n}.
10. Epsilon is preserved under cyclic rotation; W is not (breaks symmetry).
11. For graphs with constant |p2| (C2, C4, C5, C2+C2, C2+C4):
    S = |p2| * (sum_{eps=+1} W - sum_{eps=-1} W).
12. UNIFORM EPSILON: Only C2, C5, C2+C2 have all epsilon the same sign
    (trivially nonzero proof). Most graphs (C4, C6, C7, C3+C3, etc.) have mixed epsilon.
13. p1(sigma) = (-1)^{n(n-1)/2} * sgn(sigma) * SF(n) for all permutations of {1,...,n}.
    This follows from |prod_{i<j}(a_i-a_j)| = SF(n) for any permutation a.

### 11. Second moment / Paley-Zygmund analysis (RULED OUT 2026-04-21)
**Idea**: Since S = Σ ε(σ)·w(σ) with w>0, decompose into ε-classes. For balanced
epsilon (N+=N-), S=0 iff average weight μ+ = μ-. Use second moment bounds to show
μ+ ≠ μ-.
**Result**: Computed μ+/μ- ratios for all graphs up to n=8:
  - Balanced-ε graphs: C4 (0.975), C6 (1.792), C7 (0.989), C3+C3 (0.999), C2+C4 (1.002)
  - Imbalance ratio |S|/total SHRINKS with n: C4=1.2%, C7=0.6%, C3+C3=0.06%
  - Coefficient of variation of w GROWS with n (0.22 → 1.59 → 4.62)
  - The shrinking imbalance means a lower bound proof would need to fight convergence
**Status**: DEAD END for general proof. Reformulates without simplifying.
The approach reduces to "sum of Lagrange weights over one cyclic orbit ≠ sum over
its reflected orbit" — just the original problem in different language.

**KEY OBSERVATION**: Not all graphs have balanced epsilon. Three classes:
  1. UNIFORM ε (C2, C5, C2+C2): trivially nonzero — already proven
  2. UNBALANCED ε (C3+C4: 96/192, C2+C5: 120/80): N+ ≠ N-, so even
     constant weights give S ≠ 0. Could potentially prove these by showing
     WHY N+ ≠ N- for certain graph structures.
  3. BALANCED ε (C4, C6, C7, C3+C3, C2+C4): N+ = N- exactly, hardest case.
Identifying what makes epsilon balanced vs unbalanced could yield a partial proof
covering class 2 without needing to analyze weights at all.

---

### Literature search summary (2026-04-21)

Systematic search of 6 technique families:
- **Applicable**: Schauz/Lason/Alon-Tarsi framework (right language, doesn't hand us proof),
  Hefetz-Saluz-Tran mod-p strategy (most transferable technique)
- **Not applicable**: Permanent bounds (need all S_n, all positive), Barvinok (approximation
  not exact), Representation theory of S_n (G not conjugacy-stable), WZ method (not
  hypergeometric over permutation subsets), Character sums (no natural GF setting for weights)
- **Stones-Wanless "How not to prove Alon-Tarsi"**: Their impossibility results are specific
  to group-orbit congruences on Latin squares. Do NOT block our approach (different setting:
  subset of permutations, non-uniform weights, polynomial coefficient).

Key new references: Lason (2012) Quantitative Nullstellensatz, Rote (2023) Generalized
Lason-Alon-Zippel-Schwartz, Schauz (2008) Algebraically Solvable Problems, Alpoge (2014)
square-root cancellation bounds.

---

## Remaining proof strategies (prioritized, updated 2026-04-21)

A. **Mod-p weighted permanent** — Most promising. Show staircase coeff ≠ 0 mod p
   for suitable prime p > 2n. Hefetz-Saluz-Tran used Wilson's theorem + Nullstellensatz
   over GF(p) for antimagic labelings with C_p-factor. Our sum is a weighted permanent
   of the Lagrange matrix M. Empirically, smallest prime > 2n always works.

B. **Epsilon balance classification** — Identify which graphs have unbalanced epsilon
   (N+ ≠ N-). For these, S ≠ 0 follows without analyzing weights. Known unbalanced:
   C3+C4, C2+C5. Need to determine the pattern.

C. **Induction on components** — If staircase(G+C_2) can be related to staircase(G),
   we only need to prove the base cases and the inductive step.

D. **Algebraic variety argument** — The vanishing locus of the staircase coefficient
   (as a function of the graph) is an algebraic variety. Show it has dimension 0
   and only contains {C3, C2+C3}.

E. **Weight perturbation** — Show that the staircase weights are "generic enough"
   that cancellation requires the specific structure of C3 or C2+C3.
