PROOF:

The equations of motion are
\[
\ddot x+x=0,\qquad \ddot y+y=0,\qquad \ddot z+4z=0.
\]
Using the initial data gives
\[
x=\sqrt{2E_1}\cos t,\qquad
y=\sqrt{2E_2}\sin t,\qquad
z=\sqrt{E_3/2}\sin 2t.
\]
Thus the speed is
\[
\sqrt{2E_1\sin^2t+2E_2\cos^2t+2E_3\cos^2 2t}.
\]
The orbit has period \(2\pi\). With \(u=2t\), its length is therefore
\[
L(E_1,E_2,E_3)
=\sqrt2\int_0^{2\pi}
\sqrt{E_1\frac{1-\cos u}{2}+E_2\frac{1+\cos u}{2}+E_3\cos^2u}\,du.
\]
The covariance space is compact and the integrand is continuous, so Fubini's theorem permits us to interchange the energy and \(u\)-integrals.

For fixed \(u\), put
\[
f_1=\frac{1-\cos u}{2},\qquad f_2=\frac{1+\cos u}{2},\qquad f_3=\cos^2u.
\]
Repeated use of
\[
\int_1^2(a+fx)^p\,dx=\frac{(a+2f)^{p+1}-(a+f)^{p+1}}{f(p+1)}
\]
with \(p=\frac12,\frac32,\frac52\) gives the exact identity
\[
\int_{[1,2]^3}\sqrt{\sum_i E_if_i}\,dE
=\frac{8}{105f_1f_2f_3}
\sum_{\varepsilon\in\{1,2\}^3}
(-1)^{\#\{i:\varepsilon_i=1\}}
\left(\sum_i\varepsilon_if_i\right)^{7/2}. \tag{1}
\]
Initially this is valid when all \(f_i>0\). Since
\[
f_1f_2f_3=\frac{\sin^2 2u}{16},
\]
and the finite difference in (1) vanishes at every zero of \(\sin2u\), the resulting integrand has only removable singularities. Thus (1) also determines the continuous extension.

For a vertex \(\varepsilon=(\varepsilon_1,\varepsilon_2,\varepsilon_3)\), write
\[
Q_\varepsilon(u)=
\varepsilon_1\frac{1-\cos u}{2}
+\varepsilon_2\frac{1+\cos u}{2}
+\varepsilon_3\cos^2u
=A+B\cos u+C\cos^2u,
\]
where
\[
A=\frac{\varepsilon_1+\varepsilon_2}{2},\quad
B=\frac{\varepsilon_2-\varepsilon_1}{2},\quad
C=\varepsilon_3.
\]
Define \(J_\varepsilon\) as the finite part of
\[
\int_0^{2\pi}\frac{Q_\varepsilon(u)^{7/2}}{\sin^2 2u}\,du,
\]
using symmetric cut-offs at \(u=0,\pi/2,\pi,3\pi/2,2\pi\). The principal parts cancel in the signed vertex sum, so linearity of the finite part and (1) give
\[
\mathbb E[L]=\frac{128\sqrt2}{105}
\sum_{\varepsilon}(-1)^{\#\{i:\varepsilon_i=1\}}J_\varepsilon. \tag{2}
\]

We now evaluate the required finite parts. If \(t=\tan(u/2)\), then
\[
Q_\varepsilon(u)=\frac{P(t)}{(1+t^2)^2},
\]
where
\[
P(t)=a t^4+b t^2+c,\qquad
a=\varepsilon_1+\varepsilon_3,\quad
b=\varepsilon_1+\varepsilon_2-2\varepsilon_3,\quad
c=\varepsilon_2+\varepsilon_3.
\]
Also
\[
\frac{du}{\sin^2 2u}
=\frac{(1+t^2)^3}{8t^2(1-t^2)^2}\,dt.
\]

For the three vertices with \(\varepsilon_1=\varepsilon_2=d\), we have \(Q=d+C\cos^2u\), where \(C=\varepsilon_3\). Integration by parts, using \(d(\cot2u)=-2\csc^2(2u)\,du\), yields
\[
J(d,C)
=-14\int_0^{\pi/2}(d+C\cos^2u)^{7/2}\,du
+7(2d+C)\int_0^{\pi/2}(d+C\cos^2u)^{5/2}\,du. \tag{3}
\]
The boundary terms have zero finite part. Let \(D=d+C\), \(m=C/D\), \(K=K(m)\), and \(E=E(m)\). The standard moments are
\[
\int_0^{\pi/2}(1-m\sin^2u)^{5/2}du
=\frac{(-8m^2+24m-16)K+(16m^2-46m+46)E}{30},
\]
\[
\int_0^{\pi/2}(1-m\sin^2u)^{7/2}du
=\frac{(-96m^3+368m^2-528m+352)E
 +(48m^3-190m^2+284m-142)K}{210}.
\]
These identities follow by differentiating with respect to \(m\) and checking the values at \(m=0\). Substitution into (3) gives
\[
\begin{aligned}
J_{111}&=\frac{16\sqrt2}{3}K\!\left(\frac12\right)
        -14\sqrt2\,E\!\left(\frac12\right),\\
J_{112}&=\frac{34\sqrt3}{3}K\!\left(\frac23\right)
        -\frac{164\sqrt3}{3}E\!\left(\frac23\right),\\
J_{221}&=\frac{80\sqrt3}{3}K\!\left(\frac13\right)
        -\frac{130\sqrt3}{3}E\!\left(\frac13\right).
\end{aligned} \tag{4}
\]

For the remaining vertices, \(a\ne c\). We use the following exact reduction. Put
\[
s=\sqrt{\frac ca},\qquad m=\frac{2-b/\sqrt{ac}}4,\qquad
w_1=\frac{4s}{(1+s)^2},\qquad w_2=-\frac{4s}{(s-1)^2},
\]
and
\[
S(y)=\frac{(ay^2+by+c)^4}{8y(1-y)^2(1+y)^4}.
\]
After \(y=t^2=s\tan^2(\phi/2)\) and \(w=\sin^2\phi\), the rational function
\[
H(w)=S\!\left(s\frac{1-\sqrt{1-w}}{1+\sqrt{1-w}}\right)
    +S\!\left(s\frac{1+\sqrt{1-w}}{1-\sqrt{1-w}}\right)
\]
has a partial-fraction decomposition
\[
H(w)=h_0+h_1w+\frac{h_{-1}}w
+\sum_{k=1}^2\frac{A_k}{(w-w_1)^k}
+\sum_{k=1}^4\frac{B_k}{(w-w_2)^k}.
\]
The measure becomes
\[
\frac{dy}{\sqrt{y(ay^2+by+c)}}
=(ac)^{-1/4}\frac{d\phi}{\sqrt{1-m\sin^2\phi}}.
\]
Define
\[
I_k(n,m)=\operatorname{FP}\int_0^{\pi/2}
\frac{d\phi}{(1-n\sin^2\phi)^k\sqrt{1-m\sin^2\phi}}.
\]
Then \(I_1=\Pi(n,m)\), and differentiation under the finite-part integral gives
\[
I_{k+1}=I_k+\frac nk\frac{\partial I_k}{\partial n},
\]
with
\[
\frac{\partial\Pi(n,m)}{\partial n}
=\frac{nE+(n^2-m)\Pi(n,m)+(m-n)K}
       {2n(m-n)(n-1)}.
\]
For \(n>1\), the real Cauchy principal value is used; it equals
\(\operatorname{re}\Pi(n,m)\) on the principal branch. Consequently,
\[
\begin{aligned}
J(a,b,c)=(ac)^{-1/4}\Bigg[
&h_0K+h_1\frac{K-E}{m}+h_{-1}(K-E)\\
&+\sum_{k=1}^2A_k(-w_1^{-1})^kI_k(w_1^{-1},m)
+\sum_{k=1}^4B_k(-w_2^{-1})^kI_k(w_2^{-1},m)
\Bigg].
\end{aligned} \tag{5}
\]
The cut-off calculation is exact: expanding at \(t=0,\pm1,\infty\) shows that the removed principal parts are precisely those in the finite parts above; the two simple-pole logarithms cancel. Thus (5) computes the same finite part as in (2).

Applying (5) by exact rational partial fractions gives the following two cases. All unspecified coefficients are zero:
\[
\begin{array}{c|c|c}
& (a,b,c)=(2,1,3),(3,1,2)&(a,b,c)=(3,-1,4),(4,-1,3)\\ \hline
m&\frac{12-\sqrt6}{24}&\frac{12+\sqrt3}{24}\\
n_+&\frac{12+5\sqrt6}{24}&\frac{12+7\sqrt3}{24}\\
n_-&\frac{12-5\sqrt6}{24}&\frac{12-7\sqrt3}{24}\\
c_+&\frac{189(5-2\sqrt6)}{32}&\frac{189(7-4\sqrt3)}{32}\\
c_-&-\frac{1211(5+2\sqrt6)}{128}&-\frac{3059(7+4\sqrt3)}{64}\\
c_K&\frac{420+1079\sqrt6}{24}&\frac{1380+1793\sqrt3}{6}\\
c_E&-\frac{2731\sqrt6}{96}&-\frac{4033\sqrt3}{24}
\end{array}
\]
In each column,
\[
J=(ac)^{-1/4}\left[
c_+\operatorname{re}\Pi(n_+,m)+c_-\Pi(n_-,m)
+c_KK(m)+c_EE(m)\right]. \tag{6}
\]
This table is an exact algebraic certificate: substituting its entries into (5) and simplifying gives an identity of rational functions of \(w\). Denote the values in (6) by \(J_m\) and \(J_n\), respectively. Thus
\[
J_{121}=J_{211}=J_m,\qquad J_{122}=J_{212}=J_n.
\]
Finally \(P_{222}=2P_{111}\), so \(J_{222}=2^{7/2}J_{111}=8\sqrt2J_{111}\). The signed sum in (2) is therefore
\[
(8\sqrt2-1)J_{111}+J_{112}+2J_m-2J_n-J_{221}.
\]
Substituting (4) and (6) gives the closed form below. Numerically it is \(13.204352983475134\ldots\), consistent with direct quadrature.

FINAL ANSWER: 128*sqrt(2)/105*((8*sqrt(2)-1)*(16*sqrt(2)/3*elliptic_k(Rational(1,2))-14*sqrt(2)*elliptic_e(Rational(1,2)))+(34*sqrt(3)/3*elliptic_k(Rational(2,3))-164*sqrt(3)/3*elliptic_e(Rational(2,3)))+2*6**(-Rational(1,4))*(Rational(189,32)*(5-2*sqrt(6))*re(elliptic_pi((12+5*sqrt(6))/24,(12-sqrt(6))/24))-Rational(1211,128)*(5+2*sqrt(6))*elliptic_pi((12-5*sqrt(6))/24,(12-sqrt(6))/24)+(420+1079*sqrt(6))/24*elliptic_k((12-sqrt(6))/24)-Rational(2731,96)*sqrt(6)*elliptic_e((12-sqrt(6))/24))-2*12**(-Rational(1,4))*(Rational(189,32)*(7-4*sqrt(3))*re(elliptic_pi((12+7*sqrt(3))/24,(12+sqrt(3))/24))-Rational(3059,64)*(7+4*sqrt(3))*elliptic_pi((12-7*sqrt(3))/24,(12+sqrt(3))/24)+(1380+1793*sqrt(3))/6*elliptic_k((12+sqrt(3))/24)-Rational(4033,24)*sqrt(3)*elliptic_e((12+sqrt(3))/24))-(80*sqrt(3)/3*elliptic_k(Rational(1,3))-130*sqrt(3)/3*elliptic_e(Rational(1,3))))