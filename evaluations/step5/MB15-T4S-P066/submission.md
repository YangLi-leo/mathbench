PROOF:

Let
\[
E(u)=\{e\in\mathbb N:\exists S\subseteq\{1,\ldots,114\},\ \prod_{x\in S}x=23^e u\}.
\]
We prove that \(E(u)\) is an interval of natural numbers whenever \(23\nmid u\). This is precisely the required ord-connectedness.

### 1. Separating the factors of \(23\)

Since \(23^2>114\), the only multiples of \(23\) in \(\{1,\ldots,114\}\) are
\[
23=23\cdot1,\qquad46=23\cdot2,\qquad69=23\cdot3,\qquad92=23\cdot4.
\]
Call these four numbers coloured. Every other number is ordinary. If \(S\) represents \(23^e u\), then comparing exponents of \(23\) shows that \(S\) contains exactly \(e\) coloured numbers: ordinary numbers contribute no factor \(23\), and \(23\nmid u\). Thus
\[
0\le e\le4.
\]

Write \(v_p(n)\) for the exponent of the prime \(p\) in \(n\). Every ordinary number has a unique factorization
\[
n=r_n2^{\alpha_n}3^{\beta_n},\qquad \gcd(r_n,6)=1.
\]
Call \(n\) smooth when \(r_n=1\), and non-smooth when \(r_n>1\). For a coloured number \(23c\), where \(c\in\{1,2,3,4\}\), write
\[
c=2^{\gamma_c}3^{\delta_c}.
\]

For a selected subset \(S\), define:

- \(A,B\): the total exponents of \(2,3\) contributed by selected smooth ordinary numbers together with the cofactors of selected coloured numbers;
- \(a,b\): the total exponents of \(2,3\) contributed by selected non-smooth ordinary numbers;
- \(W\): the product of the numbers \(r_n>1\) belonging to selected non-smooth ordinary numbers.

Then \(\gcd(W,6)=1\), and unique factorization gives
\[
\prod_{x\in S}x=23^e2^{A+a}3^{B+b}W.
\]
Consequently, if this product equals \(23^e u\), cancellation of \(23^e\) gives
\[
u=2^{A+a}3^{B+b}W. \tag{1}
\]
In particular,
\[
v_2(u)=A+a,\qquad v_3(u)=B+b. \tag{2}
\]

### 2. An exact finite certificate for the smooth contribution

Let
\[
\mathcal T=\{(a,b)\in\mathbb N^2:2^a3^b\le114\}.
\]
Explicitly,
\[
\begin{aligned}
\mathcal T=\{&(0,0),(1,0),(2,0),(3,0),(4,0),(5,0),(6,0),\\
&(0,1),(1,1),(2,1),(3,1),(4,1),(5,1),\\
&(0,2),(1,2),(2,2),(3,2),\\
&(0,3),(1,3),(2,3),(0,4)\}.
\end{aligned}
\]
These \(21\) pairs correspond exactly to the smooth ordinary numbers.

Let \(\mathcal R\) be the set of exponent pairs obtainable from distinct smooth ordinary numbers. It is computed exhaustively by
\[
\mathcal R_0=\{(0,0)\},\qquad
\mathcal R_{j+1}=\mathcal R_j\cup\{(A+a,B+b):(A,B)\in\mathcal R_j\},
\]
processing the \(21\) pairs of \(\mathcal T\) one at a time. The update is simultaneous. By induction on \(j\), this records precisely all subsets of the first \(j\) smooth ordinary numbers, so the final \(\mathcal R\) is exhaustive.

For \(0\le k\le4\), let \(Q_k\) be the set of exponent pairs of products of \(k\) distinct cofactors from \(\{1,2,3,4\}\). Directly,
\[
\begin{aligned}
Q_0&=\{(0,0)\},\\
Q_1&=\{(0,0),(1,0),(0,1),(2,0)\},\\
Q_2&=\{(1,0),(0,1),(2,0),(1,1),(3,0),(2,1)\},\\
Q_3&=\{(1,1),(3,0),(2,1),(3,1)\},\\
Q_4&=\{(3,1)\}.
\end{aligned}
\]

Define a five-bit mask \(M(A,B)\) by setting bit \(k\) exactly when
\[
\exists r\in\mathcal R,\ \exists q\in Q_k\quad\text{such that}\quad r+q=(A,B). \tag{3}
\]
Thus bit \(k\) records that smooth contribution \(2^A3^B\) can be obtained using exactly \(k\) coloured numbers.

Here is the exact finite enumeration certificate. Start with \(\mathcal R_0=\{(0,0)\}\), apply the recurrence above, and then, for every \(r\in\mathcal R\) and every subset \(C\subseteq\{1,2,3,4\}\), set bit \(|C|\) at the coordinate \(r+q_C\), where \(q_C\) is the exponent pair of \(\prod_{c\in C}c\). This uses only integer-pair addition and bitwise OR. It is exhaustive because the recurrence considers every subset of smooth ordinary numbers and the second stage considers every subset of coloured numbers.

The exact output is:

- \(|\mathcal R|=1038\), with \(0\le A\le45\) and \(0\le B\le27\) on \(\mathcal R\);
- there are \(1171\) nonzero masks in the full box \(0\le A\le48,\ 0\le B\le28\);
- every nonzero mask is a nonempty interval of bits.

More explicitly, for each nonzero mask, let \(\ell\) and \(h\) be its least and greatest set bits. The exact check is that its set bits are precisely \(\ell,\ell+1,\ldots,h\). Grouping the \(1171\) coordinates by this interval gives
\[
\begin{array}{c|r}
[\ell,h]&\text{number of coordinates }(A,B)\\ \hline
[0,1]&1\\
[0,2]&16\\
[0,3]&68\\
[0,4]&953\\
[1,2]&14\\
[1,3]&20\\
[1,4]&68\\
[2,3]&14\\
[2,4]&16\\
[3,4]&1
\end{array}
\]
The counts sum to \(1171\). Moreover, the unique mask of type \([0,1]\) occurs at \((0,0)\), and the unique mask of type \([3,4]\) occurs at \((48,28)\).

Among the ten interval types in the table, the only pair that neither intersects nor is adjacent is
\[
[0,1]\quad\text{and}\quad[3,4]. \tag{4}
\]
Indeed, for intervals \([\ell,h]\) and \([\ell',h']\), intersection or adjacency is equivalent to
\[
\max(\ell,\ell')\le \min(h,h')+1,
\]
and direct inspection of the ten listed types gives (4).

### 3. Bounding the non-smooth \(3\)-adic contribution

By Legendre’s formula,
\[
\sum_{n=1}^{114}v_3(n)
=\left\lfloor\frac{114}{3}\right\rfloor+
 \left\lfloor\frac{114}{9}\right\rfloor+
 \left\lfloor\frac{114}{27}\right\rfloor+
 \left\lfloor\frac{114}{81}\right\rfloor
=38+12+4+1=55.
\]
Among the coloured numbers \(23,46,69,92\), only \(69\) contributes a factor \(3\), and it contributes exactly one. Hence the ordinary numbers have total \(v_3\)-contribution \(54\).

The smooth ordinary numbers with \(v_3(n)=b\) are counted by
\[
\begin{array}{c|ccccc}
b&0&1&2&3&4\\ \hline
\#\{2^a3^b\le114\}&7&6&4&3&1
\end{array}
\]
so their total \(3\)-adic contribution is
\[
0\cdot7+1\cdot6+2\cdot4+3\cdot3+4\cdot1=27.
\]
Therefore the non-smooth ordinary numbers together have total \(v_3\)-contribution
\[
54-27=27.
\]
For any selection of non-smooth ordinary numbers, its exponent sum \(b\) consequently satisfies
\[
0\le b\le27. \tag{5}
\]

### 4. The masks occurring for a fixed \(u\)

Fix \(u\) with \(23\nmid u\). Let \(\mathcal C_u\) be the finite set of residual smooth coordinates \((A,B)\) arising from representing subsets of \(23^e u\) for some \(e\). For \((A,B)\in\mathcal C_u\), let \(I(A,B)\subseteq\{0,1,2,3,4\}\) be the interval of bits set in \(M(A,B)\).

We claim
\[
E(u)=\bigcup_{(A,B)\in\mathcal C_u}I(A,B). \tag{6}
\]
Every representation supplies its residual coordinate and its exponent, proving one inclusion.

Conversely, fix a representation supplying \((A,B)\), and keep its selected non-smooth ordinary numbers unchanged. Let \(N\) be their product. By (1),
\[
2^A3^B N=u.
\]
If bit \(k\) is set in \(M(A,B)\), then by (3) there is a choice of smooth ordinary numbers and coloured numbers whose total smooth contribution is again \(2^A3^B\), using exactly \(k\) coloured numbers. Replacing only the smooth and coloured parts therefore gives a valid subset with product
\[
23^k2^A3^B N=23^k u.
\]
Thus \(k\in E(u)\), proving (6).

Now take two occurring coordinates \((A,B)\) and \((A',B')\), with non-smooth \(3\)-adic contributions \(b,b'\). By (2),
\[
B+b=v_3(u)=B'+b',
\]
so
\[
B'-B=b-b'.
\]
Using (5),
\[
|B'-B|\le27. \tag{7}
\]
The two exceptional coordinates \((0,0)\) and \((48,28)\) have \(B\)-coordinates differing by \(28\). Hence they cannot both belong to \(\mathcal C_u\).

By the mask certificate, the only way two occurring mask intervals could fail to intersect or be adjacent is if one were the unique \([0,1]\)-mask at \((0,0)\) and the other the unique \([3,4]\)-mask at \((48,28)\). Inequality (7) rules this out. Therefore every two intervals in the union (6) intersect or are adjacent.

Finally, a finite union of nonempty integer intervals is an interval if every two intersect or are adjacent. To see this, order the intervals by their left endpoints and adjoin them successively. If the current union is \([L,H]\), choose one of the previous intervals having right endpoint \(H\). Its compatibility with the next interval \([\ell,h]\), together with the ordering by left endpoints, gives \(\ell\le H+1\). Also \(\ell\ge L\). Hence
\[
[L,H]\cup[\ell,h]=[L,\max(H,h)],
\]
so no integer gap is introduced.

Thus \(E(u)\) is an interval of natural numbers. In particular, if \(a,c\in E(u)\) and \(a\le b\le c\), then \(b\in E(u)\). This is exactly ord-connectedness.

```json
{
  "protocol": "mathbench-proof-blueprint-v1",
  "final": "ordconnected_23_114",
  "lemmas": [
    {
      "id": "decomposition_23_114",
      "statement": "For any representing subset S of {1,...,114}, the exponent e is the number of selected multiples of 23, so 0 <= e <= 4. After removing 23^e, the product has the form 2^(A+a) 3^(B+b) W, where W is coprime to 6, (A,B) is the smooth contribution, and (a,b) is the non-smooth contribution.",
      "proof": "The only multiples of 23 in the range are 23,46,69,92, each with exactly one factor 23 because 23^2 > 114. Since 23 does not divide u, comparing v_23 shows that e is exactly the number of selected coloured numbers. Unique factorization writes every ordinary number as r*2^alpha*3^beta with r coprime to 6. Summing exponents over smooth ordinary numbers and coloured cofactors gives (A,B), while summing over non-smooth ordinary numbers gives (a,b); the remaining r factors multiply to W, coprime to 6.",
      "deps": [],
      "search_terms": ["Nat.factorization", "Nat.factorization_mul", "Finset.prod", "Finset.Icc"]
    },
    {
      "id": "smooth_mask_certificate",
      "statement": "For T={(a,b):2^a*3^b<=114}, the subset recurrence gives 1038 reachable smooth pairs. Using the exponent sets Q_k of products of k distinct cofactors from {1,2,3,4}, define bit k of M(A,B) by r+q=(A,B) with r reachable and q in Q_k. The 1171 nonzero masks are all bit intervals, with type counts [0,1]:1, [0,2]:16, [0,3]:68, [0,4]:953, [1,2]:14, [1,3]:20, [1,4]:68, [2,3]:14, [2,4]:16, [3,4]:1. The only [0,1] mask is at (0,0), the only [3,4] mask is at (48,28), and these are the only incompatible interval types.",
      "proof": "Process the 21 pairs of T by R <- R union (R+t), starting at {(0,0)}; induction on the processed pairs proves this enumerates every subset of smooth ordinary numbers. Then enumerate all 16 subsets C of {1,2,3,4} and set bit |C| at r+q_C for every reachable r. This covers every smooth-and-coloured choice exactly. Exact integer enumeration gives 1038 reachable pairs and 1171 nonzero masks. For every nonzero mask, comparing its least and greatest set bits with all intervening bits verifies that it is an interval; grouping by those endpoints gives the stated counts and the two unique extreme coordinates. Direct inspection of the ten types shows that only [0,1] and [3,4] fail max(l,l') <= min(h,h')+1.",
      "deps": [],
      "search_terms": ["Finset.powerset", "Finset.sum", "Nat.shiftLeft", "Finset.prod"]
    },
    {
      "id": "nonsmooth_v3_bound",
      "statement": "The non-smooth ordinary numbers in {1,...,114} have total v_3-contribution 27, so the non-smooth 3-adic contribution b of any selection lies between 0 and 27.",
      "proof": "Legendre's formula gives total v_3 contribution 38+12+4+1=55 for all integers through 114. The coloured numbers contribute 1 in total, leaving 54 for ordinary numbers. The 21 smooth ordinary numbers have v_3 multiplicities 7,6,4,3,1 at exponents 0,1,2,3,4, contributing 27. Thus the non-smooth ordinary numbers contribute 54-27=27, and any subset contribution is bounded by that total.",
      "deps": [],
      "search_terms": ["Nat.factorization", "Nat.floor", "Finset.Icc", "Finset.sum"]
    },
    {
      "id": "interval_union",
      "statement": "A finite union of nonempty integer intervals is an interval if every two of the intervals intersect or are adjacent.",
      "proof": "Order the intervals by left endpoint and adjoin them successively. If the current union is [L,H], choose a previous interval with right endpoint H. Compatibility with the next interval [l,h] and the left-endpoint ordering imply l <= H+1 and l >= L, so the enlarged union is [L,max(H,h)]. Induction gives an interval.",
      "deps": [],
      "search_terms": ["Set.OrdConnected", "Set.Icc", "OrdConnected"]
    },
    {
      "id": "mask_fiber_interval",
      "statement": "For every natural u not divisible by 23, the exponent set E(u) is an interval of natural numbers.",
      "proof": "For fixed u, E(u) is the union of the mask intervals at residual smooth coordinates occurring in representations. Every bit of such a mask is realizable by keeping the same non-smooth selection and replacing only the smooth and coloured selection, because the replacement has the same 2^A*3^B contribution. If two occurring coordinates are (A,B) and (A',B'), equality of v_3(u) gives B'-B=b-b', where 0 <= b,b' <= 27. Hence |B'-B| <= 27, so the exceptional coordinates (0,0) and (48,28) cannot both occur. The mask certificate therefore makes every two occurring mask intervals intersect or be adjacent, and the interval-union lemma makes E(u) an interval.",
      "deps": ["decomposition_23_114", "smooth_mask_certificate", "nonsmooth_v3_bound", "interval_union"],
      "search_terms": ["Set.OrdConnected", "Finset.prod", "Nat.not_dvd_iff_mod_eq_zero"]
    },
    {
      "id": "ordconnected_23_114",
      "statement": "For every natural u with 23 not dividing u, the set of exponents e represented by a subset S of {1,...,114} with product 23^e*u is ord-connected.",
      "proof": "The decomposition and mask-fiber lemmas show that E(u) is an interval of natural numbers. Therefore, if a and c lie in E(u) and a <= b <= c, then b also lies in E(u), which is precisely ord-connectedness.",
      "deps": ["mask_fiber_interval"],
      "search_terms": ["Set.OrdConnected", "Finset.prod", "Finset.Icc", "Nat.not_dvd_iff_mod_eq_zero"]
    }
  ]
}
```