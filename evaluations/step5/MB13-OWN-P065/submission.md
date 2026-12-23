PROOF:

Let
\[
r=\sqrt{17},\qquad T=\sqrt{5+r},\qquad c=21+5r=5T^2-4,\qquad d=T^2-1.
\]
Then
\[
T^4-10T^2+8=0,\qquad 3<T<\sqrt{10}<4.
\]
We will also use
\[
U=T^3+T^2-14T+18,\qquad V=T^3+T^2-4T+4.
\]
Both are positive: on \(3<T<4\), their derivatives are positive, and \(U(3)=12,\ V(3)=28\).

### 1. The length integral

Differentiating the given function gives
\[
y'=-\frac{(5+r)x^3}{\sqrt2\sqrt{1-x^4}},
\qquad
(y')^2=\frac{c x^6}{1-x^4}.
\]
Thus
\[
L=\int_0^1\sqrt{1+\frac{c x^6}{1-x^4}}\,dx.
\]
The integrand is bounded near \(0\) and is \(O((1-x)^{-1/2})\) near \(1\), so the improper integral converges.

Put \(u=x^2\) and
\[
R(u)=\frac{u(1-u^2+c u^3)}{1-u^2},\qquad W(u)=\sqrt{R(u)}>0.
\]
Then
\[
L=\frac12\int_0^1\frac{W(u)}u\,du. \tag{1}
\]

### 2. An involution of the elliptic curve

Define
\[
a_0=2-\frac{T^2}{4},\qquad
S(u)=\frac{1-u}{1+du},
\]
and
\[
\lambda(u)=\frac{T}{T^2-2}\,
\frac{1-u^2}{u(u-a_0)(1+du)}.
\]
Since \(a_0<0\), all factors in \(\lambda\) are positive for \(0<u<1\). Direct simplification, using \(T^4=10T^2-8\), gives
\[
S(S(u))=u,\qquad
\lambda(S(u))\lambda(u)=1,\qquad
\lambda(u)^2R(u)=R(S(u)). \tag{2}
\]
For example,
\[
S(S(u))
=\frac{u(1+d)}{1+d}=u,
\]
because \(1+d=T^2\). The other two identities are rational identities after reducing powers of \(T\) modulo \(T^4-10T^2+8\).

Consequently
\[
\mathcal S(u,W)=(S(u),\lambda(u)W)
\]
is an involution of \(W^2=R(u)\). It interchanges \(0\) and \(1\). Its positive fixed point is
\[
u_*=\frac1{T+1},
\]
since \(S(u_*)=u_*\), and positivity together with \(\lambda(S(u))\lambda(u)=1\) gives \(\lambda(u_*)=1\).

Write
\[
\omega=\frac{W}{u}\,du,\qquad \eta=\omega-\mathcal S^*\omega.
\]
The pullback is
\[
\mathcal S^*\omega
=\frac{\lambda(u)W(u)}{S(u)}S'(u)\,du.
\]
Because \(S\) reverses \([0,1]\), changing variables \(v=S(u)\) and using \(W(S(u))=\lambda(u)W(u)\) yields
\[
\int_0^1\mathcal S^*\omega=-\int_0^1\omega.
\]
Hence
\[
\int_0^1\eta=2\int_0^1\omega=4L. \tag{3}
\]
Also \(\mathcal S^*\eta=-\eta\). Since \(S\) interchanges \((0,u_*)\) and \((u_*,1)\),
\[
\int_{u_*}^1\eta(u)\,du
=\int_{u_*}^0\eta(S(v))S'(v)\,dv
=\int_0^{u_*}\eta(v)\,dv.
\]
Therefore
\[
\int_0^{u_*}\eta=2L. \tag{4}
\]
All endpoint substitutions are justified by first working on compact subintervals and then using the integrable endpoint estimates above.

We need the sign of \(\lambda\) on \((0,u_*)\). Logarithmic differentiation gives
\[
\frac{d}{du}\log\lambda(u)
=-\frac{2u}{1-u^2}-\frac1u-\frac1{u-a_0}-\frac{d}{1+du}<0.
\]
Since \(\lambda(0+)=+\infty\) and \(\lambda(u_*)=1\), we have \(\lambda(u)>1\) there.

### 3. Reduction to one real elliptic integral

On \(0<u<u_*\), put
\[
s=u+S(u)=\frac{1+du^2}{1+du}.
\]
Then
\[
s'=1-\frac{T^2}{(1+du)^2}<0,
\]
so \(s\) decreases from \(1\) to
\[
s_0=\frac{2}{T+1}.
\]
Define
\[
s_2=1-\frac{T^2}{4},\qquad
s_3=\frac{14-T^2}{16},
\]
\[
s_7=\frac{-3T^3-4T^2+24T+24}{8(T+1)},\qquad
e_0=T^3-\frac54T^2-9T+11.
\]
Let \(q_\pm=(1\pm\lambda)W\). Clearing denominators in the definitions above, using
\[
u^2-su+\frac{1-s}{d}=0,
\]
and reducing \(T\)-powers modulo \(T^4-10T^2+8\), gives the exact rational identities
\[
q_-^2=
\frac{c(s-s_7)^2(s-s_0)(s-s_3)}
{(1-s)(s-s_2)}, \tag{5}
\]
and
\[
\eta=q_-\frac{s-e_0}{(s-s_0)(s-s_7)}\,ds. \tag{6}
\]
More explicitly, the second identity is the identity
\[
\frac1u-\lambda\frac{S'}S
=(1-\lambda)\frac{s-e_0}{(s-s_0)(s-s_7)}s',
\]
multiplied by \(W\). These are polynomial identities after clearing denominators; no numerical fitting is involved.

On the interval of integration, \(s_2<0\), \(s_7<0\), and
\[
s_0-s_3=\frac{U}{16(T+1)}>0.
\]
For instance, the numerator of \(s_7\) equals
\[
-3T(T^2-8)-4T^2+24<-21<0.
\]
Also \(q_-<0\), because \(\lambda>1\). Thus, for \(s_0<s<1\),
\[
q_-=-\sqrt c\,(s-s_7)
\sqrt{\frac{(s-s_0)(s-s_3)}{(1-s)(s-s_2)}}.
\]
Substituting (6) into (4), with \(s\) running from \(1\) to \(s_0\), and then reversing the limits gives
\[
2L=\sqrt c\,I,
\]
where
\[
I=\int_{s_0}^{1}
\frac{(s-e_0)\sqrt{s-s_3}}
{\sqrt{(1-s)(s-s_2)(s-s_0)}}\,ds. \tag{7}
\]
The endpoint singularities in (7) are square-root singularities and hence integrable.

### 4. Elliptic-integral reduction

Set
\[
A=s_0-s_2,\quad B=1-s_2,\quad
C=s_0-s_3,\quad D=1-s_3.
\]
The direct substitution
\[
t=\frac{s-s_0}{1-s_0}
\]
turns (7) into
\[
I=\int_0^1t^{-1/2}(1-t)^{-1/2}
\bigl((s_0-e_0)+(1-s_0)t\bigr)
\sqrt{\frac{C+(D-C)t}{A+(B-A)t}}\,dt.
\]
Now define
\[
\mu=\frac{D-C}{C},\qquad
\nu=\frac{B-A}{A},\qquad
a=1+\mu,\qquad
m=\frac{\mu-\nu}{1+\mu},\qquad
n=\frac{\mu}{1+\mu}.
\]
With \(t=\sin^2\theta\), this becomes
\[
I=2\sqrt{\frac CA}\int_0^{\pi/2}
\bigl((s_0-e_0)+(1-s_0)\sin^2\theta\bigr)
\sqrt{\frac{1+\mu\sin^2\theta}{1+\nu\sin^2\theta}}\,d\theta. \tag{8}
\]

We use the following elementary reduction. Let
\[
P=\Pi(n,m),\qquad
\mathcal Q=\int_0^{\pi/2}
\frac{d\phi}{(1-n\sin^2\phi)^2\sqrt{1-m\sin^2\phi}}.
\]
Then
\[
\int_0^{\pi/2}\sqrt{\frac{1+\mu\sin^2\theta}{1+\nu\sin^2\theta}}\,d\theta
=\frac{P}{\sqrt a}, \tag{9}
\]
and
\[
\int_0^{\pi/2}\sin^2\theta
\sqrt{\frac{1+\mu\sin^2\theta}{1+\nu\sin^2\theta}}\,d\theta
=\frac{\mathcal Q-P}{\mu\sqrt a}. \tag{10}
\]

To prove these, put \(x=\sin^2\theta\) and
\[
J_k=\int_0^{\pi/2}\frac{x^k\,d\theta}
{\sqrt{(1+\mu x)(1+\nu x)}}.
\]
The substitution \(\tan\theta=a^{-1/2}\tan\phi\) gives
\[
J_0=\frac{K(m)}{\sqrt a},\qquad
J_1=\frac{P-K(m)}{\mu\sqrt a},\qquad
J_2=\frac{\mathcal Q-2P+K(m)}{\mu^2\sqrt a}.
\]
Since
\[
\sqrt{\frac{1+\mu x}{1+\nu x}}
=\frac{1+\mu x}{\sqrt{(1+\mu x)(1+\nu x)}},
\]
equations (9)–(10) follow.

For completeness, the correct formula for \(\mathcal Q\) is
\[
\mathcal Q=
\frac{(n-m)K(m)+(n^2-2n-2mn+3m)P-nE(m)}
{2(n-1)(n-m)}. \tag{11}
\]
Here is a derivation. Write \(y=\sin^2\phi\), \(\Delta=1-my\), \(N=1-ny\), and \(P_m=\partial_mP\). Differentiation under the integral is valid because \(0<m<n<1\), so the integrands and their derivatives are bounded on the integration interval. Thus
\[
2P_m=\int_0^{\pi/2}\frac{y}{N\Delta^{3/2}}\,d\phi.
\]
First,
\[
\frac{d}{d\phi}\left(-\frac{m\sin\phi\cos\phi}{\sqrt\Delta}\right)
=(1-m)\Delta^{-3/2}-\sqrt\Delta.
\]
The boundary term vanishes, so
\[
\frac{E(m)}{1-m}=\int_0^{\pi/2}\Delta^{-3/2}\,d\phi.
\]
Consequently
\[
P-\frac{E(m)}{1-m}
=\int_0^{\pi/2}\frac{(n-m)y}{N\Delta^{3/2}}\,d\phi
=2(n-m)P_m. \tag{12}
\]
Next integrate the total derivative of
\[
\frac{\sin\phi\cos\phi}{N\sqrt\Delta}.
\]
Using the elementary identities
\[
\frac{1-2y}{N}=\frac2n+\frac{n-2}{nN},
\]
\[
\frac{y(1-y)}{N^2}
=\frac{n-1}{n^2N^2}+\frac{2-n}{n^2N}-\frac1{n^2},
\]
and
\[
\frac{y(1-y)}{N\Delta^{3/2}}
=\frac1{mn}\left(\frac1{N\sqrt\Delta}-\frac1{\sqrt\Delta}\right)
-\frac{1-m}{m}\frac{y}{N\Delta^{3/2}},
\]
one obtains
\[
2(n-1)\mathcal Q=(n-3)P+K(m)+2n(1-m)P_m.
\]
Substituting (12) and simplifying proves (11).

Applying (9)–(11) to (8) gives
\[
I=2\sqrt{\frac{C}{Aa}}
\left((s_0-e_0)P+\frac{1-s_0}{\mu}(\mathcal Q-P)\right). \tag{13}
\]

### 5. Exact simplification

Define
\[
B_*=T^3+T^2-8T-4.
\]
Substitution of \(s_0,s_2,s_3\), followed by reduction using \(T^4=10T^2-8\), gives
\[
A=\frac{V}{4(T+1)},\qquad
C=\frac{U}{16(T+1)},\qquad
a=\frac{(T+1)(T^2+2)}{U},
\]
\[
\mu=\frac{16(T-1)}{U},
\]
\[
m=\frac{4(T-1)(3T^2-2)}{(T^2+2)V},
\qquad
n=\frac{16(T-1)}{(T+1)(T^2+2)},
\]
and
\[
s_0-e_0=\frac{B_*}{4(T+1)},\qquad
\frac{1-s_0}{\mu}=\frac{U}{16(T+1)}.
\]
Also
\[
n-1=-\frac{U}{(T+1)(T^2+2)},\qquad
n-m=\frac{4(T-1)U}{(T+1)(T^2+2)V}.
\]
These formulas show \(0<m<n<1\), so all elliptic integrals above are real and nonsingular.

Let
\[
j=\frac{U}{16(T+1)},\qquad k=\frac{B_*}{4(T+1)}.
\]
The bracket in (13) is \((k-j)P+j\mathcal Q\). Using (11) and the preceding identities, its three coefficients reduce exactly to
\[
\frac{j}{2(n-1)}=-\frac{T^2+2}{32},
\]
\[
-\frac{jn}{2(n-1)(n-m)}
=\frac{(T^2+2)V}{8U},
\]
\[
k-j+\frac{j(n^2-2n-2mn+3m)}{2(n-1)(n-m)}
=\frac{5T^2-46}{32}.
\]
Furthermore,
\[
\sqrt{\frac{cC}{Aa}}
=\frac{\sqrt c\,U}{2\sqrt{(T+1)V(T^2+2)}}.
\]
Since \(L=\frac{\sqrt c}{2}I\), equations (13) and these simplifications yield
\[
\boxed{
L=\frac1{64}\sqrt{\frac{(T^2+2)(5T^2-4)}{(T+1)V}}
\left[
-U K(m)+4V E(m)
+\frac{(5T^2-46)U}{T^2+2}\,\Pi(n,m)
\right].
}
\]
Finally, \(T=\sqrt{5+\sqrt{17}}\), and
\[
U=(\sqrt{17}-9)T+\sqrt{17}+23,\qquad
V=(\sqrt{17}+1)T+\sqrt{17}+9.
\]
Expanding \(T,U,V,m,n\) gives the following exact expression.

FINAL ANSWER: sqrt(sqrt(17) + 7)*sqrt(5*sqrt(17) + 21)*(-((sqrt(17) - 9)*sqrt(sqrt(17) + 5) + sqrt(17) + 23)*elliptic_k(4*(sqrt(sqrt(17) + 5) - 1)*(3*sqrt(17) + 13)/((sqrt(17) + 7)*((sqrt(17) + 1)*sqrt(sqrt(17) + 5) + sqrt(17) + 9))) + 4*((sqrt(17) + 1)*sqrt(sqrt(17) + 5) + sqrt(17) + 9)*elliptic_e(4*(sqrt(sqrt(17) + 5) - 1)*(3*sqrt(17) + 13)/((sqrt(17) + 7)*((sqrt(17) + 1)*sqrt(sqrt(17) + 5) + sqrt(17) + 9))) + (5*sqrt(17) - 21)*((sqrt(17) - 9)*sqrt(sqrt(17) + 5) + sqrt(17) + 23)*elliptic_pi(16*(sqrt(sqrt(17) + 5) - 1)/((sqrt(sqrt(17) + 5) + 1)*(sqrt(17) + 7)), 4*(sqrt(sqrt(17) + 5) - 1)*(3*sqrt(17) + 13)/((sqrt(17) + 7)*((sqrt(17) + 1)*sqrt(sqrt(17) + 5) + sqrt(17) + 9)))/(sqrt(17) + 7))/(64*sqrt(sqrt(sqrt(17) + 5) + 1)*sqrt((sqrt(17) + 1)*sqrt(sqrt(17) + 5) + sqrt(17) + 9))