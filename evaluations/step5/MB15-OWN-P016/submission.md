PROOF:

Let
\[
D(a,b)=a^2+ab+b^2.
\]
By the law of cosines, the third side satisfies
\[
c^2=a^2+b^2-2ab\cos120^\circ=D(a,b),
\]
so one recorded number is
\[
\left(\frac ab\right)^{1/\sqrt c}
=\exp X_{a,b},
\qquad
X_{a,b}=\frac{\log(a/b)}{D(a,b)^{1/4}}.
\]
Write
\[
\mu_n=\mathbb E[\exp X_{a,b}],
\]
where \(a,b\) are independent and uniform on \(\{1,\dots,n\}\). Independence of the \(n\) repetitions gives
\[
\mathbb E[S_n]=\mu_n^n.
\]
Swapping \(a\) and \(b\) negates \(X_{a,b}\), hence \(\mathbb E[X_{a,b}]=0\) and
\[
\mu_n=\mathbb E[\cosh X_{a,b}]\ge 1.
\]

### 1. Asymptotics of \(\mu_n\)

Define
\[
U_n(a,b)=\frac{n^{1/2}\log(a/b)}{D(a,b)^{1/4}},
\]
so that \(X_{a,b}=n^{-1/2}U_n(a,b)\).

For \(a\ne b\), put \(m=\max(a,b)\), \(\ell=\min(a,b)\), and \(t=\ell/m\). There are two ordered pairs for each \((m,\ell)\), and
\[
U_n^2=\frac{n\log^2(m/\ell)}{m\sqrt{1+t+t^2}},
\qquad
U_n^4\le \frac{n^2\log^4(m/\ell)}{m^2}.
\]
For \(j=1,2\), monotonicity of \(t\mapsto\log^{2j}(1/t)\) gives
\[
\sum_{\ell=1}^{m-1}\log^{2j}(m/\ell)
\le m\int_0^1\log^{2j}(1/t)\,dt
=(2j)!\,m.
\]
Consequently,
\[
\mathbb E[U_n^4]
\le 2\sum_{m=2}^n\frac1{m^2}
       \sum_{\ell=1}^{m-1}\log^4(m/\ell)
\le 48\sum_{m=2}^n\frac1m
=O(\log n).
\]

Now set
\[
J=\int_0^1\frac{\log^2 t}{\sqrt{t^2+t+1}}\,dt
\]
and
\[
f(t)=\frac{\log^2(1/t)}{\sqrt{1+t+t^2}}.
\]
The exact second-moment sum is
\[
\mathbb E[U_n^2]
=\frac2n\sum_{m=2}^n
\left(\frac1m\sum_{\ell=1}^{m-1}f(\ell/m)\right).
\]
The function \(f\) is positive, decreasing and improperly integrable at \(0\). Its right Riemann sums therefore satisfy
\[
\frac1m\sum_{\ell=1}^{m-1}f(\ell/m)\longrightarrow
\int_0^1 f(t)\,dt=J.
\]
They are also bounded by \(J\), so Cesàro averaging yields
\[
\mathbb E[U_n^2]\longrightarrow 2J.
\]
Thus
\[
\mathbb E[X_{a,b}^2]=\frac1n\mathbb E[U_n^2]
=\frac{2J}{n}+o(n^{-1}),
\qquad
\mathbb E[X_{a,b}^4]
=O\!\left(\frac{\log n}{n^2}\right).
\]

Since \(D(a,b)\ge3\) and \(|\log(a/b)|\le\log n\),
\[
|X_{a,b}|\le M_n:=\frac{\log n}{3^{1/4}}.
\]
The Taylor expansion of \(\cosh\), with remainder bounded by its next term times \(\cosh M_n\), gives
\[
0\le \mu_n-1-\frac12\mathbb E[X_{a,b}^2]
\le \frac{\cosh M_n}{24}\mathbb E[X_{a,b}^4].
\]
Because \(\cosh M_n\le e^{M_n}=n^{3^{-1/4}}\) and \(3^{-1/4}<1\), the right-hand side is \(o(n^{-1})\). Hence
\[
\mu_n=1+\frac{J}{n}+o(n^{-1}).
\]
It follows that
\[
n\log\mu_n\longrightarrow J,
\qquad
\mathbb E[S_n]=\mu_n^n\longrightarrow e^J.
\]

### 2. Exact evaluation of \(J\)

Put
\[
r=2\sqrt3-3.
\]
Use the substitution
\[
x=\frac{(1-u)(u+3)}{4u},\qquad r\le u\le1.
\]
It sends \(u=1\) to \(x=0\) and \(u=r\) to \(x=1\). Direct differentiation gives
\[
\sqrt{x^2+x+1}=\frac{u^2+3}{4u},
\qquad
\frac{dx}{\sqrt{x^2+x+1}}=-\frac{du}{u}.
\]
Therefore
\[
J=\int_r^1\frac{L(u)^2}{u}\,du,
\]
where
\[
L(u)=d-C+A+B,\qquad
d=\log(3/4),\quad A=\log(1-u),\quad B=\log(1+u/3),\quad C=\log u.
\]

Write \(\operatorname{Li}_s(z)=\operatorname{polylog}(s,z)\), and define
\[
v=-\frac u3,\quad z=\frac3{u+3},\quad q=\frac{u+3}{4},
\quad \kappa=\frac{1-u}{4},\quad w=\frac{3(1-u)}{u+3},
\quad K=\log3.
\]
A direct differentiation using
\[
d\operatorname{Li}_2(z)=-\log(1-z)\,d\log z,
\qquad
d\operatorname{Li}_3(z)=\operatorname{Li}_2(z)\,d\log z
\]
verifies that
\[
\begin{aligned}
F(u)={}&ABC-AB^2+AB\log(4/3)\\
&-\operatorname{Li}_3(1-u)-\operatorname{Li}_3(z)
+\operatorname{Li}_3(q)+\operatorname{Li}_3(\kappa)+\operatorname{Li}_3(w)\\
&+A\bigl[\operatorname{Li}_2(1-u)-\operatorname{Li}_2(\kappa)
-\operatorname{Li}_2(w)\bigr]\\
&+B\bigl[-\operatorname{Li}_2(z)-\operatorname{Li}_2(q)
+\operatorname{Li}_2(w)\bigr]
\end{aligned}
\]
satisfies \(F'(u)=AB/u\). Similarly,
\[
H_A=CA^2+2A\operatorname{Li}_2(1-u)-2\operatorname{Li}_3(1-u)+2\zeta(3)
\]
satisfies \(H_A'=A^2/u\), and
\[
H_B=B^2C-\frac23B^3-KB^2-2B\operatorname{Li}_2(z)-2\operatorname{Li}_3(z)
\]
satisfies \(H_B'=B^2/u\). Thus an antiderivative of \(L(u)^2/u\) is
\[
\begin{aligned}
G(u)={}&H_A+H_B+\frac{C^3}{3}+d^2C+2F(u)\\
&+2C\operatorname{Li}_2(u)-2\operatorname{Li}_3(u)
+2C\operatorname{Li}_2(v)-2\operatorname{Li}_3(v)\\
&-2d\bigl[\operatorname{Li}_2(u)+\operatorname{Li}_2(v)\bigr]-dC^2.
\end{aligned}
\]
Indeed, differentiating the displayed terms gives precisely the expansion of
\((d-C+A+B)^2/u\). Hence \(J=G(1)-G(r)\), with \(G(1)\) interpreted as a limit.

For the endpoint calculation, define
\[
s=\frac{\sqrt3}{2},\qquad k=\frac{2-\sqrt3}{2}=1-s,\qquad
v_*=\frac{3-2\sqrt3}{3},\qquad
b=\log\frac2{\sqrt3},\qquad C_*=\log r.
\]
At \(u=r\),
\[
z=q=s,\qquad \kappa=k,\qquad w=r,\qquad v=v_*,
\qquad A=C_*+b,\qquad d=-2b.
\]
Using \(\operatorname{Li}_2(0)=0\), \(\operatorname{Li}_2(1)=\zeta(2)\), and \(\operatorname{Li}_3(1)=\zeta(3)\), one obtains
\[
G(1)=2\zeta(3)-4\operatorname{Li}_3(3/4)-2\operatorname{Li}_3(-1/3)
-\frac{16}{3}b^3-4Kb^2
-8b\operatorname{Li}_2(3/4)+4b\operatorname{Li}_2(-1/3).
\]
Also,
\[
\begin{aligned}
G(r)={}&\frac43C_*^3+6bC_*^2+10b^2C_*+\frac43b^3-Kb^2
+2\zeta(3)\\
&-4\operatorname{Li}_3(1-r)+2\operatorname{Li}_3(k)
-2\operatorname{Li}_3(s)-2\operatorname{Li}_3(v_*)\\
&+4(C_*+b)\operatorname{Li}_2(1-r)
-2(C_*+b)\operatorname{Li}_2(k)
+4b\operatorname{Li}_2(r)\\
&-6b\operatorname{Li}_2(s)+(2C_*+4b)\operatorname{Li}_2(v_*).
\end{aligned}
\]
To simplify the difference, use the standard reflection, Landen, and duplication identities
\[
\begin{aligned}
\operatorname{Li}_2(r)+\operatorname{Li}_2(1-r)
 &=\zeta(2)-C_*(C_*+b),\\
\operatorname{Li}_2(r)+\operatorname{Li}_2(-s)
 &=-\frac12(C_*+b)^2,\\
\operatorname{Li}_2(s)+\operatorname{Li}_2(-s)
 &=\frac12\operatorname{Li}_2(3/4),\\
\operatorname{Li}_2(k)
 &=\zeta(2)+b(C_*-b-K)-\operatorname{Li}_2(s),\\
\operatorname{Li}_2(v_*)+\operatorname{Li}_2(k)
 &=-\frac12b^2.
\end{aligned}
\]
Each identity follows by differentiating both sides and checking the constant; all arguments here lie in the real principal-branch ranges. Substitution and collection give
\[
\begin{aligned}
J={}&\frac23C_*^3+2bC_*^2-4bKC_*-5b^2C_*
-\frac{32}{3}b^3-9Kb^2+\frac{\pi^2}{3}b\\
&+4b\operatorname{Li}_2(-1/3)
-(2C_*+8b)\operatorname{Li}_2(3/4)\\
&+4\operatorname{Li}_3(1-r)-2\operatorname{Li}_3(k)
+2\operatorname{Li}_3(s)+2\operatorname{Li}_3(v_*)\\
&-4\operatorname{Li}_3(3/4)-2\operatorname{Li}_3(-1/3).
\end{aligned}
\]
Together with the already proved limit \(\mathbb E[S_n]\to e^J\), this determines the exact answer.

FINAL ANSWER: exp(Rational(2,3)*log(2*sqrt(3)-3)**3 + 2*log(2/sqrt(3))*log(2*sqrt(3)-3)**2 - 4*log(3)*log(2/sqrt(3))*log(2*sqrt(3)-3) - 5*log(2/sqrt(3))**2*log(2*sqrt(3)-3) - Rational(32,3)*log(2/sqrt(3))**3 - 9*log(3)*log(2/sqrt(3))**2 + pi**2*log(2/sqrt(3))/3 + 4*log(2/sqrt(3))*polylog(2,Rational(-1,3)) - (2*log(2*sqrt(3)-3)+8*log(2/sqrt(3)))*polylog(2,Rational(3,4)) + 4*polylog(3,4-2*sqrt(3)) - 2*polylog(3,(2-sqrt(3))/2) + 2*polylog(3,sqrt(3)/2) + 2*polylog(3,(3-2*sqrt(3))/3) - 4*polylog(3,Rational(3,4)) - 2*polylog(3,Rational(-1,3)))