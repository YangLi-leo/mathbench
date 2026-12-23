PROOF:

Let \(V_0,\ldots,V_8\) be the vertices in the stated order, and let \(E_i=V_iV_{i+1}\), with indices modulo \(9\). The edge vectors and squared lengths are
\[
(2,2),\ (-1,3),\ (-5,2),\ (-3,2),\ (4,-5),\ (-4,1),\ (-1,-5),\ (7,2),\ (1,-2),
\]
\[
(n_0,\ldots,n_8)=(8,10,29,13,41,17,26,53,5),\qquad L_i=\sqrt{n_i}.
\]
Put \(L=\sum_iL_i\). Parametrize \(E_i\) by
\[
P_i(x)=V_i+x(V_{i+1}-V_i),\qquad 0\le x\le1.
\]

### 1. Reduction to finitely many integrals

For \(i<j\), let \(D_{ij}\subseteq[0,1]^2\) be the set of \((x,y)\) for which \(P_i(x)P_j(y)\subseteq\mathcal P\), and define
\[
a_{ij}=\operatorname{area}(D_{ij}),\qquad
I_{ij}=\iint_{D_{ij}}\log|P_i(x)-P_j(y)|\,dx\,dy.
\]
Boundary degeneracies have two-dimensional measure zero.

Since arc length on \(E_i\) is \(L_i\,dx\), independence and the two possible orders of distinct edges give
\[
\boxed{\mathcal D:=L^2\Pr(A)
=202+2\sum_{i<j}\sqrt{n_in_j}\,a_{ij}}
\]
and
\[
\boxed{\mathcal N:=L^2\mathbb E[\mathbf1_A\log|PQ|]
=-303+\frac12\sum_i n_i\log n_i
+2\sum_{i<j}\sqrt{n_in_j}\,I_{ij}.}
\]
Here the same-edge calculation is
\[
\int_0^{L_i}\int_0^{L_i}\log|s-t|\,ds\,dt
=2\int_0^{L_i}(L_i-u)\log u\,du
=L_i^2\left(\log L_i-\frac32\right),
\]
and \(\sum_i n_i=202\). Thus the required conditional expectation is \(\mathcal N/\mathcal D\). Notice that \(\mathcal D\) and \(\mathcal N\) are \(L^2\) times the corresponding probability and expectation, not \(L^{-2}\) times them.

### 2. Exact visibility domains

For a generic pair \((x,y)\), the segment is contained in \(\mathcal P\) exactly when it has no proper transverse crossing with a polygon edge and its midpoint lies in \(\mathcal P\). A proper crossing forces the segment to leave the polygon. If there is no proper crossing, the open segment is connected and disjoint from \(\partial\mathcal P\), so it lies in one component of the complement of the boundary; the midpoint test identifies that component. Touching a vertex, overlapping an edge, or running along the boundary occurs only on finitely many collinearity curves or endpoint lines, hence on sets of two-dimensional measure zero.

Write
\[
A=V_i,\quad a=V_{i+1}-V_i,\quad B=V_j,\quad b=V_{j+1}-V_j.
\]
The condition that \(P_i(x),P_j(y),V_k\) be collinear is
\[
c_{00}+c_{10}x+c_{01}y+c_{11}xy=0,
\]
where
\[
(c_{00},c_{10},c_{01},c_{11})
=\bigl(\det(A-v,B-v),\det(a,B-v),\det(A-v,b),\det(a,b)\bigr),
\qquad v=V_k.
\]
The exact enumeration is finite:

1. For every \((i,j)\) and every vertex \(V_k\), form this collinearity curve together with \(x=0,1,y=0,1\).
2. Collect all critical abscissae: endpoints, poles of nonvertical graphs, vertical-graph abscissae, intersections of two graphs, and intersections of a graph with \(y=0\) or \(y=1\). Intersections of two graphs reduce to quadratic equations with rational coefficients, so all critical abscissae are real algebraic numbers and can be sorted exactly, for example by Sturm isolation.
3. On each intervening open slab the order of the graphs is fixed.
4. At a rational sample abscissa, compute all graph ordinates exactly and choose a rational sample point in each resulting \(y\)-interval.
5. Apply an exact segment-edge proper-crossing test and an exact rational point-in-polygon test at that sample point.

Visibility is constant on each cell, because any change would require crossing one of the collinearity curves. This covers the parameter square apart from cell boundaries of measure zero.

The full domains are
\[
D_{ij}=[0,1]^2
\quad\text{for}\quad
(0,1),(0,8),(1,2),(1,8),(3,4),(5,6),(5,7),(6,7),
\]
and the empty domains, up to null sets, are
\[
D_{ij}=\varnothing
\quad\text{for}\quad
\begin{gathered}
(0,7),(2,3),(2,5),(3,5),(3,6),(3,8),\\
(4,5),(4,6),(4,8),(5,8),(6,8),(7,8).
\end{gathered}
\]
For the sixteen partial domains, define
\[
\begin{aligned}
m_{02}(x)&=\frac{2x+7}{8-14x},&
m_{03}(x)&=\frac{1-16x}{2(5x-2)},&
m_{04}(x)&=\frac{26x-5}{3(6x-1)},\\
m_{05}(x)&=\frac{2(1-4x)}{10x-7},&
m_{06}(x)&=\frac{9(2x-1)}{8x+7},&
m_{14}(x)&=\frac{7x-3}{7x+10},\\
g(x)&=\frac{11x-3}{27-8x},&
h(x)&=\frac{3(5x+3)}{15-8x},&
m_{26}(x)&=\frac{3x+8}{19-27x},\\
m_{27}(x)&=\frac{30x-11}{24x-1},&
m_{37}(x)&=\frac{22x+19}{20x+23}.&&
\end{aligned}
\]
Then
\[
\begin{array}{c|l}
(i,j)&D_{ij}\\ \hline
(0,2)&\{x\ge1/16\}\ \cup\ \{0\le x\le1/16,\ 0\le y\le m_{02}(x)\}\\
(0,3)&\{x\ge5/26\}\ \cup\ \{1/16\le x\le5/26,\ 0\le y\le m_{03}(x)\}\\
(0,4)&\{x\ge1/4\}\ \cup\ \{5/26\le x\le1/4,\ 0\le y\le m_{04}(x)\}\\
(0,5)&\{x\ge1/2\}\ \cup\ \{1/4\le x\le1/2,\ 0\le y\le m_{05}(x)\}\\
(0,6)&\{1/2\le x\le1,\ 0\le y\le m_{06}(x)\}\\
(1,3)&\{0\le x\le3/7\}\\
(1,4)&\{0\le x\le3/7\}\ \cup\ \{3/7\le x\le1,\ m_{14}(x)\le y\le1\}\\
(1,5)&\{0\le x\le3/11\}\\
(1,6)&\{0\le x\le6/23,\ 0\le y\le h(x)\}\\
&\cup\{6/23\le x\le3/11\}\\
&\cup\{3/11\le x\le1,\ g(x)\le y\le1\}\\
(1,7)&\{6/23\le x\le1\}\\
(2,4)&\{4/17\le y\le1\}\\
(2,6)&\{0\le x\le11/30,\ m_{26}(x)\le y\le1\}\\
(2,7)&\{0\le x\le11/30\}\ \cup\ \{11/30\le x\le1,\ m_{27}(x)\le y\le1\}\\
(2,8)&\{0\le x\le7/8\}\\
(3,7)&\{m_{37}(x)\le y\le1\}\\
(4,7)&\{41/43\le y\le1\}.
\end{array}
\]
These \(8+12+16=36\) cases account for every unordered pair of distinct edges.

### 3. Areas

Integrating \(1\) over these domains gives
\[
\begin{array}{c|l}
(i,j)&a_{ij}\\ \hline
(0,2)&-\dfrac{57\log57}{98}+\dfrac{13}{14}+\dfrac{171\log2}{49}\\
(0,3)&-\dfrac{54\log2}{25}+\dfrac35+\dfrac{27\log26}{50}\\
(0,4)&-\dfrac{\log13}{27}+\dfrac{2\log2}{27}+\dfrac56\\
(0,5)&-\dfrac{18\log2}{25}+\dfrac3{10}+\dfrac{18\log3}{25}\\
(0,6)&-\dfrac{99\log15}{32}+\dfrac98+\dfrac{99\log11}{32}\\
(1,3)&3/7\\
(1,4)&-\dfrac{13\log13}{7}+\dfrac37+\dfrac{13\log17}{7}\\
(1,5)&3/11\\
(1,6)&\dfrac54+\dfrac{273}{64}\log\dfrac{209}{273}
+\dfrac{297}{64}\log\dfrac{115}{99}\\
(1,7)&17/23\\
(2,4)&13/17\\
(2,6)&-\dfrac{91\log190}{243}+\dfrac{11}{27}+\dfrac{91\log91}{243}\\
(2,7)&-\dfrac{13\log39}{32}+\dfrac5{24}+\dfrac{13\log115}{32}\\
(2,8)&7/8\\
(3,7)&-\dfrac{63\log69}{200}-\dfrac1{10}+\dfrac{63\log129}{200}\\
(4,7)&2/43.
\end{array}
\]
For example,
\[
a_{27}=1-\int_{11/30}^1\frac{30x-11}{24x-1}\,dx
=\frac5{24}+\frac{13}{32}\log\frac{115}{39}.
\]
Every entry follows from
\[
\int\frac{\alpha x+\beta}{\gamma x+\delta}\,dx
=\frac{\alpha}{\gamma}x+
\frac{\beta\gamma-\alpha\delta}{\gamma^2}\log|\gamma x+\delta|.
\]

### 4. Exact logarithmic integrals

All distinct edge-direction vectors are nonparallel, as is checked by their pairwise determinants. For nonparallel edges put
\[
r(x,y)=P_i(x)-P_j(y),\qquad
M=(a,-b)=
\begin{pmatrix}a_x&-b_x\\a_y&-b_y\end{pmatrix},
\qquad J=\det M,
\]
and
\[
H=\operatorname{adj}(M)r.
\]
Thus, explicitly,
\[
\boxed{H_x=-b_y r_x+b_xr_y,\qquad H_y=-a_y r_x+a_xr_y.}
\]
This is the \(H\) used throughout. If a CAS orders the columns as \((b,a)\), it obtains \(H'=-H\) and \(J'=-J\), so \(H'/J'=H/J\). Also, replacing \(H\) by \(H+(g_y,-g_x)\) changes \(H_x\,dy-H_y\,dx\) by \(dg\), whose integral over each closed boundary component is zero.

For \(R=|r|\), the function \(f(R)=\frac12\log R-\frac14\) satisfies
\[
\nabla_r\cdot(rf(R))=2f(R)+Rf'(R)=\log R.
\]
The chain rule gives
\[
\nabla_{x,y}\cdot(M^{-1}r f(|r|))=\log|r|.
\]
Green’s theorem therefore yields
\[
\boxed{
I_{ij}=\frac1{4J}\oint_{\partial D_{ij}}
\bigl(\log(r_x^2+r_y^2)-1\bigr)(H_x\,dy-H_y\,dx).
}
\tag{1}
\]
On a graph \(y=m(x)\), the one-form is
\[
(H_xm'(x)-H_y(x,m(x)))\,dx,
\]
and on a vertical line \(x=c\), it is \(H_x(c,y)\,dy\). Hence every term in (1) is a rational function times the logarithm of a quadratic rational function, plus a rational integral.

These integrals are evaluated exactly by factoring the quadratic over \(\mathbb Q\) or \(\mathbb Q(i)\), taking partial fractions of the rational multiplier, and using
\[
\int\frac{\log(t-c)}{t-d}\,dt
=\frac12\log^2(t-d)
+\operatorname{Li}_2\!\left(\frac{c-d}{t-d}\right)
\qquad(c\ne d),
\]
with coincident case \(\frac12\log^2(t-d)\). For higher poles,
\[
\int\frac{\log(t-c)}{(t-d)^n}\,dt
=-\frac{\log(t-c)}{(n-1)(t-d)^{n-1}}
+\frac1{n-1}\int\frac{dt}{(t-d)^{n-1}(t-c)}.
\]
The last integral is rational. A positive quadratic factor \(A((t-h)^2+s^2)\) is handled using conjugate roots and real parts. Principal branches are used; all poles lie outside the open integration intervals.

#### Adjacent edges

For adjacent edges, let \(U,V\) be the vectors from the common vertex to the other two endpoints. The difference vector is \(r=xU-yV\), so its image is the parallelogram with vertices \(0,U,-V,U-V\), not \(0,U,V,U+V\). Applying the divergence identity in the \(r\)-plane to this parallelogram gives
\[
\boxed{
I_{ij}=\frac12\left(
\int_0^1\log|U-tV|\,dt+
\int_0^1\log|V-tU|\,dt-1
\right).
}
\tag{2}
\]
The minus signs in (2) are essential.

If \(Q(t)=At^2-2Bt+C\), where \(A=|V|^2\), \(B=U\cdot V\), \(C=|U|^2\), and \(\Delta=\sqrt{4AC-4B^2}\), then
\[
\int\log Q(t)\,dt
=\left(t-\frac BA\right)\log Q(t)-2t
+\frac{\Delta}{A}\atan\!\left(\frac{2At-2B}{\Delta}\right).
\]
Using this antiderivative in (2) gives
\[
\begin{array}{c|c|l}
(i,j)&(U,V)&I_{ij}\\ \hline
(0,1)&((-2,-2),(-1,3))&
-\frac32-\frac{\log5}{2}-\frac9{10}\atan\frac12+\frac3{10}\log2
+\frac25\atan\frac74+\frac12\atan\frac32+\frac7{20}\log13+\frac38\log65\\[1mm]
(0,8)&((-1,2),(2,2))&
-\frac32+\frac{\log5}{16}+\frac35\atan\frac12
+\frac{3\pi}{32}+\frac{39}{40}\atan\frac13+\frac38\log3+\frac3{10}\log6\\[1mm]
(1,2)&((1,-3),(-5,2))&
-\frac32-\frac{11\log29}{40}-\frac{507}{580}\atan\frac{11}{13}
-\frac{11\log10}{116}+\frac{13}{58}\atan\frac{40}{13}
+\frac{13}{20}\atan\frac{21}{13}+\frac{1009\log61}{1160}\\[1mm]
(3,4)&((3,-2),(4,-5))&
-\frac32-\frac7{26}\atan\frac97-\frac{61\log10}{1066}
+\frac7{82}\atan\frac{19}{7}+\frac{11\log13}{82}
+\frac{189}{533}\atan\frac{22}{7}+\frac{11\log41}{26}\\[1mm]
(5,6)&((4,-1),(-1,-5))&
-\frac32+\frac{\log17}{104}+\frac{\log26}{68}
+\frac{903}{884}\atan\frac1{21}+\frac{21}{52}\atan\frac{25}{21}
+\frac{21}{34}\atan\frac{16}{21}+\frac{841\log41}{1768}\\[1mm]
(6,7)&((1,5),(7,2))&
-\frac32+\frac{33}{52}\atan\frac3{11}+\frac{33}{106}\atan\frac{12}{11}
+\frac{17\log26}{212}+\frac{2607}{2756}\atan\frac{17}{33}
+\frac{17\log53}{104}+\frac{1413\log45}{5512}.
\end{array}
\]
For the two full nonadjacent squares, direct application of (1) gives
\[
\begin{aligned}
I_{1,8}={}&-\frac32-\frac{16}{5}\atan\frac74-\frac{49}{10}\atan\frac47
-\frac58\log13-\frac9{20}\log3-\frac25\atan\frac12-\frac15\log2\\
&+\frac9{20}\atan\frac13+\frac{81}{20}\atan\frac79
+\frac{23}{20}\log26+\frac{49}{10}\atan\frac97,
\end{aligned}
\]
and
\[
\begin{aligned}
I_{5,7}={}&-\frac32-\frac{54}{265}\atan\frac{43}{18}
-\frac{54}{265}\atan\frac59-\frac6{85}\atan\frac92
+\frac6{901}\log2+\frac{147}{170}\atan\frac1{21}
+\frac6{85}\atan\frac53\\
&+\frac{155}{1802}\log41+\frac{363}{530}\atan\frac{17}{33}
+\frac{147}{170}\atan\frac{16}{21}
+\frac{363}{530}\atan\frac{12}{11}
+\frac{355}{1802}\log26+\frac{387}{1802}\log45.
\end{aligned}
\]

#### The partial domains

For every remaining nonzero \(I_{ij}\), formula (1) is applied to the explicitly listed boundary of \(D_{ij}\). Each boundary consists of horizontal segments, vertical segments, and graphs from the table. Substituting these graphs into (1), factoring the resulting quadratics, and applying the displayed antiderivatives gives a finite expression in rational numbers, logarithms, arctangents, and dilogarithms.

As a check on the most extensive endpoint evaluation, for \((i,j)=(2,7)\),
\[
r=(9-5x-7y,\ 5+2x-2y),\qquad
H=(24x+17,\ 24y-43),\qquad J=24.
\]
Let \(c=11/30\), \(y_1=19/23\), and
\[
q_b=29x^2-70x+106,\quad q_t=29x^2-8x+13,\quad
q_\ell=53y^2-146y+106,\quad q_r=53y^2-84y+65.
\]
If \(G\) denotes the graph contribution, equation (1) gives
\[
96I_{2,7}
=43\int_0^c(\log q_b-1)\,dx
-19\int_0^1(\log q_t-1)\,dx
-17\int_0^1(\log q_\ell-1)\,dy
+41\int_{y_1}^1(\log q_r-1)\,dy+G.
\tag{3}
\]
On the graph \(y=m_{27}(x)\),
\[
|r|^2=\frac{(24x+17)^2(29x^2-36x+17)}{(24x-1)^2},
\qquad
H_xm_{27}'-H_y=\frac{13(24x+17)^2}{(24x-1)^2}.
\]
With \(u=24x-1\), the endpoints become \(39/5\) and \(23\), and
\[
Q(u)=29u^2-806u+8957.
\]
Consequently,
\[
G=\frac{13}{24}\int_{39/5}^{23}
\left(1+\frac{36}{u}+\frac{324}{u^2}\right)F(u)\,du,
\]
where
\[
F(u)=2\log(u+18)+\log Q(u)-\log576-2\log u-1.
\]
Let \(z=(29u-403)/312\). Antiderivatives of \(F(u)\), \(F(u)/u\), and \(F(u)/u^2\) are respectively
\[
\begin{aligned}
A_0={}&2(u+18)\log(u+18)+u\log Q(u)-2u\log u
-\frac{403}{29}\log\frac{Q(u)}{29}\\
&+\frac{624}{29}\atan z-(\log576+3)u-36,\\[1mm]
A_1={}&(\log29-\log576-1)\log u+\log^2u
+2\Re\operatorname{Li}_2\!\left(\frac{403+312i}{29u}\right)
+2\operatorname{Li}_2\!\left(-\frac{18}{u}\right),\\[1mm]
A_2={}&-\frac{F(u)}u+\frac19(\log u-\log(u+18))
-\frac{62}{689}\log u+\frac{31}{689}\log Q(u)
+\frac{48}{689}\atan z+\frac2u.
\end{aligned}
\]
Direct differentiation verifies \(A_0'=F\), \(A_1'=F/u\), and \(A_2'=F/u^2\). Thus
\[
G=\frac{13}{24}\left[A_0+36A_1+324A_2\right]_{39/5}^{23}.
\]
For the four elementary integrals, define
\[
J(A,B,C;p,q)=
\left[
\left(x+\frac{B}{2A}\right)\log(Ax^2+Bx+C)-2x
+\frac{\sqrt{4AC-B^2}}A
\atan\!\left(\frac{2Ax+B}{\sqrt{4AC-B^2}}\right)
\right]_p^q.
\]
All four discriminants are negative, so the real formula applies. Then
\[
\begin{aligned}
S={}&43\bigl(J(29,-70,106;0,c)-c\bigr)
-19\bigl(J(29,-8,13;0,1)-1\bigr)\\
&-17\bigl(J(53,-146,106;0,1)-1\bigr)
+41\bigl(J(53,-84,65;y_1,1)-(1-y_1)\bigr)\\
&+\frac{13}{24}\left[A_0+36A_1+324A_2\right]_{39/5}^{23},
\end{aligned}
\]
and \(I_{2,7}=S/96\). Therefore its numerator contribution is
\[
2\sqrt{n_2n_7}\,I_{2,7}=\frac{\sqrt{1537}}{48}S.
\]
Expanding these endpoint evaluations gives exactly the corresponding bracketed multiplier in the final expression.

For each other partial row, the same finite procedure applies: traverse the listed boundary counterclockwise, split it into its horizontal, vertical, and graph pieces, substitute into (1), factor the resulting quadratics over \(\mathbb Q(i)\), take partial fractions, and use the displayed antiderivatives. The domain table specifies every boundary segment, so this covers all sixteen partial cases. All operations are rational arithmetic, exact factorization, and the stated antiderivatives; no numerical quadrature or fitting is used.

### 5. Integrability, assembly, and check

All improper integrals are justified by excision. Near a shared endpoint, with local edge coordinates \(s,t\), the distance is comparable to \(s+t\), so the logarithmic singularity is integrable. Away from shared endpoints the distance is bounded below. The boundary terms in the excision vanish because \(R\log R\to0\). Thus Green’s theorem, Fubini’s theorem, and the displayed limiting arguments apply.

The denominator is
\[
\mathcal D
=202+2\sum_{i<j}\sqrt{n_in_j}\,a_{ij},
\]
with \(a_{ij}=1\) for full domains, \(a_{ij}=0\) for empty domains, and the exact area table above for partial domains. The numerator is
\[
\mathcal N
=-303+\frac12\sum_i n_i\log n_i
+2\sum_{i<j}\sqrt{n_in_j}\,I_{ij}.
\]
The distinct-edge terms in the final expression are in lexicographic order of the nonzero pairs. As checks only, exact substitution gives
\[
\mathcal D=854.0329531022206477079246985013866\ldots,
\]
\[
\mathcal N=1001.5415298630402858326601813248553\ldots,
\]
and hence
\[
\frac{\mathcal N}{\mathcal D}
=1.1727200059728422297096947353038953\ldots.
\]
Since the same-edge terms alone contribute \(202>0\) to \(\mathcal D\), the conditioning event has positive probability.

FINAL ANSWER: (-303 + 5*log(5)/2 + 12*log(2) + 5*log(10) + 13*log(13)/2 + 17*log(17)/2 + 13*log(26) + 29*log(29)/2 + 41*log(41)/2 + 53*log(53)/2 + 8*sqrt(5)*(-3/2 - log(5)/2 - 9*atan(1/2)/10 + 3*log(2)/10 + 2*atan(7/4)/5 + atan(3/2)/2 + 7*log(13)/20 + 3*log(65)/8) + 4*sqrt(58)*(-57*log(112)**2/196 - 57*log(57)**2/196 - 16939*log(2)/3136 - 57*log(2)*log(7)/28 - 171*log(2)*log(57)/196 - 2629*log(57)/5684 - 39/28 - 30399*log(7)/45472 - 50917*log(3)/45472 + 57*polylog(2, -19/8)/98 - 103*log(61)/464 - 3961*log(10)/12992 - 135*log(1856)/1624 - 361*atan(3)/812 - 3*log(13)/14 - 2*atan(3/2)/7 - 135*log(26)/1624 - 169*atan(40/13)/812 - 729*atan(5/27)/812 - 3*log(153)/112 - 57*re(polylog(2, 12/19 + 28*I/19))/98 + 57*re(polylog(2, 9/16 + 21*I/16))/98 + 9*atan(1/3)/56 + 2*atan(1/2)/7 + 169*atan(11/13)/812 + 121*atan(1/11)/56 + 135*log(29)/1624 + 27*log(5)/112 + 285*log(112)/2842 + 2*atan(1/4) + 361*atan(4)/812 + 729*atan(9/8)/812 + 475*log(17)/1624 - 57*polylog(2, -8/3)/98 + 57*log(7)**2/196 + 285*log(2)**2/98 + 891*log(14)/1568 + 31*log(2057)/112 + 171*log(2)*log(112)/196 + 32*log(209)/49 + 6561*log(3645)/12992 + 57*log(57)*log(112)/98) + 4*sqrt(26)*(-81*log(3)*log(80)/50 - 27*log(130)**2/100 - 29*log(65)/20 - 72*log(52)/65 - 31*log(2057)/80 - 3*log(99)/5 - 81*log(2)*log(80)/100 - 37*log(13)/52 - log(21760)/8 - 9*log(3)/10 + 27*polylog(2, -8/3)/50 - 171*log(17)/520 - 27*log(80)/130 - 9/10 - 27*log(26)/100 - 14*atan(1/4)/5 - 81*atan(4)/260 - 21*log(10)/130 - 121*atan(1/11)/40 - 3*log(765)/80 + 27*re(polylog(2, 4/9 + 20*I/9))/50 - 9*atan(41/3)/260 + 9*atan(28/3)/260 + 5*log(61)/208 + 3*log(153)/80 + 3*log(1352)/80 + 81*atan(13)/260 + 247*atan(1/13)/40 - 27*re(polylog(2, 13/18 + 65*I/18))/50 + 32*atan(1/8)/5 - 27*polylog(2, -13/3)/50 + 81*log(2)*log(130)/100 + 36*log(170)/65 + 2*log(2720)/5 + 21*log(72)/20 + 35481*log(2)/5200 + 27*log(80)**2/100 + 81*log(3)*log(130)/50 + 1031*log(130)/520) + 4*sqrt(82)*(-5/4 - 209*log(29)/656 - 2*log(65)/9 - 31*log(13)/108 - 5*log(21760)/72 - 559*log(39)/4428 - 49*atan(3/7)/72 + re(polylog(2, 13/4 + 117*I/4))/27 - 289*atan(30/17)/1476 - 59*log(170)/1476 - 17*log(6)/162 - 11653*log(2)/53136 - log(2)*log(39)/18 - log(765)/48 - log(12)**2/54 + polylog(2, -13/3)/27 - log(3)/72 - pi/738 + atan(13)/369 + 7*log(7)/648 - polylog(2, -4/3)/27 + log(2)*log(12)/18 - re(polylog(2, 1 + 9*I))/27 + log(1352)/48 + 313*log(12)/4428 + log(39)**2/54 + 289*atan(71/17)/1476 + 247*atan(1/13)/72 + 59*log(52)/738 + 32*atan(1/8)/9 + 35*log(117)/324 + 2*log(2720)/9 + 2519*log(130)/2952) + 4*sqrt(34)*(-18*log(3)*log(20)/25 - 27*log(2)*log(20)/50 - 27*atan(1/3)/8 - 9*log(80)/40 - 45*log(29)/272 - 49*atan(3/7)/40 - 9*log(5)**2/50 - 9/20 + 9*polylog(2, -4/3)/25 - 99*log(20)/850 - 573*log(3)/3400 - 3*log(7)/40 - 21*log(10)/340 - 9*atan(3)/85 - 3*log(21)/100 - 9*atan(13)/340 + 9*atan(22/3)/340 + 9*re(polylog(2, 1 + 5*I/3))/25 + 537*log(5)/6800 + 9*pi/170 + 27*log(2)/100 - 9*re(polylog(2, 9/4 + 15*I/4))/25 + 27*log(2)*log(5)/50 - 9*polylog(2, -3)/25 + 27*log(2)*log(3)/25 + 18*log(3)**2/25 + 3*log(45)/10 + 9*log(20)**2/50 + 18*atan(1/2)/5 + 291*log(90)/680) + 8*sqrt(13)*(-99*log(15)**2/64 - 3267*log(11)/832 - 297*log(2)*log(11)/64 + 99*polylog(2, -3)/32 - 1089*atan(3)/416 - 9*log(1152)/26 - 471*log(5)/320 - 99*re(polylog(2, 3/5 + 2*I/5))/32 - 27/16 - 609*log(10)/832 - 135*atan(1/3)/32 - 9*log(80)/32 - 9*log(13)/26 - 447*log(3)/1040 + 861*log(2)/4160 + 72*atan(1/8)/13 + 72*atan(1/5)/13 + 243*pi/416 + 9*log(325)/26 + 9*atan(1/2)/2 + 3543*log(15)/4160 + 99*re(polylog(2, 9/11 + 6*I/11))/32 + 75*log(45)/104 + 3*log(90)/4 - 99*polylog(2, -11/5)/32 + 123*log(6)/40 + 57*log(48)/40 + 297*log(2)*log(15)/64 + 99*log(11)**2/64) + 4*sqrt(10)*(-3/2 + log(5)/16 + 3*atan(1/2)/5 + 3*pi/32 + 39*atan(1/3)/40 + 3*log(3)/8 + 3*log(6)/10) + 2*sqrt(290)*(-3/2 - 11*log(29)/40 - 507*atan(11/13)/580 - 11*log(10)/116 + 13*atan(40/13)/58 + 13*atan(21/13)/20 + 1009*log(61)/1160) + 2*sqrt(130)*(-15*log(520)/7 - 39*log(490)/40 - 627*log(61)/520 - 33*atan(9/7)/20 - 169*atan(21/13)/140 - 9/14 - 9*atan(28/3)/182 + 9*atan(41/3)/182 + 3*log(130)/28 + 15*log(5200)/49 + 627*log(10)/520 + 20*atan(3/2)/7 + 57*log(7)/14 + 119799*log(13)/25480) + 2*sqrt(410)*(-15*log(520)/7 - 13*log(7)*log(17)/7 - 312*log(11849)/287 - 13*log(13)**2/14 - 39*log(490)/40 - 13*log(10)*log(13)/14 - 151449*log(17)/80360 - 1053*log(130)/1148 - 427*log(29)/410 - 13*re(polylog(2, 19/10 + 7*I/10))/7 - 81*log(20)/98 - 169*atan(11/13)/70 - 33*atan(9/7)/20 - 11*log(70)/41 + 13*polylog(2, -7/17)/7 - 289*atan(71/17)/574 - 9/14 - 288*atan(11/24)/287 - 105*log(290)/1394 - 7*atan(7/9)/82 + 7*atan(13/11)/82 + 169*atan(1/13)/140 - 13*polylog(2, -7/13)/7 + 3*log(5200)/28 + 865*atan(30/17)/574 + 13*re(polylog(2, 247/170 + 91*I/170))/7 + 33023*log(10)/27880 + 20*atan(3/2)/7 + 1573*log(24)/1666 + 312*log(41)/287 + 13*log(10)*log(17)/14 + 13*log(17)**2/14 + 57*log(7)/14 + 13*log(7)*log(13)/7 + 3763*log(16704)/2788 + 12533*log(13)/1960) + 2*sqrt(170)*(-54*log(4896)/55 - 13*log(1210)/40 - 281*log(29)/680 - 37*atan(7/11)/20 - 169*atan(11/13)/220 - 9/22 - 3*log(11)/22 - 9*atan(22/3)/374 + 9*atan(13)/374 + 117*log(90)/748 + 13*log(10)/40 + 18*log(9792)/121 + 144*atan(3/4)/55 + 1183*log(2873)/4840 + 108*log(3)/55 + 54*log(605)/55) + 4*sqrt(65)*(-297*log(297)**2/128 - 273*log(273)**2/128 - 297*log(184)**2/128 - 273*log(88)**2/128 - 297*log(10)*log(297)/128 - 273*log(10)*log(273)/128 - 891*log(2)*log(15)/64 - 819*log(2)*log(19)/64 - 873*log(23)/128 - 855*log(2)*log(10)/64 - 27*log(605)/20 - 561*log(230)/416 - 4127*log(19)/1664 - 81*log(6)/20 + 297*polylog(2, -11/5)/64 - 297*re(polylog(2, 161/165 + 92*I/165))/64 - 15*log(63)/16 + 273*polylog(2, -21/19)/64 - 143*log(2873)/320 - 199413*log(2)/39520 - 273*re(polylog(2, 11/15 + 44*I/105))/64 - 1089*atan(3)/416 - 5*log(4693)/13 - 2*log(2645)/5 - 51*log(53)/65 - 549*log(88)/832 - 50*atan(17/20)/13 - 9*log(1152)/26 - 129*log(11)/128 - 18*atan(3/4)/5 - 3*log(54272)/16 - 15/8 - 489*log(297)/1664 - 1543*log(5)/1520 - 441*atan(13)/416 - 4419*log(15)/8320 - 21*log(170)/76 - log(106)/4 - 3*log(9792)/32 - 27*log(4293)/320 - 93*log(3)/260 - 5*log(13)/416 + 169*atan(1/13)/160 + 81*atan(1/3)/160 + 21*log(110)/416 + 943*atan(1/23)/160 + 72*atan(1/8)/13 + 27*log(5290)/320 + 5831*log(10)/15808 + 441*atan(11/7)/416 + 72*atan(1/5)/13 + 32*atan(3/16)/5 + 73*log(27200)/608 + 143*log(17)/320 + 9*log(45)/26 + 407*atan(7/11)/160 + 50*atan(9/19)/13 + 9*log(325)/26 - 273*polylog(2, -11/13)/64 + 143*log(1210)/320 + 5*log(13600)/13 + 1089*atan(23)/416 + 297*re(polylog(2, 21/25 + 12*I/25))/64 + 2*log(27136)/5 + 273*re(polylog(2, 91/95 + 52*I/95))/64 + 561*log(530)/832 + 9*log(48)/5 - 297*polylog(2, -23/9)/64 + 27*log(4896)/20 + 2175*log(184)/832 + 273*log(10)*log(19)/128 + 297*log(10)*log(15)/128 + 4647*log(273)/1664 + 297*log(15)**2/128 + 273*log(19)**2/128 + 2565*log(2)**2/64 + 273*log(10)*log(88)/128 + 39*log(132)/8 + 297*log(10)*log(184)/128 + 273*log(88)*log(273)/64 + 297*log(184)*log(297)/64) + 2*sqrt(530)*(-51/46 - 16*log(2645)/115 - 48*log(54272)/529 - 293*log(13)/2120 - 81*atan(7/9)/460 - 289*atan(20/17)/2438 - 27*log(10)/920 - 81*log(4293)/21160 + 41*atan(1/23)/20 + 289*atan(73/17)/2438 + 1241*log(2)/4876 + 16*log(5)/115 + 27*log(5290)/920 + 3*log(23)/23 + 256*atan(3/16)/115 + 2813*log(53)/24380 + 16*log(27136)/115 + 8*log(106)/23) + 10*sqrt(2)*(-16*atan(7/4)/5 - 49*atan(4/7)/10 - 5*log(13)/8 - 3/2 - 9*log(3)/20 - 2*atan(1/2)/5 - log(2)/5 + 9*atan(1/3)/20 + 81*atan(7/9)/20 + 23*log(26)/20 + 49*atan(9/7)/10) + 2*sqrt(1189)*(-547*log(11849)/1394 - 39/34 - 735*log(1421)/23698 - 288*atan(11/24)/697 - 49*atan(19/7)/1394 + 59*log(10)/2378 + 169*atan(11/13)/986 + 169*atan(18/13)/986 + 31*atan(30/17)/82 + 5725*log(17)/40426 + 547*log(41)/1394 + 4320*log(16704)/11849) + 2*sqrt(754)*(-91*log(91)*log(270)/243 - 593*log(75809)/1566 - 91*log(29)*log(270)/486 - 516125*log(29)/773604 - 91*log(3)**2/54 - 91*log(19)*log(29)/486 - 91*log(19)**2/486 - 80*log(27200)/513 - 383*log(301)/1458 - 175*log(1189)/936 - 685*log(13)/1404 - 40*log(13600)/351 - 1631*log(270)/12636 - 11*log(30)/54 - 11/18 + 91*polylog(2, -30/13)/243 - 280*atan(17/30)/261 - 400*atan(9/19)/351 - 49*atan(30/17)/156 - 13*log(17)/174 - 169*atan(18/13)/1566 + 91*re(polylog(2, 50/203 + 270*I/203))/243 - 91*re(polylog(2, 65/551 + 351*I/551))/243 + 520*log(40)/13851 + 49*atan(13/18)/156 - 91*polylog(2, -21/19)/243 + 1631*log(3)/4212 + 91*log(10)/486 + 40*log(53)/351 + 147*log(493)/1976 + 13*log(6929)/174 + 400*atan(17/20)/351 + 1849*atan(35/43)/1566 + 7753*log(91)/37908 + 40*log(4693)/351 + 12605*log(19)/37908 + 91*log(3)*log(29)/162 + 175*log(870)/468 + 91*log(29)*log(91)/486 + 91*log(3)*log(19)/81 + 91*log(91)**2/486 + 2665*log(106)/3132 + 1271*log(26100)/3132 + 91*log(270)**2/486) + sqrt(1537)/48*(-31433*log(75809)/870 - 39*log(23)*log(24) - 39*log(39)**2/2 - 39*log(29)*log(39)/2 - 39*log(5)*log(24) - 15941*log(24)/345 - 22003*log(39)/1060 - 14431*log(23)/636 - 731*log(5)/20 - 159288*atan(17/30)/1537 - 39*log(5)**2/2 - 5239*log(725)/696 - 30 - 39*re(polylog(2, 155/87 + 40*I/29)) - 12096*log(34)/1537 + 39*polylog(2, -18/23) - 722*atan(25/19)/29 - 578*atan(73/17)/53 - 1681*log(16810)/1219 - 722*atan(4/19)/29 - 3362*atan(1/23)/53 + 578*atan(20/17)/53 + 5832*log(13)/1537 + 3362*atan(11/41)/53 + 36706*atan(11/13)/1537 + 39*re(polylog(2, 403/667 + 312*I/667)) + 5239*log(29)/696 + 2665*log(41)/276 + 183713*log(5760)/35351 - 39*polylog(2, -30/13) + 3698*atan(35/43)/29 + 39*log(5)*log(29)/2 + 43776*log(106)/1537 + 731*log(129)/20 + 39*log(23)**2/2 + 39*log(23)*log(29)/2 + 825649*log(110864)/46110 + 39*log(5)*log(39) + 31433*log(30)/435 + 39*log(24)*log(39)) + 2*sqrt(145)*(-3249*log(1805)/7424 - 211*log(1856)/928 - 21/16 - 21*log(2)/16 - 149*log(13)/580 - 49*atan(4/7)/80 - 729*atan(5/27)/464 - 361*atan(4/19)/464 + 49*atan(9/7)/80 + 23*atan(9/8)/29 + 211*log(29)/928 + 36*log(26)/145 + 6561*log(3645)/7424) + 2*sqrt(533)*(-3/2 - 7*atan(9/7)/26 - 61*log(10)/1066 + 7*atan(19/7)/82 + 11*log(13)/82 + 189*atan(22/7)/533 + 11*log(41)/26) + 2*sqrt(689)*(-305*log(97997)/848 - 63*log(20)*log(43)/200 - 10205*log(152561)/36464 - 27087*log(23)/42400 - 63*log(23)**2/400 - 63*log(13)*log(23)/400 - 3721*atan(18/43)/2120 - 1681*atan(11/41)/2120 - 81*atan(32/9)/520 - 197*log(53)/4240 - 63*log(10)/1040 + 63*polylog(2, -18/43)/200 - 63*re(polylog(2, 119/299 + 140*I/299))/200 - 49*atan(9/7)/520 - 567*log(13)/19780 - 833*log(41)/47840 - 81*atan(7/22)/530 - 81*log(130)/24380 + 1681*atan(1/23)/2120 + 63*re(polylog(2, 119/559 + 140*I/559))/200 + 81*atan(7/9)/530 + 49*atan(22/7)/520 + 3/20 + 1681*log(16810)/97520 + 81*atan(19/9)/520 + 729*log(533)/22790 + 40*log(34)/689 - 63*polylog(2, -18/23)/200 + 931*log(61)/6880 + 347*log(85)/2756 + 3721*atan(28/61)/2120 + 63*log(13)*log(43)/400 + 63*log(43)**2/400 + 63*log(20)*log(23)/200 + 42987*log(43)/42400 + 861*log(28037)/2120) + 2*sqrt(2173)*(-33489*log(152561)/195994 - 751*log(97997)/9116 - 79*atan(18/43)/106 - 3/43 - 162*log(2)/2173 - 162*atan(5/9)/2279 - 2*atan(9)/1763 + 2*atan(59/2)/1763 + 1458*log(13284)/97997 + 751*log(53)/9116 + 3721*atan(28/61)/4558 + 887*log(85)/4346 + 41*log(43)/86) + 2*sqrt(442)*(-3/2 + log(17)/104 + log(26)/68 + 903*atan(1/21)/884 + 21*atan(25/21)/52 + 21*atan(16/21)/34 + 841*log(41)/1768) + 2*sqrt(901)*(-3/2 - 54*atan(43/18)/265 - 54*atan(5/9)/265 - 6*atan(9/2)/85 + 6*log(2)/901 + 147*atan(1/21)/170 + 6*atan(5/3)/85 + 155*log(41)/1802 + 363*atan(17/33)/530 + 147*atan(16/21)/170 + 363*atan(12/11)/530 + 355*log(26)/1802 + 387*log(45)/1802) + 2*sqrt(1378)*(-3/2 + 33*atan(3/11)/52 + 33*atan(12/11)/106 + 17*log(26)/212 + 2607*atan(17/33)/2756 + 17*log(53)/104 + 1413*log(45)/5512))/(4*sqrt(2173)/43 + 8*sqrt(13)*(-99*log(15)/32 + 9/8 + 99*log(11)/32) + 2*sqrt(689)*(-63*log(69)/200 - 1/10 + 63*log(129)/200) + 6*sqrt(170)/11 + 2*sqrt(754)*(-91*log(190)/243 + 11/27 + 91*log(91)/243) + 6*sqrt(130)/7 + 4*sqrt(10) + 4*sqrt(34)*(-18*log(2)/25 + 3/10 + 18*log(3)/25) + 10*sqrt(2) + 4*sqrt(26)*(-54*log(2)/25 + 3/5 + 27*log(26)/50) + 8*sqrt(5) + 7*sqrt(145)/4 + 4*sqrt(65)*(-273*log(273)/64 - 297*log(99)/64 + 5/4 + 297*log(115)/64 + 273*log(209)/64) + 4*sqrt(82)*(-log(13)/27 + 2*log(2)/27 + 5/6) + 4*sqrt(58)*(-57*log(57)/98 + 13/14 + 171*log(2)/49) + 34*sqrt(530)/23 + 2*sqrt(290) + 2*sqrt(410)*(-13*log(13)/7 + 3/7 + 13*log(17)/7) + 2*sqrt(442) + 2*sqrt(533) + 2*sqrt(1537)*(-13*log(39)/32 + 5/24 + 13*log(115)/32) + 26*sqrt(1189)/17 + 2*sqrt(901) + 2*sqrt(1378) + 202)